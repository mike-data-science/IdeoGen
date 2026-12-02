"""URL acquisition adapter for the existing Dataset batch builder, not a second pipeline."""
from ideogen_pipeline.file_locks import acquire_file_lock
import json
import logging
from pathlib import Path
from uuid import uuid4

from . import batches
from .contracts import ORIGINS
from .registry import sha256_file
from ..video_intelligence.intake import validate_source_url

logger = logging.getLogger(__name__)


def reference_key(url):
    normalized, platform, media_id = validate_source_url(url)
    return (platform, media_id or normalized)


def existing_reference(reg, source_id, url=None, digest=None):
    rows = reg.read("shorts")
    drafts = [s | {"source_id": b["source_id"]} for b in batches.list_batches(reg) for s in b["shorts"]]
    for row in rows + drafts:
        stored = row.get("short_url") or row.get("url")
        try:
            url_match = bool(url and stored and reference_key(url) == reference_key(stored))
        except ValueError:
            url_match = False
        if url_match or digest and digest == (row.get("media", {}).get("sha256") if isinstance(row.get("media"), dict) else row.get("media_sha256")):
            return {"status": "existing" if row["source_id"] == source_id else "possible_match", "short_id": row["short_id"]}
    return None


def prepare_intake(reg, item, entries, options):
    if not entries:
        raise ValueError("Add at least one reference URL or file.")
    if options.get("origin", "unknown") not in ORIGINS:
        raise ValueError("Choose a supported short origin.")
    media = next((Path(p) for p in item.local_media_refs if Path(p).is_file()), None)
    if media is None:
        raise ValueError("Download the source before adding reference shorts.")
    # Serialize registration/deduplication across batches and requests, not only within one browser.
    with (reg.root / "reference_intake.lock").open("a+") as lock:
        acquire_file_lock(lock)
        digest = sha256_file(media)
        source = next((s for s in reg.read("sources") if s["source_id"] in item.dataset_source_ids), None)
        if source and source["media"]["sha256"] != digest:
            raise ValueError("Source media differs from its recorded learning source.")
        exact = next((s for s in reg.read("sources") if s["media"]["sha256"] == digest), None)
        if exact and exact["source_id"] not in item.dataset_source_ids:
            raise ValueError("Use the verified existing learning source; ambiguous identity cannot inherit its records.")
        source = source or exact
        batch_id = "collection_" + uuid4().hex[:16]
        manifest = batches.create_batch(reg, batch_id=batch_id, source_id=source["source_id"] if source else "source_" + digest[:20],
                                        source_media=media, source_url=item.normalized_url, source_title=item.source_title)
        manifest["source_identity_id"] = item.identity_id
        manifest["intake_options"] = options
        batches._save(batches._path(reg, batch_id), manifest)
        # Attach cached source artifacts only when the job media is verified by the existing helper.
        source_job = options.get("source_job_dir")
        batches._source_record(reg, manifest, source_job_dir=source_job)
        results = {}
        for entry in entries:
            short_id = "short_" + uuid4().hex[:20]
            try:
                url = entry.get("url")
                normalized, platform, _ = validate_source_url(url) if url else (None, entry.get("platform"), None)
                prior = existing_reference(reg, manifest["source_id"], url=normalized,
                                           digest=sha256_file(entry["media"]) if entry.get("media") else None)
                if prior:
                    results[short_id] = {**prior, "title": entry.get("title") or url or "Uploaded short"}
                    continue
                row = batches.add_short(reg, batch_id=batch_id, short_id=short_id, media=entry.get("media"), url=normalized,
                                        origin=entry.get("origin") or options.get("origin", "unknown"), platform=platform,
                                        title=entry.get("title"), notes=entry.get("note"), origin_detail=entry.get("origin_detail"),
                                        creator={"name": entry.get("creator_name"), "followers": entry.get("followers")},
                                        **{key: entry.get(key) for key in ("views", "likes", "comments", "shares", "saves", "uploaded_at")})
                results[short_id] = {"short_id": short_id, "title": row.get("title") or normalized or "Uploaded short", "status": "queued"}
            except (ValueError, OSError) as error:
                results[short_id] = {"status": "failed", "title": entry.get("title") or entry.get("url") or "Uploaded short",
                                     "message": str(error)}
        status = {"schema_version": "dataset_batch_analysis_status_v1", "batch_id": batch_id,
                  "phase": "running", "stage": "queued", "shorts": results}
        batches._save(reg.root / "batches" / batch_id / "analysis_status_v1.json", status)
    return status


def intake_status(reg, batch_id):
    batches.load_batch(reg, batch_id)
    path = reg.root / "batches" / batch_id / "analysis_status_v1.json"
    status = json.loads(path.read_text()) if path.is_file() else {"batch_id": batch_id, "phase": "not_started", "shorts": {}}
    if status["phase"] == "running":
        lock_path = path.with_suffix(".lock")
        if not lock_path.is_file():
            status = {**status, "phase": "interrupted", "stage": "interrupted"}
        else:
            with lock_path.open("r") as lock:
                try:
                    acquire_file_lock(lock, blocking=False)
                except BlockingIOError:
                    pass
                else:
                    status = {**status, "phase": "interrupted", "stage": "interrupted"}
    return status


def run_intake(reg, batch_id, lock):
    from ..ingest import ytdlp
    status_path = reg.root / "batches" / batch_id / "analysis_status_v1.json"
    status = {"batch_id": batch_id, "phase": "failed", "stage": "unknown", "shorts": {}}
    def update(short_id, **change):
        status["shorts"].setdefault(short_id, {}).update(change)
        status["stage"] = change.get("stage", status["stage"])
        batches._save(status_path, status)
    try:
        status = json.loads(status_path.read_text())
        manifest = batches.load_batch(reg, batch_id)
        for entry in manifest["shorts"]:
            sid = entry["short_id"]
            if entry.get("media"):
                continue
            try:
                update(sid, status="downloading", stage="downloading")
                folder = reg.root / "batches" / batch_id / "downloads" / sid
                folder.mkdir(parents=True, exist_ok=True)
                path = folder / "media.mkv"
                normalized, _, _ = validate_source_url(entry["url"])
                ytdlp.download(normalized, path, lambda *_: None, allow_cookies=False)
                digest = sha256_file(path)
                # Exclude this pending draft from the exact-media check.
                prior = next((r for r in reg.read("shorts") if r["media"]["sha256"] == digest), None)
                if prior:
                    update(sid, status="existing" if prior["source_id"] == manifest["source_id"] else "possible_match", short_id=prior["short_id"])
                    continue
                entry["media"] = str(path)
                entry["media_sha256"] = digest
                for info in folder.glob("*.info.json"):
                    try:
                        metadata = json.loads(info.read_text())
                    except (ValueError, OSError):
                        logger.warning("Reference metadata unavailable for %s", sid)
                        continue
                    entry["title"] = entry.get("title") or metadata.get("title")
                    for key in ("views", "likes", "comments"):
                        value = metadata.get({"views": "view_count", "likes": "like_count", "comments": "comment_count"}[key])
                        if entry["performance"].get(key) is None and isinstance(value, int) and value >= 0:
                            entry["performance"][key] = value
                batches._save(batches._path(reg, batch_id), manifest)
                update(sid, status="queued", stage="aligning", title=entry.get("title") or entry["url"])
            except (ytdlp.YtDlpError, OSError, ValueError) as error:
                logger.exception("Reference acquisition failed for %s", sid)
                update(sid, status="failed", stage="failed", message="Authentication required or media unavailable." if
                       ytdlp.is_auth_error(str(error)) else "Download failed. Retry this reference.")
        def progress(event):
            sid = event.get("short_id")
            if not sid or status["shorts"].get(sid, {}).get("status") in {"failed", "existing", "possible_match"}:
                return
            state = {"complete": "ready", "partial": "partial", "failed": "failed"}.get(event["status"], "aligning")
            update(sid, status=state, stage=event["stage"], message="Evidence build failed; downloaded media is preserved." if state == "failed" else None)
        options = manifest.get("intake_options") or {}
        batches.build_batch(reg, batch_id, source_job_dir=options.get("source_job_dir"), generate_asr=options.get("generate_asr", False),
                            local_visual=options.get("local_visual", False), progress=progress)
        status["phase"] = "finished" if all(r["status"] in {"ready", "existing"} for r in status["shorts"].values()) else "partial"
    except Exception:
        logger.exception("Reference intake stopped for %s", batch_id)
        status.update(phase="failed", message="Reference processing stopped. Successful records are preserved; resume to retry.")
    finally:
        try:
            batches._save(status_path, status)
        finally:
            lock.close()
