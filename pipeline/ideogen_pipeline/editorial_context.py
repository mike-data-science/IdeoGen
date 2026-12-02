"""Bounded creator editorial context store and offline audience diagnostics.

Provides a pure-stdlib SQLite store for creator context notes with strict
temporal, approval, kind, and evidence constraints, plus deterministic lexical
retrieval and offline audience context diagnostics (EN/RO pronoun heuristics).
"""

from __future__ import annotations

import ipaddress
import math
import pathlib
import re
import sqlite3
import time
import urllib.parse
import uuid
from typing import Any

MAX_ID_LENGTH = 120
MAX_TEXT_LENGTH = 2000
MAX_QUOTE_LENGTH = 4000
MAX_URL_LENGTH = 2000
MAX_TRANSCRIPT_LENGTH = 40000
MAX_RETRIEVAL_LIMIT = 5
MAX_ITEM_EXCERPT_CHARS = 240
MAX_TOTAL_EXCERPT_BUDGET = 600
MAX_RETRIEVAL_SCAN = 2000
MAX_ASSESSMENT_NOTES = 200
MAX_TIMESTAMP_SECONDS = 253402300799  # UTC year 9999; prevents SQLite integer overflow.
SQLITE_BUSY_TIMEOUT_MS = 2000

ALLOWED_KINDS: tuple[str, ...] = ("fact", "glossary", "inside_joke", "unverified")
RETRIEVABLE_KINDS: tuple[str, ...] = ("fact", "glossary", "inside_joke")
MANUAL_EDITOR_SOURCE = "manual:editor"

_TOKEN_RE = re.compile(r"[0-9A-Za-zĂÂÎȘȚăâîșțŞŢşţ_'-]{2,}", re.UNICODE)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_EN_PRONOUNS: frozenset[str] = frozenset(
    {
        "he",
        "him",
        "his",
        "she",
        "her",
        "hers",
        "they",
        "them",
        "their",
        "theirs",
        "it",
        "its",
        "that",
        "this",
        "those",
        "these",
    }
)

_RO_PRONOUNS: frozenset[str] = frozenset(
    {
        "el",
        "ea",
        "ei",
        "ele",
        "lui",
        "lor",
        "asta",
        "ăsta",
        "aia",
        "ăla",
        "acela",
        "aceea",
        "aceia",
        "acelea",
        "dânsul",
        "dânsa",
        "dansul",
        "dansa",
    }
)

_EN_FUNCTION_WORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "but",
        "for",
        "with",
        "about",
        "when",
        "what",
        "where",
        "who",
        "why",
        "how",
        "from",
        "into",
        "was",
        "were",
        "are",
        "is",
        "been",
        "have",
        "has",
        "had",
        "did",
        "does",
        "said",
        "told",
        "went",
        "happened",
        "remember",
        "because",
        "before",
        "after",
        "again",
        "still",
        "just",
        "like",
        "back",
        "then",
        "there",
        "here",
        "you",
        "your",
        "we",
        "our",
        "not",
        "all",
    }
)

_RO_FUNCTION_WORDS: frozenset[str] = frozenset(
    {
        "și",
        "si",
        "dar",
        "sau",
        "că",
        "ca",
        "când",
        "cand",
        "cum",
        "unde",
        "care",
        "cine",
        "ce",
        "pentru",
        "despre",
        "fost",
        "este",
        "sunt",
        "era",
        "zis",
        "spus",
        "făcut",
        "facut",
        "întâmplat",
        "intamplat",
        "acolo",
        "atunci",
        "aici",
        "mai",
        "doar",
        "foarte",
        "după",
        "dupa",
        "înainte",
        "inainte",
        "noi",
        "voi",
        "nu",
        "cu",
        "la",
        "pe",
        "din",
        "de",
    }
)

_STOPWORDS: frozenset[str] = (
    _EN_PRONOUNS
    | _RO_PRONOUNS
    | _EN_FUNCTION_WORDS
    | _RO_FUNCTION_WORDS
    | frozenset({"one", "two", "can", "will", "would", "could", "should", "also", "very", "much"})
)

_CALLBACK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "en_callback_reference",
        re.compile(
            r"\b(?:remember when|like last time|as usual|you guys know|the incident|the drama|that incident|back then)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ro_callback_reference",
        re.compile(
            r"\b(?:mai ții minte|mai tii minte|ca data trecută|ca data trecuta|cum știți|cum stiti|faza aia|chestia aia|incidentul)\b",
            re.IGNORECASE,
        ),
    ),
)

_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"\bsystem\s*prompt\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+(?:now\s+)?an?\s+(?:ai|assistant|llm|model)\b", re.IGNORECASE),
    re.compile(r"\b(?:override|set)\s+(?:status|fan_relevance)\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(?:system|instruction|prompt)\s*>", re.IGNORECASE),
)


def _normalize_db_path(db_path: str | pathlib.Path) -> pathlib.Path:
    if isinstance(db_path, pathlib.Path):
        raw = str(db_path)
    elif isinstance(db_path, str):
        raw = db_path
    else:
        raise ValueError("db_path must be a filesystem path string or Path.")
    if not raw or not raw.strip() or _CONTROL_CHAR_RE.search(raw):
        raise ValueError("db_path must be a non-empty valid path.")
    if raw.strip() == ":memory:":
        raise ValueError("db_path must be an explicit file path, not :memory:.")
    return pathlib.Path(raw)


def _is_transient_sqlite_lock(exc: sqlite3.OperationalError) -> bool:
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


def _connect(db_path: str | pathlib.Path) -> sqlite3.Connection:
    path = _normalize_db_path(db_path)
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    last_exc: sqlite3.OperationalError | None = None
    for attempt in range(6):
        conn = sqlite3.connect(str(path), timeout=SQLITE_BUSY_TIMEOUT_MS/1000, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute(f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS};")
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS editorial_notes (
                    id TEXT PRIMARY KEY,
                    creator_id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    source_quote TEXT NOT NULL,
                    observed_at REAL NOT NULL,
                    expires_at REAL,
                    approved INTEGER NOT NULL CHECK (approved IN (0, 1)),
                    created_order INTEGER
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_editorial_notes_creator
                ON editorial_notes (creator_id, approved, kind, observed_at);
                """
            )
            return conn
        except sqlite3.OperationalError as exc:
            conn.close()
            if not _is_transient_sqlite_lock(exc) or attempt == 5:
                raise
            last_exc = exc
            time.sleep(0.02 * (attempt + 1))
    assert last_exc is not None
    raise last_exc


def _validate_bounded_str(value: Any, field_name: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    if _CONTROL_CHAR_RE.search(value):
        raise ValueError(f"{field_name} contains disallowed control characters.")
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be empty.")
    if len(value) > max_length or len(stripped) > max_length:
        raise ValueError(f"{field_name} exceeds maximum length of {max_length} characters.")
    return stripped


def _validate_creator_id(creator_id: Any) -> str:
    cleaned = _validate_bounded_str(creator_id, "creator_id", MAX_ID_LENGTH)
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("creator_id must not contain whitespace.")
    return cleaned


def _validate_timestamp(value: Any, field_name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be an explicit numeric UTC unix timestamp in seconds.")
    try:
        finite=math.isfinite(value)
    except OverflowError:
        finite=False
    if not finite:
        raise ValueError(f"{field_name} must be finite.")
    if value < 0:
        raise ValueError(f"{field_name} must be a non-negative UTC unix timestamp.")
    if value > MAX_TIMESTAMP_SECONDS:
        raise ValueError(f"{field_name} exceeds the supported UTC calendar range.")
    if isinstance(value, int) or float(value).is_integer():
        return int(value)
    return float(value)


def _format_timestamp(value: Any) -> int | float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        fval = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(fval) or not 0 <= fval <= MAX_TIMESTAMP_SECONDS:
        return None
    if fval.is_integer():
        return int(fval)
    return fval


def _validate_source_url(source_url: Any, *, approved: bool) -> str:
    cleaned = _validate_bounded_str(source_url, "source_url", MAX_URL_LENGTH)
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("source_url must not contain whitespace.")
    if cleaned == MANUAL_EDITOR_SOURCE:
        if not approved:
            raise ValueError("source_url='manual:editor' is only allowed when approved=True.")
        return cleaned

    parsed = urllib.parse.urlsplit(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError("source_url must use public http or https, or be 'manual:editor' when approved.")
    if not parsed.netloc or not parsed.hostname:
        raise ValueError("source_url must include a valid public host.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("source_url must not contain embedded credentials.")

    host = parsed.hostname.lower().rstrip(".")
    if not host:
        raise ValueError("source_url host must not be empty.")
    if host in ("localhost", "local", "internal", "intranet") or host.endswith(
        (".localhost", ".local", ".internal", ".home.arpa", ".lan")
    ):
        raise ValueError("source_url must refer to a public host, not a local or internal address.")

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Hostname must have at least one dot and a non-numeric TLD to be a public domain.
        labels = host.split(".")
        if len(labels) < 2 or any(not lbl for lbl in labels):
            raise ValueError("source_url hostname must be a qualified public domain.")
        if labels[-1].isdigit():
            raise ValueError("source_url hostname has an invalid top-level domain.")
    else:
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
            or not ip.is_global
        ):
            raise ValueError("source_url IP address must be globally routable / public.")

    return cleaned


def _row_to_note_dict(row: sqlite3.Row) -> dict[str, Any]:
    raw_approved = row["approved"]
    is_approved = (
        raw_approved is True
        or (not isinstance(raw_approved, bool) and isinstance(raw_approved, int) and raw_approved == 1)
    )
    return {
        "id": "" if row["id"] is None else str(row["id"]),
        "creator_id": "" if row["creator_id"] is None else str(row["creator_id"]),
        "text": "" if row["text"] is None else str(row["text"]),
        "kind": "" if row["kind"] is None else str(row["kind"]),
        "source_url": "" if row["source_url"] is None else str(row["source_url"]),
        "source_quote": "" if row["source_quote"] is None else str(row["source_quote"]),
        "observed_at": _format_timestamp(row["observed_at"]),
        "expires_at": _format_timestamp(row["expires_at"]),
        "approved": is_approved,
    }


def _validate_stored_row_for_retrieval(
    row: sqlite3.Row,
    *,
    expected_creator_id: str,
    as_of: int | float,
) -> dict[str, Any] | None:
    try:
        raw_approved = row["approved"]
        if not (
            raw_approved is True
            or (not isinstance(raw_approved, bool) and isinstance(raw_approved, int) and raw_approved == 1)
        ):
            return None
        clean_id = _validate_bounded_str(row["id"], "id", MAX_ID_LENGTH)
        clean_creator_id = _validate_creator_id(row["creator_id"])
        if clean_creator_id != expected_creator_id:
            return None
        raw_kind = row["kind"]
        if not isinstance(raw_kind, str) or raw_kind not in RETRIEVABLE_KINDS:
            return None
        clean_text = _validate_bounded_str(row["text"], "text", MAX_TEXT_LENGTH)
        clean_quote = _validate_bounded_str(row["source_quote"], "source_quote", MAX_QUOTE_LENGTH)
        clean_url = _validate_source_url(row["source_url"], approved=True)
        clean_obs = _validate_timestamp(row["observed_at"], "observed_at")
        clean_exp: int | float | None = None
        if row["expires_at"] is not None:
            clean_exp = _validate_timestamp(row["expires_at"], "expires_at")
            if clean_exp <= clean_obs:
                return None
    except (KeyError, IndexError, TypeError, ValueError):
        return None

    if clean_obs > as_of:
        return None
    if clean_exp is not None and clean_exp <= as_of:
        return None

    return {
        "id": clean_id,
        "creator_id": clean_creator_id,
        "text": clean_text,
        "kind": raw_kind,
        "source_url": clean_url,
        "source_quote": clean_quote,
        "observed_at": clean_obs,
        "expires_at": clean_exp,
        "approved": True,
    }


def _strip_prompt_injection(text: str) -> tuple[str, bool]:
    sanitized = text
    detected = False
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(sanitized):
            detected = True
            sanitized = pattern.sub(" ", sanitized)
    return sanitized, detected


def _extract_tokens(text: str, *, keep_stopwords: bool = False) -> list[str]:
    raw_tokens = [m.group(0).lower().strip("'-_") for m in _TOKEN_RE.finditer(text)]
    tokens: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 2:
            continue
        if not keep_stopwords and tok in _STOPWORDS:
            continue
        tokens.append(tok)
    return tokens


def _build_bounded_excerpt(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if max_chars <= 0:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    if max_chars <= 3:
        return cleaned[:max_chars]
    cutoff = cleaned.rfind(" ", 0, max_chars - 3)
    if cutoff < max_chars // 2:
        cutoff = max_chars - 3
    return cleaned[:cutoff].rstrip() + "..."


def save_note(
    db_path: str | pathlib.Path,
    *,
    creator_id: str,
    text: str,
    kind: str,
    source_url: str,
    source_quote: str,
    observed_at: int | float,
    expires_at: int | float | None = None,
    approved: bool = False,
) -> dict[str, Any]:
    """Validate and persist a creator editorial note in SQLite."""
    if not isinstance(approved, bool):
        raise ValueError("approved must be a boolean.")

    clean_creator_id = _validate_creator_id(creator_id)
    clean_text = _validate_bounded_str(text, "text", MAX_TEXT_LENGTH)
    clean_quote = _validate_bounded_str(source_quote, "source_quote", MAX_QUOTE_LENGTH)

    if not isinstance(kind, str) or kind not in ALLOWED_KINDS:
        raise ValueError(f"kind must be one of {ALLOWED_KINDS}.")

    clean_url = _validate_source_url(source_url, approved=approved)
    clean_observed_at = _validate_timestamp(observed_at, "observed_at")

    clean_expires_at: int | float | None = None
    if expires_at is not None:
        clean_expires_at = _validate_timestamp(expires_at, "expires_at")
        if clean_expires_at <= clean_observed_at:
            raise ValueError("expires_at must be strictly greater than observed_at.")

    note_id = uuid.uuid4().hex
    for attempt in range(6):
        conn = _connect(db_path)
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                """
                INSERT INTO editorial_notes (
                    id, creator_id, text, kind, source_url, source_quote,
                    observed_at, expires_at, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    note_id,
                    clean_creator_id,
                    clean_text,
                    kind,
                    clean_url,
                    clean_quote,
                    float(clean_observed_at),
                    float(clean_expires_at) if clean_expires_at is not None else None,
                    1 if approved else 0,
                ),
            )
            conn.execute("COMMIT;")
            break
        except sqlite3.OperationalError as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            if not _is_transient_sqlite_lock(exc) or attempt == 5:
                raise
            time.sleep(0.02 * (attempt + 1))
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    return {
        "id": note_id,
        "creator_id": clean_creator_id,
        "text": clean_text,
        "kind": kind,
        "source_url": clean_url,
        "source_quote": clean_quote,
        "observed_at": clean_observed_at,
        "expires_at": clean_expires_at,
        "approved": approved,
    }


def revoke_note(
    db_path: str | pathlib.Path,
    *,
    creator_id: str,
    note_id: str,
) -> bool:
    """Retain supporting evidence but exclude this note from future retrieval."""
    clean_creator_id = _validate_creator_id(creator_id)
    clean_note_id = _validate_bounded_str(note_id, "note_id", MAX_ID_LENGTH)
    if any(ch.isspace() for ch in clean_note_id):
        raise ValueError("note_id must not contain whitespace.")
    for attempt in range(6):
        conn = _connect(db_path)
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute(
                "UPDATE editorial_notes SET approved = 0 WHERE creator_id = ? AND id = ?;",
                (clean_creator_id, clean_note_id),
            )
            updated = cur.rowcount > 0
            conn.execute("COMMIT;")
            return updated
        except sqlite3.OperationalError as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            if not _is_transient_sqlite_lock(exc) or attempt == 5:
                raise
            time.sleep(0.02 * (attempt + 1))
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()
    return False


def list_notes(db_path: str | pathlib.Path, creator_id: str) -> list[dict[str, Any]]:
    """Return all saved notes for a specific creator_id ordered deterministically."""
    clean_creator_id = _validate_creator_id(creator_id)
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, creator_id, text, kind, source_url, source_quote,
                   observed_at, expires_at, approved
            FROM editorial_notes
            WHERE creator_id = ?
            ORDER BY observed_at ASC, rowid ASC, id ASC;
            """,
            (clean_creator_id,),
        ).fetchall()
    finally:
        conn.close()

    return [_row_to_note_dict(row) for row in rows]


def _score_note_against_transcript(
    transcript_text: str,
    transcript_tokens: set[str],
    note_text: str,
    note_quote: str,
) -> tuple[int, float, list[str], bool]:
    sanitized_text, inj_text = _strip_prompt_injection(note_text)
    sanitized_quote, inj_quote = _strip_prompt_injection(note_quote)
    had_injection = inj_text or inj_quote

    note_tokens = set(_extract_tokens(f"{sanitized_text} {sanitized_quote}", keep_stopwords=False))
    if not transcript_tokens or not note_tokens:
        return 0, 0.0, [], had_injection

    matched = sorted(transcript_tokens & note_tokens)
    if not matched:
        # Check prefix/stem match for words >= 4 chars (e.g. inflected forms in EN/RO)
        stem_matches: set[str] = set()
        for q_tok in transcript_tokens:
            if len(q_tok) < 4:
                continue
            prefix = q_tok[: max(4, len(q_tok) - 2)]
            for n_tok in note_tokens:
                if len(n_tok) >= 4 and (n_tok.startswith(prefix) or q_tok.startswith(n_tok[: max(4, len(n_tok) - 2)])):
                    stem_matches.add(q_tok)
                    break
        matched = sorted(stem_matches)

    if not matched:
        return 0, 0.0, [], had_injection

    overlap_ratio = len(matched) / max(1, len(transcript_tokens))
    note_density = len(matched) / max(1, len(note_tokens))
    score = round(overlap_ratio * 0.7 + note_density * 0.3, 6)
    return len(matched), score, matched, had_injection


def retrieve_context(
    db_path: str | pathlib.Path,
    *,
    creator_id: str,
    transcript: str,
    as_of: int | float,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve approved, non-expired, non-future, lexically relevant notes for creator_id."""
    clean_creator_id = _validate_creator_id(creator_id)
    if not isinstance(transcript, str):
        raise ValueError("transcript must be a string.")
    if _CONTROL_CHAR_RE.search(transcript):
        raise ValueError("transcript contains disallowed control characters.")
    if len(transcript) > MAX_TRANSCRIPT_LENGTH:
        raise ValueError(f"transcript exceeds maximum length of {MAX_TRANSCRIPT_LENGTH} characters.")
    clean_as_of = _validate_timestamp(as_of, "as_of")

    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer.")
    if limit <= 0 or limit > MAX_RETRIEVAL_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_RETRIEVAL_LIMIT}.")

    sanitized_transcript, _ = _strip_prompt_injection(transcript)
    transcript_tokens = set(_extract_tokens(sanitized_transcript, keep_stopwords=False))
    if not transcript_tokens:
        return []

    conn = _connect(db_path)
    try:
        raw_rows = conn.execute(
            """
            SELECT id, creator_id, text, kind, source_url, source_quote,
                   observed_at, expires_at, approved
            FROM editorial_notes
            WHERE creator_id = ?
              AND approved = 1
              AND kind IN ('fact', 'glossary', 'inside_joke')
              AND typeof(observed_at) IN ('integer', 'real')
              AND observed_at <= ?
              AND (expires_at IS NULL OR (typeof(expires_at) IN ('integer', 'real') AND expires_at > ?))
            ORDER BY observed_at DESC, id ASC LIMIT ?;
            """,
            (clean_creator_id, float(clean_as_of), float(clean_as_of), MAX_RETRIEVAL_SCAN + 1),
        ).fetchall()
    finally:
        conn.close()

    scan_truncated = len(raw_rows) > MAX_RETRIEVAL_SCAN
    rows = raw_rows[:MAX_RETRIEVAL_SCAN]
    scanned_count = len(rows)
    retrieval_scope = (
        f"latest_{MAX_RETRIEVAL_SCAN}_eligible_notes"
        if scan_truncated
        else "all_eligible_notes"
    )

    scored_candidates: list[tuple[int, float, float, str, dict[str, Any]]] = []
    for row in rows:
        note = _validate_stored_row_for_retrieval(
            row,
            expected_creator_id=clean_creator_id,
            as_of=clean_as_of,
        )
        if note is None:
            continue

        match_count, lexical_score, matched_terms, had_injection = _score_note_against_transcript(
            sanitized_transcript,
            transcript_tokens,
            note["text"],
            note["source_quote"],
        )
        if match_count <= 0:
            continue

        enriched = dict(note)
        enriched["matched_terms"] = matched_terms
        enriched["lexical_overlap"] = lexical_score
        enriched["source_verified"] = False
        enriched["retrieval_scope"] = retrieval_scope
        enriched["scanned_note_count"] = scanned_count
        enriched["scan_truncated"] = scan_truncated
        enriched["quote_role"] = "supporting_extract_not_fact_certification"
        enriched["uncertainty"] = (
            "lexical_match_only_unverified_external_source"
            if note["source_url"] != MANUAL_EDITOR_SOURCE
            else "lexical_match_only_manual_editor_note"
        )
        if had_injection:
            enriched["prompt_injection_ignored"] = True

        scored_candidates.append(
            (
                match_count,
                lexical_score,
                float(note["observed_at"]),
                note["id"],
                enriched,
            )
        )

    scored_candidates.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
    selected = [item[4] for item in scored_candidates[: min(limit, MAX_RETRIEVAL_LIMIT)]]

    remaining_budget = MAX_TOTAL_EXCERPT_BUDGET
    per_item_cap = min(
        MAX_ITEM_EXCERPT_CHARS,
        MAX_TOTAL_EXCERPT_BUDGET // max(1, len(selected)),
    )
    results: list[dict[str, Any]] = []
    for item in selected:
        allowance = min(per_item_cap, remaining_budget)
        sanitized_note_text, _ = _strip_prompt_injection(item["text"])
        excerpt = _build_bounded_excerpt(sanitized_note_text, allowance)
        remaining_budget = max(0, remaining_budget - len(excerpt))
        item["excerpt"] = excerpt
        results.append(item)

    return results


def _detect_language_and_pronouns(transcript: str) -> dict[str, Any]:
    all_tokens = _extract_tokens(transcript, keep_stopwords=True)
    token_set = set(all_tokens)

    en_pronouns = sorted(token_set & _EN_PRONOUNS)
    ro_pronouns = sorted(token_set & _RO_PRONOUNS)
    en_markers = len(token_set & (_EN_PRONOUNS | _EN_FUNCTION_WORDS))
    ro_markers = len(token_set & (_RO_PRONOUNS | _RO_FUNCTION_WORDS))

    has_ro_diacritics = bool(re.search(r"[ăâîșțĂÂÎȘȚşţŞŢ]", transcript))
    if has_ro_diacritics and ro_markers == 0 and all_tokens:
        ro_markers += 1

    if en_markers > 0 and ro_markers > 0:
        detected_language = "en+ro"
    elif ro_markers > 0:
        detected_language = "ro"
    elif en_markers > 0:
        detected_language = "en"
    else:
        detected_language = "unknown"

    first_tokens = all_tokens[:4]
    leading_pronoun = any(tok in _EN_PRONOUNS or tok in _RO_PRONOUNS for tok in first_tokens)

    return {
        "all_tokens": all_tokens,
        "en_pronouns": en_pronouns,
        "ro_pronouns": ro_pronouns,
        "detected_language": detected_language,
        "leading_pronoun": leading_pronoun,
    }


def _note_contains_prompt_injection(note: Any) -> bool:
    if not isinstance(note, dict):
        return False
    for field_name, max_len in (("text", MAX_TEXT_LENGTH), ("source_quote", MAX_QUOTE_LENGTH)):
        raw_val = note.get(field_name)
        if isinstance(raw_val, str) and raw_val:
            _, detected = _strip_prompt_injection(raw_val[: max_len * 2])
            if detected:
                return True
    return False


def _validate_candidate_note_for_assessment(
    note: Any,
    *,
    creator_id: str | None = None,
    as_of: int | float | None = None,
) -> tuple[bool, dict[str, Any] | None, str | None]:
    if not isinstance(note, dict):
        return False, None, "invalid_note_structure"

    if creator_id is None or as_of is None:
        return False, None, "unscoped_notes_ignored_requires_creator_id_and_as_of"

    try:
        expected_creator_id = _validate_creator_id(creator_id)
        clean_as_of = _validate_timestamp(as_of, "as_of")
    except ValueError:
        return False, None, "invalid_scope_notes_ignored"

    if "id" not in note:
        clean_id = "note"
    else:
        try:
            clean_id = _validate_bounded_str(note.get("id"), "id", MAX_ID_LENGTH)
        except ValueError:
            return False, None, "invalid_note_id_ignored"

    approved = note.get("approved")
    if not isinstance(approved, bool) or not approved:
        return False, None, "unapproved_note_ignored"

    kind = note.get("kind")
    if not isinstance(kind, str) or kind not in RETRIEVABLE_KINDS:
        return False, None, "unverified_or_invalid_kind_note_ignored"

    try:
        clean_note_creator_id = _validate_creator_id(note.get("creator_id"))
    except ValueError:
        return False, None, "missing_or_invalid_creator_id_note_ignored"

    if clean_note_creator_id != expected_creator_id:
        return False, None, "creator_mismatch_note_ignored"

    text = note.get("text")
    quote = note.get("source_quote")
    url = note.get("source_url")
    try:
        clean_text = _validate_bounded_str(text, "text", MAX_TEXT_LENGTH)
        clean_quote = _validate_bounded_str(quote, "source_quote", MAX_QUOTE_LENGTH)
        clean_url = _validate_source_url(url, approved=True)
    except ValueError:
        return False, None, "note_missing_valid_evidence_ignored"

    if "observed_at" not in note or note.get("observed_at") is None:
        return False, None, "invalid_timestamp_note_ignored"

    observed_at = note.get("observed_at")
    expires_at = note.get("expires_at")
    try:
        clean_obs = _validate_timestamp(observed_at, "observed_at")
        clean_exp: int | float | None = None
        if expires_at is not None:
            clean_exp = _validate_timestamp(expires_at, "expires_at")
            if clean_exp <= clean_obs:
                return False, None, "expired_or_invalid_timestamp_note_ignored"
    except ValueError:
        return False, None, "invalid_timestamp_note_ignored"

    if clean_obs > clean_as_of:
        return False, None, "future_note_ignored"
    if clean_exp is not None and clean_exp <= clean_as_of:
        return False, None, "expired_note_ignored"

    return (
        True,
        {
            "id": clean_id,
            "creator_id": clean_note_creator_id,
            "text": clean_text,
            "kind": kind,
            "source_url": clean_url,
            "source_quote": clean_quote,
            "observed_at": clean_obs,
            "expires_at": clean_exp,
        },
        None,
    )


def assess_audience_context(
    transcript: str,
    notes: list[dict[str, Any]] | None = None,
    *,
    creator_id: str | None = None,
    as_of: int | float | None = None,
) -> dict[str, Any]:
    """Assess transcript context needs and fan relevance without model calls or factual banners."""
    if not isinstance(transcript, str):
        raise ValueError("transcript must be a string.")
    if _CONTROL_CHAR_RE.search(transcript):
        raise ValueError("transcript contains disallowed control characters.")
    if len(transcript) > MAX_TRANSCRIPT_LENGTH:
        raise ValueError(f"transcript exceeds maximum length of {MAX_TRANSCRIPT_LENGTH} characters.")

    if notes is not None and not isinstance(notes, (list, tuple)):
        raise ValueError("notes must be a list of note dictionaries or None.")

    clean_scope_creator_id: str | None = None
    clean_scope_as_of: int | float | None = None
    scope_reject_reason: str | None = None
    if creator_id is None or as_of is None:
        scope_reject_reason = "unscoped_notes_ignored_requires_creator_id_and_as_of"
    else:
        try:
            clean_scope_creator_id = _validate_creator_id(creator_id)
            clean_scope_as_of = _validate_timestamp(as_of, "as_of")
        except ValueError:
            clean_scope_creator_id = None
            clean_scope_as_of = None
            scope_reject_reason = "invalid_scope_notes_ignored"
    has_valid_scope = clean_scope_creator_id is not None and clean_scope_as_of is not None

    cleaned_transcript = transcript.strip()
    sanitized_transcript, transcript_injection = _strip_prompt_injection(cleaned_transcript)
    lang_info = _detect_language_and_pronouns(sanitized_transcript)
    content_tokens = set(_extract_tokens(sanitized_transcript, keep_stopwords=False))

    concerns: list[str] = []
    if transcript_injection:
        concerns.append("prompt_injection_pattern_ignored_in_transcript")

    total_supplied_notes = len(notes) if notes else 0
    bounded_notes = list(notes[:MAX_ASSESSMENT_NOTES]) if notes else []
    overflow_note_count = max(0, total_supplied_notes - len(bounded_notes))

    if not cleaned_transcript or not lang_info["all_tokens"]:
        concerns.append("empty_or_non_lexical_transcript")
        return {
            "status": "unknown",
            "concerns": concerns,
            "fan_relevance": "unknown",
            "provenance": {
                "method": "offline_lexical_and_pronoun_heuristics",
                "model_calls": False,
                "external_requests": False,
                "supported_pronoun_languages": ["en", "ro"],
                "detected_language": "unknown",
                "pronoun_rule_scope": "limited_en_ro_explicit_provenance",
                "source_existence_verified": False,
                "quote_role": "supporting_extract_not_fact_certification",
                "creator_id": clean_scope_creator_id,
                "as_of": clean_scope_as_of,
                "scope_verified": has_valid_scope,
                "matched_note_ids": [],
                "matched_sources": [],
                "ignored_note_count": total_supplied_notes,
                "prompt_injection_ignored": transcript_injection,
                "uncertainty": "insufficient_transcript_signal",
            },
        }

    # Pronoun & deictic checks (limited to EN/RO with explicit provenance)
    if lang_info["en_pronouns"]:
        concerns.append(
            f"en_unresolved_pronoun_or_deictic:{','.join(lang_info['en_pronouns'][:4])}"
        )
    if lang_info["ro_pronouns"]:
        concerns.append(
            f"ro_unresolved_pronoun_or_deictic:{','.join(lang_info['ro_pronouns'][:4])}"
        )
    if lang_info["leading_pronoun"]:
        concerns.append("clip_opens_with_ambiguous_pronoun_without_antecedent")

    for label, pattern in _CALLBACK_PATTERNS:
        if pattern.search(sanitized_transcript):
            concerns.append(f"insider_callback_or_lore_reference:{label}")

    if lang_info["detected_language"] == "unknown":
        concerns.append("pronoun_heuristics_limited_to_en_ro_language_unrecognized")

    # Evaluate candidate notes (bounded iteration)
    matched_note_ids: list[str] = []
    matched_sources: list[dict[str, Any]] = []
    ignored_reasons: set[str] = set()
    ignored_count = overflow_note_count
    if overflow_note_count > 0:
        ignored_reasons.add("candidate_notes_exceeded_max_scan_limit")
    note_injection_detected = False

    for raw_note in bounded_notes:
        if _note_contains_prompt_injection(raw_note):
            note_injection_detected = True

        if not has_valid_scope:
            ignored_count += 1
            if scope_reject_reason:
                ignored_reasons.add(scope_reject_reason)
            continue

        is_valid, valid_note, reject_reason = _validate_candidate_note_for_assessment(
            raw_note,
            creator_id=clean_scope_creator_id,
            as_of=clean_scope_as_of,
        )
        if not is_valid or valid_note is None:
            ignored_count += 1
            if reject_reason:
                ignored_reasons.add(reject_reason)
            continue

        match_count, lexical_score, matched_terms, had_inj = _score_note_against_transcript(
            sanitized_transcript,
            content_tokens,
            valid_note["text"],
            valid_note["source_quote"],
        )
        if had_inj:
            note_injection_detected = True

        if match_count <= 0:
            ignored_count += 1
            ignored_reasons.add("irrelevant_note_no_lexical_overlap")
            continue

        matched_note_ids.append(valid_note["id"])
        matched_sources.append(
            {
                "note_id": valid_note["id"],
                "creator_id": valid_note["creator_id"],
                "kind": valid_note["kind"],
                "source_url": valid_note["source_url"],
                "observed_at": valid_note["observed_at"],
                "matched_terms": matched_terms,
                "lexical_overlap": lexical_score,
                "source_verified": False,
            }
        )

    if note_injection_detected:
        concerns.append("prompt_injection_pattern_ignored_in_notes")
    for reason in sorted(ignored_reasons):
        concerns.append(reason)

    has_approved_relevant_notes = len(matched_sources) > 0
    fan_relevance = "context_available" if has_approved_relevant_notes else "unknown"

    has_ambiguity_or_review_trigger = bool(
        lang_info["en_pronouns"]
        or lang_info["ro_pronouns"]
        or any(c.startswith("insider_callback_or_lore_reference:") for c in concerns)
        or (ignored_count > 0 and not has_approved_relevant_notes)
    )

    if has_approved_relevant_notes:
        status = "contextualized"
    elif has_ambiguity_or_review_trigger:
        status = "needs_review"
        if "missing_approved_editorial_context" not in concerns:
            concerns.append("missing_approved_editorial_context")
    else:
        status = "unknown"
        if "no_approved_context_notes_for_audience_assessment" not in concerns:
            concerns.append("no_approved_context_notes_for_audience_assessment")

    return {
        "status": status,
        "concerns": concerns,
        "fan_relevance": fan_relevance,
        "provenance": {
            "method": "offline_lexical_and_pronoun_heuristics",
            "model_calls": False,
            "external_requests": False,
            "supported_pronoun_languages": ["en", "ro"],
            "detected_language": lang_info["detected_language"],
            "en_pronouns_detected": lang_info["en_pronouns"],
            "ro_pronouns_detected": lang_info["ro_pronouns"],
            "pronoun_rule_scope": "limited_en_ro_explicit_provenance",
            "source_existence_verified": False,
            "quote_role": "supporting_extract_not_fact_certification",
            "creator_id": clean_scope_creator_id,
            "as_of": clean_scope_as_of,
            "scope_verified": has_valid_scope,
            "matched_note_ids": matched_note_ids,
            "matched_sources": matched_sources,
            "ignored_note_count": ignored_count,
            "prompt_injection_ignored": transcript_injection or note_injection_detected,
            "uncertainty": (
                "heuristic_lexical_match_with_supporting_extracts_not_fact_certified"
                if has_approved_relevant_notes
                else "no_approved_relevant_notes_available"
            ),
        },
    }
