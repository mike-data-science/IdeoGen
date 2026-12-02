"""Library-only source intake. Records are independent of jobs and Dataset Factory."""

from __future__ import annotations

from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from .identity import normalize_url, platform_identity

VERSION = "video_intelligence_source_v1"
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def validate_source_url(value: str) -> tuple[str, str, str | None]:
    normalized = normalize_url(value)
    if not normalized:
        raise ValueError("Enter an http or https video URL.")
    host = (urlparse(normalized).hostname or "").lower()
    platform, media_id = platform_identity(normalized)
    if platform == "youtube" and media_id:
        return normalized, platform, media_id
    if platform == "tiktok" and (media_id or host in {"vm.tiktok.com", "vt.tiktok.com"}):
        return normalized, platform, media_id
    if platform == "instagram" and media_id:
        return normalized, platform, media_id
    raise ValueError("Use a YouTube video, TikTok video, or Instagram post/reel URL.")


def web_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = normalize_url(value)
    return normalized if normalized and urlparse(normalized).scheme == "https" else None


def matching_source(items: list, *, url: str | None = None, platform: str | None = None,
                    media_id: str | None = None, media_sha256: str | None = None) -> dict:
    matches = [item for item in items if
               (media_sha256 and item.media_sha256 == media_sha256) or
               (url and item.normalized_url == url) or
               (platform and media_id and item.platform == platform and item.platform_media_id == media_id)]
    if not matches:
        return {"state": "none", "identity_id": None, "title": None}
    matches.sort(key=lambda item: (not bool(media_sha256 and item.media_sha256 == media_sha256),
                                   not bool(item.library_source_ids), item.identity_id))
    item = matches[0]
    needs_media = bool(item.library_source_ids and item.metadata_only)
    already = bool((media_sha256 and item.media_sha256 == media_sha256) or
                   (item.library_source_ids and not needs_media) or item.identity_state == "verified")
    return {"state": "needs_media" if needs_media else "already" if already else "possible", "identity_id": item.identity_id,
            "title": item.source_title}


def source_id(key: str) -> str:
    return "library_source_" + hashlib.sha256(key.encode()).hexdigest()[:20]


def latest_sources(path: Path, *, include_removed: bool = False) -> list[dict]:
    rows: dict[str, dict] = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.strip():
                record = json.loads(line)
                rows[record["source_id"]] = record
    return [row for row in rows.values() if include_removed or not row.get("removed_at")]


def append_source(path: Path, row: dict, *, upgrade_media: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as stream:
        acquire_file_lock(stream)
        stream.seek(0)
        previous = next((record for record in reversed([json.loads(line) for line in stream if line.strip()])
                         if record.get("source_id") == row["source_id"]), None)
        repair_missing = (previous and previous.get("media_sha256") == row.get("media_sha256") and
                          not Path(previous.get("local_media_ref") or "").is_file())
        if previous and not previous.get("removed_at") and not (upgrade_media and row.get("media_sha256") and
                             (not previous.get("media_sha256") or repair_missing)):
            raise FileExistsError("This source is already in Library.")
        stream.seek(0, os.SEEK_END)
        stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        stream.flush(); os.fsync(stream.fileno())


def url_record(preview: dict) -> dict:
    return {"schema_version": VERSION, "source_id": source_id(preview["normalized_url"]),
            "source_url": preview["normalized_url"], "platform": preview["platform"],
            "platform_media_id": preview["platform_media_id"], "title": preview.get("title"),
            "creator": preview.get("creator"), "thumbnail_url": preview.get("thumbnail_url"),
            "duration_s": preview.get("duration_s"), "media_sha256": None, "local_media_ref": None,
            "metadata_status": preview["metadata_status"],
            "created_at": datetime.now(timezone.utc).isoformat()}


def upload_record(*, digest: str, media_path: Path, duration_s: float, title: str,
                  creator: str | None = None) -> dict:
    return {"schema_version": VERSION, "source_id": source_id(digest),
            "source_url": None, "platform": None, "platform_media_id": None,
            "title": title.strip()[:240] or "Uploaded video", "creator": creator.strip()[:160] if creator else None,
            "thumbnail_url": None, "duration_s": duration_s, "media_sha256": digest,
            "local_media_ref": str(media_path), "metadata_status": "local_upload",
            "created_at": datetime.now(timezone.utc).isoformat()}
