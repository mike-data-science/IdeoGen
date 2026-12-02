"""Standalone SQLite-backed campaign discovery & rules tracker."""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any, Callable, Mapping
from urllib import error as urllib_error, parse as urllib_parse, request as urllib_request, robotparser
import uuid

DEFAULT_DB_NAME = "campaign_discovery.sqlite3"
DEFAULT_SOURCES = ["https://contentrewards.com/c/discover"]
ALLOWED_HOSTS = frozenset({
    "contentrewards.com",
    "www.contentrewards.com",
    "whop.com",
    "www.whop.com",
})
MAX_BODY_BYTES = 4_194_304  # Public Discover includes a large server-rendered app shell.
DEFAULT_TIMEOUT_SECONDS = 15
DEFAULT_INTERVAL_HOURS = 8
DEFAULT_MAX_DETAILS = 20
USER_AGENT = "IdeoGenCampaignDiscovery/1.0"

_CAMPAIGN_LINK_RE = re.compile(r"^/(?:c/campaigns|discover)/[A-Za-z0-9_-]+/?$")
_GATE_PHRASES = (
    "visible once you join",
    "join to unlock",
    "join to view",
    "sign in to view requirements",
)
_RULES_HEADINGS = ("content requirements", "requirements")


@dataclass(frozen=True)
class FetchResult:
    url: str
    status_code: int
    body: str = ""
    final_url: str | None = None
    headers: dict[str, str] | None = None
    error: str | None = None
    access_mode: str = 'public'


class CollectionBlocked(Exception):
    def __init__(self, reason, retry_after=3600):
        super().__init__(reason)
        self.retry_after=retry_after


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def _parse_iso(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def validate_url(raw_url: str) -> str:
    url = raw_url.strip()
    parsed = urllib_parse.urlsplit(url)
    if parsed.scheme.lower() != "https":
        raise ValueError("Only HTTPS URLs are allowed")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials in URL are rejected")
    if ":" in parsed.netloc:
        raise ValueError("Explicit ports are rejected")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("Missing host in URL")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Private IP URLs are rejected")
    except ValueError as exc:
        if "Private IP" in str(exc):
            raise
    if host not in ALLOWED_HOSTS:
        raise ValueError(f"Host not in allowlist: {host}")
    path = parsed.path or "/"
    return urllib_parse.urlunsplit(("https", host, path, parsed.query, ""))


def _campaign_id_for_url(source_url: str) -> str:
    parsed=urllib_parse.urlsplit(source_url)
    host=(parsed.hostname or '').removeprefix('www.')
    identity=f'{host}:{parsed.path.rstrip("/").rsplit("/",1)[-1]}'
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _parse_retry_after(headers: Mapping[str, str] | None) -> int | None:
    if not headers:
        return None
    raw = next((v for k, v in headers.items() if k.lower() == "retry-after"), None)
    if not raw:
        return None
    raw = raw.strip()
    if raw.isdigit():
        return max(1, int(raw))
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(1, int((dt - _utc_now()).total_seconds()))
    except (TypeError, ValueError):
        return None


class _SafeRedirectHandler(urllib_request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_target = validate_url(urllib_parse.urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, safe_target)


def default_fetcher(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> FetchResult:
    opener = urllib_request.build_opener(_SafeRedirectHandler())
    return fetch_with_opener(url,opener,timeout)


def fetch_with_opener(url,opener,timeout=DEFAULT_TIMEOUT_SECONDS):
    safe_url = validate_url(url)
    req = urllib_request.Request(safe_url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(req, timeout=min(timeout, DEFAULT_TIMEOUT_SECONDS)) as resp:
            final_url = validate_url(resp.geturl())
            raw = resp.read(MAX_BODY_BYTES + 1)
            if len(raw) > MAX_BODY_BYTES:
                return FetchResult(url=safe_url, status_code=0, final_url=final_url, error="response_too_large")
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return FetchResult(
                url=safe_url,
                status_code=getattr(resp, "status", 200),
                body=raw.decode("utf-8", errors="replace"),
                final_url=final_url,
                headers=headers,
            )
    except urllib_error.HTTPError as exc:
        headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        exc.close()
        return FetchResult(url=safe_url, status_code=exc.code, headers=headers, error=f"http_{exc.code}")
    except Exception as exc:  # noqa: BLE001
        return FetchResult(url=safe_url, status_code=0, error=str(exc))


class _DiscoveryLinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.links: list[str] = []
        self._seen: set[str] = set()
        self.titles: dict[str,str] = {}
        self._anchor: str | None = None
        self._anchor_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        joined = urllib_parse.urljoin(self.base_url, href.strip())
        parsed = urllib_parse.urlsplit(joined)
        if not _CAMPAIGN_LINK_RE.match(parsed.path or ""):
            return
        normalized = urllib_parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))
        try:
            safe = validate_url(normalized)
        except ValueError:
            return
        if safe not in self._seen:
            self._seen.add(safe)
            self.links.append(safe)
        self._anchor=safe
        self._anchor_text=[]

    def handle_data(self,data):
        if self._anchor:self._anchor_text.append(data)

    def handle_endtag(self,tag):
        if tag.lower()=='a' and self._anchor:
            label=' '.join(' '.join(self._anchor_text).split())[:500]
            if label:self.titles.setdefault(self._anchor,label)
            self._anchor=None;self._anchor_text=[]


class _DetailPageParser(HTMLParser):
    _HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
    _SKIP = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self._in_heading: str | None = None
        self._heading_buf: list[str] = []
        self._title_buf: list[str] = []
        self._h1_buf: list[str] = []
        self._current_section = "__top__"
        self.sections: dict[str, list[str]] = {"__top__": []}
        self.all_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if t == "title":
            self._in_title = True
        elif t in self._HEADINGS:
            self._in_heading = t
            self._heading_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if t == "title":
            self._in_title = False
        elif t == self._in_heading:
            heading = " ".join("".join(self._heading_buf).split()).strip()
            if t == "h1" and heading and not self._h1_buf:
                self._h1_buf.append(heading)
            if heading:
                self._current_section = heading.lower()
                self.sections.setdefault(self._current_section, [])
            self._in_heading = None
            self._heading_buf = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self._title_buf.append(data)
            return
        if self._in_heading:
            self._heading_buf.append(data)
            return
        cleaned = data.strip()
        if cleaned:
            self.sections.setdefault(self._current_section, []).append(cleaned)
            self.all_text.append(cleaned)

    def extract(self, fallback_title: str) -> dict[str, Any]:
        title = ("".join(self._h1_buf) or "".join(self._title_buf)).strip() or fallback_title
        title = " ".join(title.split())
        full_lower = " ".join(self.all_text).lower()
        main_heading=' '.join(''.join(self._h1_buf).split()).lower()
        summary = "\n".join(self.sections.get(main_heading, [])[:12]).strip()[:20000] if main_heading else ''

        rules_chunks: list[str] = []
        for heading, chunks in self.sections.items():
            if heading in _RULES_HEADINGS or any(heading.startswith(h) for h in _RULES_HEADINGS):
                rules_chunks.extend(chunks)
        raw_rules = "\n".join(rules_chunks).strip()
        rules_lower = raw_rules.lower()

        if any(p in full_lower for p in _GATE_PHRASES) or any(p in full_lower for p in ('sign in to continue','log in to continue','login to continue')):
            return {"title": title, "summary": summary, "rules_status": "access_required", "verified_rules": None}
        if raw_rules:
            return {"title": title, "summary": summary, "rules_status": "verified", "verified_rules": raw_rules}
        return {"title": title, "summary": summary, "rules_status": "summary_only", "verified_rules": None}


class CampaignDiscoveryStore:
    def __init__(
        self,
        db_path: Path | str | None = None,
        fetcher: Callable[[str], FetchResult] | None = None,
    ) -> None:
        self.db_path = Path(db_path) if db_path is not None else Path(DEFAULT_DB_NAME)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._fetcher = fetcher or default_fetcher
        self._run_lock = threading.Lock()
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL DEFAULT 0,
                    interval_hours INTEGER NOT NULL DEFAULT 8,
                    sources_json TEXT NOT NULL,
                    max_detail_pages_per_run INTEGER NOT NULL DEFAULT 20,
                    updated_at TEXT,
                    last_checked_at TEXT,
                    next_due_at TEXT,
                    run_in_progress INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS campaigns (
                    campaign_id TEXT PRIMARY KEY,
                    source_url TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    rules_status TEXT NOT NULL DEFAULT 'summary_only',
                    summary TEXT NOT NULL DEFAULT '',
                    verified_rules_text TEXT,
                    verified_rules_sha256 TEXT,
                    verified_rules_at TEXT,
                    last_fetch_status INTEGER,
                    last_error TEXT,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    last_checked_at TEXT NOT NULL,
                    last_changed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS rules_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    campaign_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    rules_status TEXT NOT NULL,
                    rules_sha256 TEXT NOT NULL,
                    raw_quote TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    change_type TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    trigger TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    sources_checked INTEGER NOT NULL DEFAULT 0,
                    links_discovered INTEGER NOT NULL DEFAULT 0,
                    details_fetched INTEGER NOT NULL DEFAULT 0,
                    campaigns_new INTEGER NOT NULL DEFAULT 0,
                    campaigns_updated INTEGER NOT NULL DEFAULT 0,
                    rules_revisions_added INTEGER NOT NULL DEFAULT 0,
                    access_required_count INTEGER NOT NULL DEFAULT 0,
                    failed_fetches INTEGER NOT NULL DEFAULT 0,
                    retry_after_seconds INTEGER,
                    error TEXT
                );
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO settings (id, enabled, interval_hours, sources_json, max_detail_pages_per_run)
                VALUES (1, 0, ?, ?, ?)
                """,
                (DEFAULT_INTERVAL_HOURS, json.dumps(DEFAULT_SOURCES), DEFAULT_MAX_DETAILS),
            )
            columns={row['name'] for row in conn.execute('PRAGMA table_info(campaigns)')}
            if 'last_access_mode' not in columns:
                conn.execute("ALTER TABLE campaigns ADD COLUMN last_access_mode TEXT NOT NULL DEFAULT 'public'")
            if 'details_json' not in columns:
                conn.execute("ALTER TABLE campaigns ADD COLUMN details_json TEXT NOT NULL DEFAULT '{}'")

    def settings(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        return {
            "enabled": bool(row["enabled"]),
            "interval_hours": int(row["interval_hours"]),
            "sources": json.loads(row["sources_json"]),
            "max_detail_pages_per_run": int(row["max_detail_pages_per_run"]),
            "updated_at": row["updated_at"],
            "next_due_at": row["next_due_at"],
            "worker_running": bool(row["run_in_progress"]),
        }

    def configure(self, settings: Mapping[str, Any]) -> dict[str, Any]:
        cur = self.settings()
        enabled = settings.get('enabled',cur['enabled'])
        if not isinstance(enabled,bool):
            raise ValueError('enabled must be a boolean')
        interval_hours = settings.get('interval_hours',cur['interval_hours'])
        if isinstance(interval_hours,bool) or not isinstance(interval_hours,int) or not 1 <= interval_hours <= 168:
            raise ValueError('interval_hours must be an integer from 1 to 168')
        max_details = max(1, min(DEFAULT_MAX_DETAILS, int(settings.get("max_detail_pages_per_run", cur["max_detail_pages_per_run"]))))
        if "sources" in settings:
            raw_sources = settings["sources"]
            if isinstance(raw_sources, str):
                items = [s.strip() for s in re.split(r"[\n,]+", raw_sources) if s.strip()]
            elif isinstance(raw_sources,list) and all(isinstance(s,str) for s in raw_sources):
                items = [s.strip() for s in raw_sources if s.strip()]
            else:
                raise ValueError('sources must be a list of HTTPS URLs')
            if not items or len(items)>10:
                raise ValueError('Provide between 1 and 10 source URLs')
            sources = list(dict.fromkeys(validate_url(s) for s in items))
        else:
            sources = cur["sources"]
        now_iso = _iso(_utc_now())
        next_due = cur["next_due_at"]
        if enabled and not next_due:
            next_due = now_iso
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE settings
                SET enabled = ?, interval_hours = ?, sources_json = ?, max_detail_pages_per_run = ?,
                    updated_at = ?, next_due_at = ?
                WHERE id = 1
                """,
                (int(enabled), interval_hours, json.dumps(sources), max_details, now_iso, next_due),
            )
        return self.settings()

    def is_due(self, now: datetime | str | None = None) -> bool:
        cfg = self.settings()
        if not cfg["enabled"]:
            return False
        if not cfg["next_due_at"]:
            return True
        current = _parse_iso(now) or _utc_now()
        due_at = _parse_iso(cfg["next_due_at"])
        return due_at is None or current >= due_at

    def status(self) -> dict[str, Any]:
        with self._connect() as conn:
            srow = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
            recent_cutoff = _iso(_utc_now() - timedelta(hours=24))
            counts_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_campaigns,
                    SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_campaigns,
                    SUM(CASE WHEN rules_status = 'verified' THEN 1 ELSE 0 END) AS verified_rules,
                    SUM(CASE WHEN rules_status = 'access_required' THEN 1 ELSE 0 END) AS access_required,
                    SUM(CASE WHEN rules_status = 'summary_only' THEN 1 ELSE 0 END) AS summary_only,
                    SUM(CASE WHEN last_changed_at IS NOT NULL AND last_changed_at >= ? THEN 1 ELSE 0 END) AS changed_recently
                FROM campaigns
                """,
                (recent_cutoff,),
            ).fetchone()
            last_run_row = conn.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1").fetchone()
        run_in_progress = bool(srow["run_in_progress"]) or self._run_lock.locked()
        return {
            "enabled": bool(srow["enabled"]),
            "worker_running": run_in_progress,
            "run_in_progress": run_in_progress,
            "interval_hours": int(srow["interval_hours"]),
            "sources": json.loads(srow["sources_json"]),
            "last_checked_at": srow["last_checked_at"],
            "next_due_at": srow["next_due_at"],
            "is_due": self.is_due(),
            "counts": {k: int(counts_row[k] or 0) for k in counts_row.keys()},
            "last_run": dict(last_run_row) if last_run_row else None,
        }

    def list_campaigns(
        self,
        status: str | None = None,
        rules_status: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if rules_status:
            clauses.append("rules_status = ?")
            params.append(rules_status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM campaigns {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM campaigns {where} ORDER BY last_seen_at DESC LIMIT ?",
                [*params, max(1, int(limit))],
            ).fetchall()
        return {"items": [dict(r) for r in rows], "total": int(total)}

    def history(self, campaign_id: str, limit: int = 50) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM rules_history WHERE campaign_id = ? ORDER BY id DESC LIMIT ?",
                (campaign_id, max(1, int(limit))),
            ).fetchall()
        return {"campaign_id": campaign_id, "items": [dict(r) for r in rows]}

    def recover_interrupted_runs(self):
        """Called once at startup of the single configured backend worker."""
        with self._connect() as conn:
            conn.execute("UPDATE runs SET status='interrupted', finished_at=?, error='Backend stopped before collection completed' WHERE status='running'",(_iso(_utc_now()),))
            conn.execute('UPDATE settings SET run_in_progress=0 WHERE id=1')

    def _robots_allowed(self, url: str, cache: dict[str, robotparser.RobotFileParser | None]) -> bool:
        parsed = urllib_parse.urlsplit(url)
        host = (parsed.hostname or "").lower()
        if host not in cache:
            robots_url = f"https://{host}/robots.txt"
            res = self._fetcher(robots_url)
            if res.status_code == 200 and not res.error:
                rp = robotparser.RobotFileParser()
                rp.parse(res.body.splitlines())
                cache[host] = rp
            elif res.status_code in (404,410):
                cache[host] = None
            else:
                raise CollectionBlocked(f'robots_unavailable:http_{res.status_code}',_parse_retry_after(res.headers) or 3600)
        rp = cache[host]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def run_once(self, trigger: str = "manual", force: bool = True) -> dict[str, Any]:
        if not force and not self.is_due():
            return {"status": "skipped", "reason": "not_due", "next_due_at": self.settings()["next_due_at"]}
        if not self._run_lock.acquire(blocking=False):
            return {"status": "skipped", "reason": "run_in_progress"}
        try:
            current=self.status()
            due=_parse_iso(current.get('next_due_at'))
            if (current.get('last_run') or {}).get('status')=='blocked' and due and _utc_now()<due:
                return {'status':'skipped','reason':'source_backoff','next_due_at':current['next_due_at']}
            return self._run_claimed(trigger)
        finally:
            self._run_lock.release()

    def _run_claimed(self, trigger):

        run_id = uuid.uuid4().hex[:12]
        started = _utc_now()
        started_iso = _iso(started)
        cfg = self.settings()
        counters = {
            "sources_checked": 0,
            "links_discovered": 0,
            "details_fetched": 0,
            "campaigns_new": 0,
            "campaigns_updated": 0,
            "rules_revisions_added": 0,
            "access_required_count": 0,
            "failed_fetches": 0,
        }
        retry_after: int | None = None
        run_status = "ok"
        run_error: str | None = None

        with self._connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            if conn.execute('SELECT run_in_progress FROM settings WHERE id=1').fetchone()[0]:
                return {'status':'skipped','reason':'run_in_progress'}
            conn.execute("UPDATE settings SET run_in_progress = 1 WHERE id = 1")
            conn.execute(
                "INSERT INTO runs (run_id, trigger, started_at, status) VALUES (?, ?, ?, 'running')",
                (run_id, trigger, started_iso),
            )

        try:
            robots_cache: dict[str, robotparser.RobotFileParser | None] = {}
            discovered: list[str] = []
            seen_links: set[str] = set()
            titles={}

            for source_url in cfg["sources"]:
                safe_source = validate_url(source_url)
                counters["sources_checked"] += 1
                if not self._robots_allowed(safe_source, robots_cache):
                    counters["failed_fetches"] += 1
                    run_status = "blocked"
                    run_error = f"robots_disallowed:{safe_source}"
                    continue
                res = self._fetcher(safe_source)
                if res.status_code in (403, 429):
                    counters["failed_fetches"] += 1
                    retry_after = _parse_retry_after(res.headers) or max(retry_after or 0, 3600)
                    run_status = "blocked"
                    run_error = f"http_{res.status_code}"
                    break
                if res.status_code != 200 or res.error:
                    counters["failed_fetches"] += 1
                    run_status = "partial"
                    run_error = res.error or f"http_{res.status_code}"
                    continue
                parser = _DiscoveryLinkParser(res.final_url or safe_source)
                parser.feed(res.body[:MAX_BODY_BYTES])
                titles.update(parser.titles)
                source_links=[safe_source] if _CAMPAIGN_LINK_RE.match(urllib_parse.urlsplit(safe_source).path) else []
                if not source_links and not parser.links:
                    run_status='partial'
                    run_error='No campaign links were found in the accessible HTML; dynamic or gated content may require a different connector.'
                for link in [*source_links,*parser.links]:
                    if link not in seen_links:
                        seen_links.add(link)
                        discovered.append(link)

            counters["links_discovered"] = len(discovered)
            # Save every observed listing immediately; bounded detail checks
            # enrich these rows later instead of hiding unprocessed campaigns.
            observed_at=_iso(_utc_now())
            with self._connect() as conn:
                for url in discovered:
                    cid=_campaign_id_for_url(url)
                    label=titles.get(url) or url.rstrip('/').rsplit('/',1)[-1]
                    inserted=conn.execute("""INSERT OR IGNORE INTO campaigns
                        (campaign_id,source_url,title,status,rules_status,first_seen_at,last_seen_at,last_checked_at)
                        VALUES (?,?,?,'observed','pending',?,?, '')""",(cid,url,label,observed_at,observed_at)).rowcount
                    counters['campaigns_new']+=inserted
                    conn.execute('UPDATE campaigns SET last_seen_at=? WHERE campaign_id=?',(observed_at,cid))
            max_details = min(DEFAULT_MAX_DETAILS, int(cfg["max_detail_pages_per_run"]))

            # New and least-recently-checked campaigns get their turn; a fixed
            # first page must not starve every campaign after position twenty.
            with self._connect() as conn:
                checked={r['campaign_id']:r['last_checked_at'] for r in conn.execute('SELECT campaign_id,last_checked_at FROM campaigns')}
            discovered.sort(key=lambda url:checked.get(_campaign_id_for_url(url),'') or '')
            deduped_links={}
            for url in discovered:
                deduped_links.setdefault(_campaign_id_for_url(url),url)
            for detail_url in list(deduped_links.values())[:max_details]:
                if run_status == "blocked":
                    break
                if not self._robots_allowed(detail_url, robots_cache):
                    counters["failed_fetches"] += 1
                    continue
                counters["details_fetched"] += 1
                res = self._fetcher(detail_url)
                now_iso = _iso(_utc_now())
                cid = _campaign_id_for_url(detail_url)

                if res.status_code in (403, 429):
                    counters["failed_fetches"] += 1
                    retry_after = _parse_retry_after(res.headers) or max(retry_after or 0, 3600)
                    run_status = "blocked"
                    run_error = f"http_{res.status_code}"
                    self._record_failed_fetch(cid, detail_url, res.status_code, f"http_{res.status_code}", now_iso)
                    break
                if res.status_code != 200 or res.error:
                    counters["failed_fetches"] += 1
                    if run_status == "ok":
                        run_status = "partial"
                    self._record_failed_fetch(cid, detail_url, res.status_code, res.error or f"http_{res.status_code}", now_iso)
                    continue

                dparser = _DetailPageParser()
                dparser.feed(res.body[:MAX_BODY_BYTES])
                parsed = dparser.extract(fallback_title=detail_url.rsplit("/", 1)[-1])
                sections={key:'\n'.join(chunks)[:12000] for key,chunks in list(dparser.sections.items())[:24]
                          if key!='__top__' and chunks}
                observed_details={'schema_version':1,'sections':sections,'access_mode':res.access_mode,
                                  'source_url':detail_url,'observed_at':now_iso,
                                  'source_sha256':_sha256_text(res.body),'coverage':'visible HTML sections; not a complete platform export'}
                final_path=urllib_parse.urlsplit(res.final_url or detail_url).path.casefold()
                if any(part in {'login','sign-in','signin','auth'} for part in final_path.split('/')):
                    parsed.update(rules_status='access_required',verified_rules=None)
                is_new, is_updated, rev_added = self._upsert_campaign(
                    cid=cid,
                    source_url=detail_url,
                    parsed=parsed,
                    status_code=res.status_code,
                    observed_at=now_iso,
                )
                with self._connect() as conn:
                    conn.execute('UPDATE campaigns SET last_access_mode=?,details_json=? WHERE campaign_id=?',(res.access_mode,json.dumps(observed_details,ensure_ascii=False),cid))
                counters["campaigns_new"] += int(is_new)
                counters["campaigns_updated"] += int(is_updated)
                counters["rules_revisions_added"] += int(rev_added)
                if parsed["rules_status"] == "access_required":
                    counters["access_required_count"] += 1

            finished = _utc_now()
            finished_iso = _iso(finished)
            backoff_delta = timedelta(seconds=max(retry_after or 0,int(cfg['interval_hours'])*3600))
            next_due_iso = _iso(finished + backoff_delta)

            with self._connect() as conn:
                conn.execute(
                    """
                    UPDATE runs
                    SET finished_at = ?, status = ?, sources_checked = ?, links_discovered = ?,
                        details_fetched = ?, campaigns_new = ?, campaigns_updated = ?,
                        rules_revisions_added = ?, access_required_count = ?, failed_fetches = ?,
                        retry_after_seconds = ?, error = ?
                    WHERE run_id = ?
                    """,
                    (
                        finished_iso, run_status, counters["sources_checked"], counters["links_discovered"],
                        counters["details_fetched"], counters["campaigns_new"], counters["campaigns_updated"],
                        counters["rules_revisions_added"], counters["access_required_count"], counters["failed_fetches"],
                        retry_after, run_error, run_id,
                    ),
                )
                conn.execute(
                    "UPDATE settings SET last_checked_at = ?, next_due_at = ? WHERE id = 1",
                    (finished_iso, next_due_iso),
                )
                run_row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            return dict(run_row)
        except CollectionBlocked as exc:
            finished=_utc_now()
            with self._connect() as conn:
                conn.execute("UPDATE runs SET finished_at=?,status='blocked',failed_fetches=1,retry_after_seconds=?,error=? WHERE run_id=?",(_iso(finished),exc.retry_after,str(exc),run_id))
                conn.execute('UPDATE settings SET last_checked_at=?,next_due_at=? WHERE id=1',(_iso(finished),_iso(finished+timedelta(seconds=max(exc.retry_after,int(cfg['interval_hours'])*3600)))))
                return dict(conn.execute('SELECT * FROM runs WHERE run_id=?',(run_id,)).fetchone())
        except Exception as exc:  # noqa: BLE001
            finished_iso = _iso(_utc_now())
            with self._connect() as conn:
                conn.execute(
                    "UPDATE runs SET finished_at = ?, status = 'error', error = ? WHERE run_id = ?",
                    (finished_iso, str(exc), run_id),
                )
                retry_at=_iso(_utc_now()+timedelta(hours=int(cfg['interval_hours'])))
                conn.execute('UPDATE settings SET last_checked_at=?,next_due_at=? WHERE id=1',(finished_iso,retry_at))
            raise
        finally:
            with self._connect() as conn:
                conn.execute("UPDATE settings SET run_in_progress = 0 WHERE id = 1")

    def _record_failed_fetch(
        self, cid: str, source_url: str, status_code: int, error: str, observed_at: str
    ) -> None:
        with self._connect() as conn:
            existing = conn.execute("SELECT campaign_id FROM campaigns WHERE campaign_id = ?", (cid,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE campaigns SET last_fetch_status = ?, last_error = ?, last_checked_at = ? WHERE campaign_id = ?",
                    (status_code, error, observed_at, cid),
                )

    def _upsert_campaign(
        self,
        cid: str,
        source_url: str,
        parsed: Mapping[str, Any],
        status_code: int,
        observed_at: str,
    ) -> tuple[bool, bool, bool]:
        rules_status = parsed["rules_status"]
        verified_rules = parsed["verified_rules"]
        new_sha = _sha256_text(verified_rules) if verified_rules else None

        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM campaigns WHERE campaign_id = ?", (cid,)).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO campaigns (
                        campaign_id, source_url, title, status, rules_status, summary,
                        verified_rules_text, verified_rules_sha256, verified_rules_at,
                        last_fetch_status, last_error, first_seen_at, last_seen_at,
                        last_checked_at, last_changed_at
                    ) VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                    """,
                    (
                        cid, source_url, parsed["title"], rules_status, parsed["summary"],
                        verified_rules, new_sha, observed_at if verified_rules else None,
                        status_code, observed_at, observed_at, observed_at,
                        observed_at if verified_rules else None,
                    ),
                )
                rev_added = False
                if verified_rules and new_sha:
                    conn.execute(
                        """
                        INSERT INTO rules_history (
                            campaign_id, observed_at, rules_status, rules_sha256, raw_quote, source_url, change_type
                        ) VALUES (?, ?, 'verified', ?, ?, ?, 'initial')
                        """,
                        (cid, observed_at, new_sha, verified_rules, source_url),
                    )
                    rev_added = True
                return True, False, rev_added

            prev_sha = existing["verified_rules_sha256"]
            keep_rules_text = existing["verified_rules_text"]
            keep_rules_sha = prev_sha
            keep_rules_at = existing["verified_rules_at"]
            last_changed = existing["last_changed_at"]
            rev_added = False

            if verified_rules and new_sha:
                keep_rules_text = verified_rules
                keep_rules_sha = new_sha
                keep_rules_at = observed_at
                if new_sha != prev_sha:
                    last_changed = observed_at
                    conn.execute(
                        """
                        INSERT INTO rules_history (
                            campaign_id, observed_at, rules_status, rules_sha256, raw_quote, source_url, change_type
                        ) VALUES (?, ?, 'verified', ?, ?, ?, ?)
                        """,
                        (cid, observed_at, new_sha, verified_rules, source_url, "updated" if prev_sha else "initial"),
                    )
                    rev_added = True

            changed = rev_added or existing["title"] != parsed["title"] or existing["rules_status"] != rules_status
            conn.execute(
                """
                UPDATE campaigns
                SET title = ?, status = 'active', rules_status = ?, summary = ?,
                    verified_rules_text = ?, verified_rules_sha256 = ?, verified_rules_at = ?,
                    last_fetch_status = ?, last_error = NULL,
                    last_seen_at = ?, last_checked_at = ?, last_changed_at = ?
                WHERE campaign_id = ?
                """,
                (
                    parsed["title"], rules_status, parsed["summary"],
                    keep_rules_text, keep_rules_sha, keep_rules_at,
                    status_code, observed_at, observed_at, last_changed, cid,
                ),
            )
            return False, changed, rev_added
