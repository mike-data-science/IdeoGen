"""YouTube Shorts and TikTok feedback loops via yt-dlp channel/profile sync.

Provides the same feedback loop functions as Instagram (connect, sync, cache
thumbnails, fetch video metrics, snapshot ladder, and auto-fit) for YouTube
Shorts and TikTok profiles without requiring developer app review.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from .. import config
from . import calibration

HTTP_TIMEOUT = 25.0


class SocialError(Exception):
    """User-actionable YouTube or TikTok sync failure."""


def _store_path(platform: str) -> Path:
    return config.home_dir() / f"{platform.lower()}.json"


def load_connection(platform: str) -> dict | None:
    path = _store_path(platform)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (json.JSONDecodeError, OSError):
        return None


def save_connection(platform: str, data: dict) -> None:
    path = _store_path(platform)
    config.ensure_home()
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def disconnect(platform: str) -> bool:
    path = _store_path(platform)
    if path.exists():
        path.unlink(missing_ok=True)
        return True
    return False


def _normalize_target(platform: str, raw_input: str) -> tuple[str, str]:
    """Return (username/handle, fetch_url) for YouTube or TikTok."""
    raw = raw_input.strip()
    if not raw:
        raise SocialError(f"Enter a {platform.title()} @handle or channel URL.")

    norm = platform.lower()
    if norm == "youtube":
        if raw.startswith("@"):
            handle = raw.lstrip("@").strip()
            return handle, f"https://www.youtube.com/@{handle}/shorts"
        url = raw if re.match(r"https?://", raw, re.I) else f"https://{raw}"
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        m = re.match(r"^/@([^/]+)", path)
        if m:
            handle = m.group(1)
            return handle, f"https://www.youtube.com/@{handle}/shorts"
        if not path.endswith("/shorts") and not path.endswith("/videos"):
            url = url.rstrip("/") + "/shorts"
        handle = path.strip("/").split("/")[0].lstrip("@") or "youtube"
        return handle, url

    if norm == "tiktok":
        if raw.startswith("@") or "/" not in raw:
            handle = raw.lstrip("@").strip()
            return handle, f"https://www.tiktok.com/@{handle}"
        url = raw if re.match(r"https?://", raw, re.I) else f"https://{raw}"
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        m = re.match(r"^/@([^/]+)", path)
        handle = m.group(1) if m else (path.strip("/").split("/")[0].lstrip("@") or "tiktok")
        return handle, f"https://www.tiktok.com/@{handle}"

    raise SocialError(f"Unsupported platform: {platform}")


def _ytdlp_json(url: str, *, playlist_end: int = 25, flat: bool = True) -> dict[str, Any]:
    from ..ingest import ytdlp

    bin_path = ytdlp.ensure_ytdlp(lambda *_: None)
    args = [
        "-J",
        "--no-warnings",
        "--playlist-end",
        str(playlist_end),
    ]
    if flat:
        args.append("--flat-playlist")
    args.extend(ytdlp._proxy_args())
    args.extend(ytdlp._js_runtime_args())
    cookies = ytdlp._cookie_file()
    if cookies and cookies.exists():
        args.extend(["--cookies", str(cookies)])
    args.append(url)
    out = ytdlp._run(bin_path, args)
    return json.loads(out)


def connect(platform: str, channel_input: str) -> dict:
    """Validate and save a YouTube or TikTok channel/profile connection."""
    norm = platform.lower()
    handle, fetch_url = _normalize_target(norm, channel_input)
    try:
        data = _ytdlp_json(fetch_url, playlist_end=15, flat=True)
    except Exception as exc:
        if norm == "youtube" and fetch_url.endswith("/shorts"):
            fallback_url = fetch_url[:-7] + "/videos"
            try:
                data = _ytdlp_json(fallback_url, playlist_end=15, flat=True)
                fetch_url = fallback_url
            except Exception:
                data = {}
        else:
            data = {}

    username = (
        data.get("uploader_id")
        or data.get("channel")
        or data.get("uploader")
        or data.get("title")
        or handle
    )
    if isinstance(username, str):
        username = username.lstrip("@").strip() or handle

    conn = {
        "platform": norm,
        "username": username,
        "channel_url": fetch_url,
        "connected_at": time.time(),
    }
    save_connection(norm, conn)
    return conn


def _parse_entry_timestamp(entry: dict[str, Any]) -> float | None:
    ts = entry.get("timestamp") or entry.get("release_timestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return float(ts)
    upload_date = entry.get("upload_date")
    if isinstance(upload_date, str) and re.fullmatch(r"\d{8}", upload_date):
        try:
            return datetime.strptime(upload_date, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            pass
    return None


def _cache_thumb(platform: str, media_id: str, thumb_url: str | None) -> str | None:
    if not thumb_url:
        return None
    d = config.home_dir() / "ig_thumbs"
    d.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", media_id)
    dest = d / f"{platform}_{safe_id}.jpg"
    if dest.exists():
        return str(dest)
    try:
        res = httpx.get(thumb_url, timeout=HTTP_TIMEOUT, follow_redirects=True)
        if res.status_code == 200 and res.content:
            dest.write_bytes(res.content)
            return str(dest)
    except httpx.HTTPError:
        pass
    return None


def _pick_thumb_url(entry: dict[str, Any]) -> str | None:
    if isinstance(entry.get("thumbnail"), str) and entry["thumbnail"]:
        return entry["thumbnail"]
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for t in reversed(thumbs):
            if isinstance(t, dict) and isinstance(t.get("url"), str):
                return t["url"]
    return None


def sync(platform: str) -> dict:
    """Sync recent YouTube Shorts or TikTok videos, store snapshots, and run fit."""
    norm = platform.lower()
    connection = load_connection(norm)
    if connection is None:
        return {"ok": False, "error": "not_connected"}

    fetch_url = connection.get("channel_url") or ""
    if not fetch_url:
        return {"ok": False, "error": "missing_channel_url"}

    summary: dict[str, Any] = {
        "ok": True,
        "platform": norm,
        "username": connection.get("username"),
        "new_media": 0,
        "thumbs_cached": 0,
        "snapshots_pulled": 0,
        "tombstoned": 0,
        "errors": [],
    }

    try:
        raw = _ytdlp_json(fetch_url, playlist_end=25, flat=True)
    except Exception as err:
        return {"ok": False, "error": str(err)}

    entries = [e for e in (raw.get("entries") or []) if isinstance(e, dict)]
    known = calibration.known_media_ids(norm)
    now = time.time()

    for entry in entries:
        raw_id = str(entry.get("id") or "").strip()
        if not raw_id:
            continue
        media_id = f"{norm}:{raw_id}"
        permalink = (
            entry.get("webpage_url")
            or entry.get("url")
            or (
                f"https://www.youtube.com/shorts/{raw_id}"
                if norm == "youtube"
                else f"https://www.tiktok.com/@{connection.get('username', 'user')}/video/{raw_id}"
            )
        )
        caption = entry.get("title") or entry.get("description") or ""
        duration = float(entry["duration"]) if isinstance(entry.get("duration"), (int, float)) else None
        posted_at = _parse_entry_timestamp(entry) or now
        thumb_url = _pick_thumb_url(entry)
        thumb_path = _cache_thumb(norm, raw_id, thumb_url)
        if thumb_path and media_id not in known:
            summary["thumbs_cached"] += 1

        media_payload = {
            "id": media_id,
            "caption": caption,
            "permalink": permalink,
            "media_type": "VIDEO",
            "timestamp": posted_at,
            "media_url": permalink,
        }
        calibration.upsert_media(media_payload, thumb_path, duration, platform=norm)
        if media_id not in known:
            summary["new_media"] += 1

        views = entry.get("view_count")
        likes = entry.get("like_count")
        comments = entry.get("comment_count")
        shares = entry.get("repost_count") or entry.get("share_count")
        if views is not None or likes is not None:
            metrics: dict[str, Any] = {}
            if isinstance(views, (int, float)):
                metrics["views"] = int(views)
            if isinstance(likes, (int, float)):
                metrics["likes"] = int(likes)
            if isinstance(comments, (int, float)):
                metrics["comments"] = int(comments)
            if isinstance(shares, (int, float)):
                metrics["shares"] = int(shares)

            age_h = (now - posted_at) / 3600.0 if posted_at else None
            ages = [s["age_hours"] for s in calibration.snapshots_for(media_id)]
            if calibration.insights_due(age_h, ages) or not ages:
                calibration.store_metrics(media_id, metrics)
                summary["snapshots_pulled"] += 1

    try:
        summary["fit"] = calibration.fit_constants()
    except Exception as err:
        summary["fit"] = {"applied": False, "reason": f"fit error: {err}"}

    with calibration._connect() as conn:
        calibration._meta_set(conn, f"last_synced_at_{norm}", str(now))
        calibration._meta_set(conn, f"last_sync_summary_{norm}", json.dumps(summary))

    return summary
