"""Video Intelligence Library projection and opt-in source intake routes."""

from __future__ import annotations

import json
import os
from pathlib import Path
import hashlib
from ideogen_pipeline.file_locks import acquire_file_lock
from datetime import datetime, timezone
import logging
import math
import sqlite3
import tempfile
import threading
from typing import Literal
from uuid import uuid4
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from ideogen_pipeline import config
from ideogen_pipeline.video_intelligence.library import build_library, filter_library
from ideogen_pipeline.video_intelligence.identity_index import overlay_analysis_jobs, overlay_intake, overlay_catalog_links
from ideogen_pipeline.video_intelligence.intake import (
    VIDEO_SUFFIXES, append_source, latest_sources, matching_source, upload_record, url_record,
    validate_source_url, web_url,
)

# Match server.py's package and backend-directory launch modes.
if __package__:
    from .analyzer_views import _read_envelope as _read_cached_envelope
else:
    from analyzer_views import _read_envelope as _read_cached_envelope


def _read_envelope(job_dir: Path, name: str):
    result = _read_cached_envelope(job_dir, name)
    if result[0] is None and (job_dir / f"{name}.json").exists():
        raise HTTPException(503, "Cached evidence could not be read")
    return result


router = APIRouter(prefix="/api/video-intelligence", tags=["video-intelligence"])
DEFAULT_INDEX = Path(__file__).resolve().parent.parent / "data/video_intelligence/source_identity_index_v1.json"
DEFAULT_REGISTRY = Path(__file__).resolve().parent.parent / "data/dataset_registry/ideogen_dataset"
DEFAULT_INTAKE = Path(__file__).resolve().parent.parent / "data/video_intelligence/library_sources_v1.jsonl"
_intakes: dict[str, dict] = {}
_intake_lock = threading.Lock()
_analysis_lock = threading.RLock()
_analysis_active: dict[str, dict] = {}
logger = logging.getLogger(__name__)


def _paths() -> tuple[Path, Path, Path]:
    return (Path(os.environ.get("IDEOGEN_SOURCE_IDENTITY_INDEX", str(DEFAULT_INDEX))),
            Path(os.environ.get("IDEOGEN_DATASET_REGISTRY", str(DEFAULT_REGISTRY))),
            Path(os.environ.get("IDEOGEN_VIDEO_INTELLIGENCE_INTAKE", str(DEFAULT_INTAKE))))


def _project_index() -> dict:
    index_path, registry_root, intake_path = _paths()
    if not index_path.is_file():
        raise HTTPException(503, "Source identity index is unavailable; build it before using Library")
    # shortcut: scan the small intake file on each read; index it when collection growth makes reads slow.
    records = latest_sources(intake_path, include_removed=True)
    removed = {f"library_source:{row['source_id']}" for row in records if row.get("removed_at")}
    index = json.loads(index_path.read_text())
    if removed:
        # Tombstones apply only to Library-owned identities, never probable counterparts.
        index["source_identities"] = [row for row in index["source_identities"] if not (
            (refs := set(row.get("provenance", {}).get("linked_record_refs") or [])) and refs <= removed)]
        index["match_links"] = [pair for pair in index.get("match_links", [])
                                if pair["left"] not in removed and pair["right"] not in removed]
        index["counts"]["identities"] = len(index["source_identities"])
    active_records = [row for row in records if not row.get("removed_at")]
    index = overlay_catalog_links(overlay_intake(index, active_records), active_records)
    db = config.db_path()
    links = []
    if db.is_file():
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
            try:
                jobs = conn.execute("SELECT id, source_provenance_json FROM jobs WHERE job_mode='research' "
                                    "AND source_provenance_json IS NOT NULL").fetchall()
            except sqlite3.OperationalError:
                jobs = []
        for job_id, raw in jobs:
            try:
                provenance = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if provenance.get("video_intelligence_profile") == "video_intelligence_analysis_v1" and isinstance(provenance.get("source_ref"), str):
                links.append((job_id, provenance["source_ref"]))
    from ideogen_pipeline.video_intelligence.identity_index import overlay_dataset_sources
    return overlay_analysis_jobs(overlay_dataset_sources(index, registry_root), links)


def library_items():
    index = _project_index()
    _, registry_root, intake_path = _paths()
    items = build_library(index=index, registry_root=registry_root,
                         jobs_db=config.db_path(), jobs_root=config.jobs_dir(), intake_path=intake_path,
                         visibility_path=intake_path.parent / "library_visibility_v1.jsonl")
    for item in items:
        status = _source_status(item.identity_id, item.local_available)
        item.source_analysis_status = status
        item.analysis_status = status["status"]
        item.latest_analysis_run = status["latest_run"]
        for name, field in (("transcript", "transcript_available"), ("story", "story_available"),
                            ("visual", "visual_evidence_available"), ("audio", "audio_evidence_available")):
            setattr(item, field, status["evidence_availability"][name] == "available")
    return items


def _review_items(items=None):
    from ideogen_pipeline.video_intelligence.identity import SourceIdentity
    from ideogen_pipeline.video_intelligence.review import project_reviews

    try:
        index = _project_index()
        return project_reviews(_paths()[1], items if items is not None else library_items(),
                               [SourceIdentity.from_dict(row) for row in index["source_identities"]])
    except (OSError, ValueError, KeyError, TypeError):
        logger.exception("Review projection could not read cached records")
        raise HTTPException(503, "Review records could not be read; please retry")


@router.get("/review")
def review_queue(status: Literal["attention", "all", "unreviewed", "needs_fix", "approved", "rejected"] = "attention",
                 source_identity: str | None = None, origin: str | None = None, short_type: str | None = None,
                 alignment: str | None = None, evidence: Literal["available", "unknown"] | None = None,
                 visibility: Literal["active", "all"] = "active"):
    """Registered shorts and append-order judgments; no record or artifact writes."""
    from ideogen_pipeline.video_intelligence.review import filter_reviews

    items = _review_items()
    visible = filter_reviews(items, status=status, source_identity=source_identity, origin=origin,
                             short_type=short_type, alignment=alignment, evidence=evidence, visibility=visibility)
    scoped = filter_reviews(items, status="all", visibility=visibility)
    return {"schema_version": "review_queue_v1", "items": [row.to_dict() for row in visible],
            "count": len(visible), "total": len(scoped),
            "status_counts": {value: sum(row.current_status == value for row in scoped)
                              for value in ("unreviewed", "needs_fix", "approved", "rejected")}}


@router.get("/review/{short_id}")
def review_item(short_id: str):
    from ideogen_pipeline.dataset_factory.contracts import HUMAN_STATUSES, REASON_TAGS, REVIEW_ISSUES

    item = next((row for row in _review_items() if row.short_id == short_id), None)
    if not item:
        raise HTTPException(404, "Registered review short was not found")
    return {**item.to_dict(), "review_options": {"verdicts": sorted(HUMAN_STATUSES),
            "reason_tags": sorted(REASON_TAGS), "issues": sorted(REVIEW_ISSUES)}}


def _creator_projection(creator_id: int | None = None):
    from ideogen_pipeline.video_intelligence.creators import project_creators
    try:
        return project_creators(config.db_path(), library_items(), creator_id)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        logger.exception("Creator catalog projection could not read stored records")
        raise HTTPException(503, "Stored creator catalog could not be read; please retry")


@router.get("/creators")
def creator_catalog_list():
    creators = _creator_projection()
    return {"schema_version": "creator_catalog_projection_v1", "creators": [
        {**{key: value for key, value in row.items() if key != "videos"},
         "search_titles": [video["title"] for video in row["videos"] if video["title"]]} for row in creators]}


@router.get("/creators/{creator_id}")
def creator_catalog_detail(creator_id: int):
    creators = _creator_projection(creator_id)
    if not creators:
        raise HTTPException(404, "Stored creator was not found")
    return creators[0]


class CreatorLookupInput(BaseModel):
    source: str


class CatalogSelectionInput(BaseModel):
    video_ids: list[int]


@router.post("/creators/lookup")
def creator_lookup(body: CreatorLookupInput):
    from ideogen_pipeline.video_intelligence.discovery import lookup_creator
    try:
        return lookup_creator(config.db_path(), body.source)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@router.post("/creators")
def creator_add(body: CreatorLookupInput):
    from ideogen_pipeline import creator_sources
    found = creator_lookup(body)
    if found['state'] == 'existing':
        return {"state": "existing", "creator_id": found['creator']['id']}
    try:
        result = creator_sources.refresh_creator(found['normalized_source'])
        return {"state": "updated", "creator_id": result['id'], "video_count": len(result['videos'])}
    except creator_sources.CreatorSourceError:
        logger.exception("Explicit creator catalog fetch failed")
        raise HTTPException(400, "Catalog fetch failed. Check that the public YouTube channel is available.")


@router.post("/creators/{creator_id}/refresh")
def creator_refresh(creator_id: int):
    from ideogen_pipeline import creator_sources
    stored = creator_sources.read_catalog(config.db_path(), creator_id)
    if not stored:
        raise HTTPException(404, "Stored creator was not found")
    if stored[0]['platform'] != 'youtube':
        raise HTTPException(400, "Catalog refresh currently supports YouTube only")
    try:
        result = creator_sources.refresh_creator(stored[0]['canonical_channel_url'])
        return {"state": "updated", "creator_id": result['id'], "video_count": len(result['videos'])}
    except creator_sources.CreatorSourceError:
        logger.exception("Explicit catalog refresh failed")
        raise HTTPException(400, "Catalog refresh failed. Existing catalog data remains available.")


@router.post("/creators/{creator_id}/library")
def creator_add_to_library(creator_id: int, body: CatalogSelectionInput):
    from ideogen_pipeline.video_intelligence.discovery import add_catalog_sources
    if not body.video_ids:
        raise HTTPException(400, "Select at least one catalog video")
    # Serialize local intake decisions, without scheduling download/research work.
    with _intake_lock:
        creator = creator_catalog_detail(creator_id)
        results = add_catalog_sources(creator, body.video_ids, library_items(), _paths()[2])
        projected = library_items()
        for result in results:
            if result.get('library_source_id'):
                owner = next((item for item in projected if result['library_source_id'] in item.library_source_ids), None)
                result['identity_id'] = owner.identity_id if owner else None
    for result in results:
        item = next((item for item in projected if item.identity_id == result.get('identity_id')), None)
        result.update(media_state='available' if item and item.local_available else 'metadata_only' if item else 'unknown',
                      analysis_state=item.analysis_status if item else 'unknown',
                      source_route=f"#video-intelligence/source/{item.identity_id}" if item else None)
    return {"results": results}


class SourceUrlInput(BaseModel):
    url: str
    allow_probable: bool = False


def _preview(url: str) -> dict:
    try:
        normalized, platform, media_id = validate_source_url(url)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    result = {"normalized_url": normalized, "platform": platform, "platform_media_id": media_id,
              "title": None, "creator": None, "duration_s": None, "thumbnail_url": None,
              "metadata_status": "unavailable"}
    items = library_items()
    duplicate = matching_source(items, url=normalized, platform=platform, media_id=media_id)
    if duplicate["state"] in {"already", "needs_media"}:
        item = next(item for item in items if item.identity_id == duplicate["identity_id"])
        result.update(title=item.source_title, creator=item.creator, duration_s=item.duration_s,
                      thumbnail_url=item.thumbnail_url, metadata_status="available", duplicate=duplicate)
        return result
    try:
        from ideogen_pipeline.ingest import ytdlp
        metadata = ytdlp.fetch_meta(normalized, lambda *_: None, allow_cookies=False)
        result.update(title=metadata.title[:240],
                      creator=str(metadata.raw.get("uploader") or metadata.raw.get("channel") or "")[:160] or None,
                      duration_s=metadata.duration_sec,
                      thumbnail_url=web_url(metadata.raw.get("thumbnail")), metadata_status="available")
        if not media_id and metadata.id != "video":
            result["platform_media_id"] = metadata.id
    except Exception:
        # A valid source URL can still be collected when public metadata is unavailable.
        pass
    result["duplicate"] = matching_source(items, url=normalized, platform=platform,
                                            media_id=result["platform_media_id"])
    return result


@router.post("/sources/preview")
def preview_source(body: SourceUrlInput) -> dict:
    return _preview(body.url)


def _set_intake(intake_id: str, **changes) -> None:
    with _intake_lock:
        _intakes[intake_id].update(changes)


def _acquire_source(intake_id: str, preview: dict) -> None:
    from ideogen_pipeline.ingest import ytdlp
    from ideogen_pipeline.ingest.normalize import FfmpegError, probe

    media_root = config.home_dir() / "video_intelligence" / "library_media"
    try:
        media_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".url-intake-", dir=media_root) as directory:
            media_path = Path(directory) / "media.mkv"

            def progress(fraction: float, message: str) -> None:
                _set_intake(intake_id, status="downloading", progress=max(0, min(95, round(fraction * 100))))

            ytdlp.download(preview["normalized_url"], media_path, progress, allow_cookies=False)
            if not media_path.is_file():
                raise ytdlp.YtDlpError("No media file was produced")
            _set_intake(intake_id, status="probing", progress=96)
            try:
                info = probe(media_path)
            except FfmpegError as error:
                raise ValueError("Media unavailable: downloaded video could not be read.") from error
            if info.duration_sec <= 0 or info.width <= 0 or info.height <= 0:
                raise ValueError("Media unavailable: downloaded video has no usable video stream.")
            digest = hashlib.sha256()
            with media_path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                    digest.update(chunk)
            media_hash = digest.hexdigest()
            current_items = library_items()
            existing = matching_source(current_items, media_sha256=media_hash)
            existing_item = next((item for item in current_items if item.identity_id == existing["identity_id"]), None)
            if not preview.get("source_identity_id") and existing["state"] == "already" and existing_item and existing_item.local_available:
                _set_intake(intake_id, status="saved", progress=100, identity_id=existing["identity_id"])
                return
            target = _library_item(preview["source_identity_id"]) if preview.get("source_identity_id") else None
            if target:
                from ideogen_pipeline.video_intelligence.identity import SourceEvidence, compare_sources
                recorded = SourceEvidence('library_source', target.identity_id, media_sha256=target.media_sha256,
                    original_url=target.normalized_url, platform=target.platform,
                    platform_media_id=target.platform_media_id, duration_s=target.duration_s)
                acquired = SourceEvidence('library_source', preview['library_source_id'], media_sha256=media_hash,
                    original_url=preview['normalized_url'], platform=preview['platform'],
                    platform_media_id=preview['platform_media_id'], duration_s=info.duration_sec)
                if compare_sources(acquired, recorded).status == 'conflict':
                    raise ValueError("Source identity conflict: acquired media disagrees with recorded hash or duration.")
            final = next((Path(ref) for ref in existing_item.local_media_refs if Path(ref).is_file()), media_root / f"{media_hash}.mkv") if existing_item and existing_item.local_available else media_root / f"{media_hash}.mkv"
            if not final.is_file():
                media_path.replace(final)
            metadata = {}
            for path in Path(directory).glob("*.info.json"):
                try:
                    metadata = json.loads(path.read_text())
                except (OSError, json.JSONDecodeError):
                    logger.warning("Downloaded media metadata sidecar is unreadable: %s", path)
                break
            row = url_record(preview)
            row.update(media_sha256=media_hash, local_media_ref=str(final), duration_s=info.duration_sec,
                       title=preview.get("title") or str(metadata.get("title") or "")[:240] or None,
                       creator=preview.get("creator") or str(metadata.get("uploader") or metadata.get("channel") or "")[:160] or None,
                       thumbnail_url=preview.get("thumbnail_url") or web_url(metadata.get("thumbnail")),
                       metadata_status="downloaded",
                       acquisition={"method": "yt-dlp", "probe": info.to_json(), "cookies_used": False})
            _, _, intake_path = _paths()
            previous = next((entry for entry in latest_sources(intake_path) if entry['source_id'] == preview.get('library_source_id', row['source_id'])), {})
            row = {**previous, **row, 'provenance': {**previous.get('provenance', {}), **preview.get('provenance', {})}}
            if target:
                row.update(source_id=preview['library_source_id'], source_identity_id=target.identity_id)
                row['created_at'] = previous.get('created_at', row['created_at'])
            append_source(intake_path, row, upgrade_media=True)
            item = next(item for item in library_items() if row["source_id"] in item.library_source_ids)
            _set_intake(intake_id, status="saved", progress=100, identity_id=item.identity_id)
    except ytdlp.YtDlpError as error:
        logger.warning("Video Intelligence acquisition failed: %s", error)
        kind = "authentication_required" if ytdlp.is_auth_error(str(error)) else (
            "media_unavailable" if any(word in str(error).lower() for word in ('private video', 'video unavailable', 'removed', 'not available')) else "download_failed")
        _set_intake(intake_id, status="failed", error=kind,
                    message="Authentication required for this source." if kind == "authentication_required" else "This media is unavailable or private." if kind == "media_unavailable" else "Download failed. Check that this public video is available.")
    except (ValueError, FileExistsError, OSError, StopIteration) as error:
        logger.exception("Video Intelligence acquisition could not be saved")
        _set_intake(intake_id, status="failed", error="media_unavailable" if isinstance(error, ValueError) else "save_failed",
                    message=str(error) if isinstance(error, ValueError) else "The source could not be saved. Please retry.")
    except Exception:
        logger.exception("Unexpected Video Intelligence acquisition failure")
        _set_intake(intake_id, status="failed", error="download_failed",
                    message="Download failed. Please retry this public video.")


@router.post("/sources", status_code=202)
def add_source(body: SourceUrlInput, background_tasks: BackgroundTasks) -> dict:
    preview = _preview(body.url)
    duplicate = preview["duplicate"]
    if duplicate["state"] == "already":
        return {"status": "already", "identity_id": duplicate["identity_id"]}
    if duplicate["state"] == "possible" and not body.allow_probable:
        raise HTTPException(409, "Possible existing source. Review it or choose Add separately.")
    with _intake_lock:
        if len(_intakes) > 200:
            for key in [key for key, value in _intakes.items() if value["status"] in {"saved", "failed"}][:100]:
                del _intakes[key]
        active = next((key for key, value in _intakes.items() if value.get("url") == preview["normalized_url"]
                       and value["status"] in {"downloading", "probing"}), None)
        if active:
            return {"status": "downloading", "intake_id": active}
        intake_id = uuid4().hex
        _intakes[intake_id] = {"status": "downloading", "progress": 0, "identity_id": None,
                               "error": None, "message": None, "url": preview["normalized_url"],
                               "metadata_status": preview["metadata_status"]}
    background_tasks.add_task(_acquire_source, intake_id, preview)
    return {"status": "downloading", "intake_id": intake_id}


@router.get("/sources/intakes/{intake_id}")
def get_source_intake(intake_id: str) -> dict:
    with _intake_lock:
        status = _intakes.get(intake_id)
        if status is None:
            raise HTTPException(404, "Source intake is unavailable. Check Library before retrying.")
        return {key: value for key, value in status.items() if key != "url"}


def _library_item(identity_id: str):
    item = next((item for item in library_items() if item.identity_id == identity_id), None)
    if item is None:
        raise HTTPException(404, "Library source not found")
    return item


@router.post("/library/{identity_id}/acquire", status_code=202)
def acquire_library_source(identity_id: str, background_tasks: BackgroundTasks) -> dict:
    item = _library_item(identity_id)
    if item.local_available:
        return {"status": "already", "identity_id": identity_id}
    if item.identity_state == "conflict":
        raise HTTPException(409, "Conflicting source evidence must be resolved before acquisition.")
    try:
        url, platform, media_id = validate_source_url(item.normalized_url or '')
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    from ideogen_pipeline.video_intelligence.intake import source_id
    _, _, intake_path = _paths()
    records = [row for row in latest_sources(intake_path) if row['source_id'] in item.library_source_ids]
    previous = records[0] if records else {}
    preview = {'normalized_url': url, 'platform': platform, 'platform_media_id': media_id,
               'title': item.source_title, 'creator': item.creator, 'thumbnail_url': item.thumbnail_url,
               'duration_s': item.duration_s, 'metadata_status': 'catalog', 'source_identity_id': identity_id,
               'library_source_id': previous.get('source_id') or source_id('source_identity:' + identity_id),
               'provenance': {**previous.get('provenance', {}), 'source_identity_id': identity_id,
                              'creator_catalog_ids': item.creator_catalog_ids}}
    with _intake_lock:
        active = next((key for key, value in _intakes.items() if value.get('source_identity_id') == identity_id
                       and value['status'] in {'downloading', 'probing'}), None)
        if active:
            return {'status': 'downloading', 'intake_id': active}
        intake_id = uuid4().hex
        _intakes[intake_id] = {'status': 'downloading', 'progress': 0, 'identity_id': identity_id,
            'source_identity_id': identity_id, 'url': url, 'metadata_status': 'catalog', 'error': None, 'message': None}
    background_tasks.add_task(_acquire_source, intake_id, preview)
    return {'status': 'downloading', 'intake_id': intake_id, 'identity_id': identity_id}


def _removal_plan(identity_id: str) -> dict:
    item = _library_item(identity_id)
    _, _, intake_path = _paths()
    records = {row["source_id"]: row for row in latest_sources(intake_path)}
    owned_records = [records[source_id] for source_id in item.library_source_ids if source_id in records]
    media = []
    media_refs = set(item.local_media_refs) | {row["local_media_ref"] for row in owned_records if row.get("local_media_ref")}
    for ref in sorted(media_refs):
        path = Path(ref)
        try:
            size = path.stat().st_size if path.is_file() else None
        except OSError:
            size = None
        media.append({"path": ref, "size_bytes": size})
    relationships = [
        {"kind": kind, "label": label, "count": count}
        for kind, label, count in (
            ("analysis_jobs", "analysis jobs", len(item.analyzer_job_ids)),
            ("dataset_sources", "Dataset source records", len(item.dataset_source_ids)),
            ("reference_shorts", "reference shorts", item.short_count),
            ("examples", "training examples", item.training_example_count),
            ("reviews", "reviews", item.review_count),
            ("preferences", "preferences", item.preference_count),
            ("performance", "performance records", item.performance_record_count),
            ("projects", "projects", len(item.project_ids)),
            ("timelines", "EditTimeline links", len(item.edit_timeline_refs)),
            ("source_jobs", "source job links", len(item.source_job_ids)),
            ("creator_catalog", "creator catalog references", len(item.creator_catalog_ids)),
            ("durable_artifacts", "durable artifact references", len(item.durable_artifact_refs)),
        ) if count
    ]
    classifications = []
    reasons = []
    if media or item.local_available or item.media_sha256 or any(row.get("media_sha256") for row in owned_records):
        classifications.append("HAS_LOCAL_MEDIA")
        reasons.append("Media or media identity is recorded. Media cleanup is not supported by this removal flow.")
    if item.analyzer_job_ids or item.latest_analysis_run or any((item.source_analysis_available, item.transcript_available,
                                                               item.story_available, item.visual_evidence_available, item.audio_evidence_available)):
        classifications.append("HAS_ANALYSIS")
        reasons.append("Analysis jobs or evidence exist and must be preserved.")
    if item.dataset_source_ids or any((item.short_count, item.training_example_count, item.review_count,
                                      item.preference_count, item.performance_record_count)):
        classifications.append("HAS_LEARNING_DATA")
        reasons.append("Learning records and reference shorts must be preserved.")
    if item.project_ids or item.edit_timeline_refs or item.source_job_ids or item.creator_catalog_ids or item.durable_artifact_refs:
        classifications.append("HAS_LINKED_WORK")
        reasons.append("Linked work, creator records, or artifact references must be preserved.")
    owned = bool(item.library_source_ids) and all(source_id in records for source_id in item.library_source_ids)
    refs = set(_evidence_identity(identity_id).provenance.get("linked_record_refs") or [])
    if not owned or refs != {f"library_source:{source_id}" for source_id in item.library_source_ids} or item.identity_state == "conflict":
        reasons.append("Source ownership or relationships cannot be safely resolved. Removal is blocked.")
    if item.visibility_state == "archived":
        reasons.append("Restore this source to the active Library before considering removal.")
    removable = not classifications and not reasons
    return {"schema_version": "source_removal_v1", "identity_id": identity_id,
            "classifications": classifications or (["SAFE_METADATA_ONLY"] if removable else ["UNRESOLVED_DEPENDENCIES"]),
            "removable": removable, "relationships": relationships, "local_media": media,
            "reasons": reasons, "library_source_ids": item.library_source_ids}


def _set_library_visibility(identity_id: str, state: str) -> dict:
    from ideogen_pipeline.video_intelligence.visibility import set_visibility

    with _analysis_lock:
        _library_item(identity_id)  # Archived sources remain resolvable by identity.
        _, _, intake_path = _paths()
        record = set_visibility(intake_path.parent / "library_visibility_v1.jsonl", identity_id, state)
    return {"schema_version": record.schema_version, "identity_id": identity_id, "visibility_state": record.state}


@router.post("/library/{identity_id}/archive")
def archive_library_source(identity_id: str) -> dict:
    return _set_library_visibility(identity_id, "archived")


@router.post("/library/{identity_id}/restore")
def restore_library_source(identity_id: str) -> dict:
    return _set_library_visibility(identity_id, "active")


@router.get("/library/{identity_id}/removal-check")
def source_removal_check(identity_id: str) -> dict:
    return _removal_plan(identity_id)


class SourceRemovalInput(BaseModel):
    confirmed: bool = False


@router.post("/library/{identity_id}/remove")
def remove_library_source(identity_id: str, body: SourceRemovalInput) -> dict:
    if not body.confirmed:
        raise HTTPException(400, "Confirm source removal first.")
    _, _, intake_path = _paths()
    # Serialize against intake writes and analysis creation; recheck dependencies at confirmation.
    with _analysis_lock:
        if not intake_path.is_file():
            raise HTTPException(409, "Only isolated Library metadata records can be removed.")
        with intake_path.open("a+", encoding="utf-8") as stream:
            acquire_file_lock(stream)
            plan = _removal_plan(identity_id)
            if not plan["removable"]:
                raise HTTPException(409, {"message": "This source is protected; dependent records will not be deleted.", **plan})
            with _intake_lock:
                rows = {row["source_id"]: row for row in latest_sources(intake_path)}
                urls = {rows[source_id].get("source_url") for source_id in plan["library_source_ids"]}
                if any(value.get("url") in urls and value["status"] in {"downloading", "probing"} for value in _intakes.values()):
                    raise HTTPException(409, "Source acquisition is in progress. Try again after it finishes.")
                stream.seek(0, os.SEEK_END)
                now = datetime.now(timezone.utc).isoformat()
                for source_id in plan["library_source_ids"]:
                    stream.write(json.dumps({**rows[source_id], "removed_at": now}, sort_keys=True) + "\n")
                stream.flush(); os.fsync(stream.fileno())
    return {"status": "removed", "identity_id": identity_id}


def _owned_analysis(job) -> bool:
    try:
        provenance = json.loads(job.source_provenance_json or "{}")
    except (TypeError, ValueError):
        return False
    return provenance.get("video_intelligence_profile") == "video_intelligence_analysis_v1"


def _analysis_response(job) -> dict:
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.video_intelligence import analysis

    if job is None:
        return {"status": "failed", "job_id": None, "current_stage": None, "progress": None,
                "error_summary": "No analysis job is linked to this source.", "evidence": None}
    stage_states = queue.stage_statuses(job.id)
    with _analysis_lock:
        active = _analysis_active.get(job.id)
    current = (active or {}).get("stage") or next(
        (name for name in analysis.STAGE_NAMES if stage_states.get(name) in {"running", "failed"}), None)
    if current is None and job.status != "done":
        current = next((name for name in analysis.STAGE_NAMES if stage_states.get(name) != "done"), None)
    completed = analysis.compatible_complete(job)
    interrupted = _owned_analysis(job) and job.status in {"pending", "running"} and active is None
    status = ("completed" if completed else "failed" if interrupted or job.status == "failed" or
              job.status == "done" else "running" if job.status == "running" else "queued")
    friendly_stage = {"ingest": "media preparation", "asr": "transcription", "diarize": "speaker analysis",
                      "events": "audio analysis", "source_analysis": "story and visual analysis"}.get(current, "analysis")
    error = ("Analysis was interrupted. Select Analyze source to resume." if interrupted else
             "No speech was found in this video. This analysis profile needs dialogue." if
             status == "failed" and "No speech was found" in (job.error or "") else
             f"Analysis stopped during {friendly_stage}. Retry from this source." if status == "failed" else None)
    return {"status": status, "job_id": job.id, "current_stage": current,
            "progress": (active or {}).get("progress"), "error_summary": error,
            "evidence": analysis.evidence(job), "profile": analysis.PROFILE}


def _run_library_analysis(job_id: str) -> None:
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.video_intelligence import analysis

    job = queue.get_job(job_id)
    if job is None:
        return
    from ideogen_pipeline import analysis_runs
    from backend.analyzer_views import source_video_dna
    run = None
    def progress(stage: str, fraction: float, message: str) -> None:
        with _analysis_lock:
            _analysis_active[job_id] = {"stage": stage, "progress": fraction if fraction >= 0 else None}
    try:
        run = analysis_runs.create_analysis_run(job)
        queue.run_stages(job, analysis.stages(), progress)
        completed = queue.get_job(job_id)
        if not completed or not analysis.compatible_complete(completed):
            queue.set_job_status(job_id, "failed", "Required transcript or source analysis is unavailable")
            analysis_runs.fail_analysis_run(run['analysis_run_id'], "Required transcript or source analysis is unavailable")
        else:
            dna = source_video_dna(completed, run)
            if dna is not None:
                analysis_runs.complete_analysis_run(completed, run['analysis_run_id'], dna)
            else:
                analysis_runs.mark_analysis_run_unavailable(run['analysis_run_id'], "Completed source analysis artifacts are unavailable.")
    except Exception:
        if run is not None:
            analysis_runs.fail_analysis_run(run['analysis_run_id'], "Analysis could not complete")
        logger.exception("Video Intelligence analysis failed for job %s", job_id)
        if (queue.get_job(job_id) or job).status != "failed":
            queue.set_job_status(job_id, "failed", "Analysis could not complete")
    finally:
        with _analysis_lock:
            _analysis_active.pop(job_id, None)


@router.post("/library/{identity_id}/analyze", status_code=202)
def analyze_library_source(identity_id: str, background_tasks: BackgroundTasks) -> dict:
    return _start_library_analysis(identity_id, background_tasks)


@router.post("/library/{identity_id}/retry", status_code=202)
def retry_library_analysis(identity_id: str, background_tasks: BackgroundTasks) -> dict:
    with _analysis_lock:
        status = _source_status(identity_id)
        if status["analysis_state"] in {"queued", "running"}:
            raise HTTPException(409, "Analysis is already active; wait for it to finish.")
        if not _source_retry_supported(identity_id, status):
            raise HTTPException(409, "Retry is unavailable for this source's current analysis state.")
        return _start_library_analysis(identity_id, background_tasks, retry=True)


def _source_retry_supported(identity_id: str, status: dict) -> bool:
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.video_intelligence import analysis
    identity = _evidence_identity(identity_id)
    if not any(Path(ref).is_file() for ref in identity.local_media_refs):
        return False
    jobs = [job for job_id in identity.analyzer_job_ids if (job := queue.get_job(job_id))]
    owned = next((job for job in jobs if _owned_analysis(job)), None)
    if owned is not None and not Path(owned.source).is_file():
        return False
    if owned is None and not (identity.library_source_ids or identity.dataset_source_ids or identity.creator_research_ids):
        return False
    if status["analysis_state"] in {"failed", "interrupted"}:
        return True
    if status["analysis_state"] == "partial":
        return bool(jobs) and not any(analysis.compatible_complete(job) for job in jobs)
    return False


def _start_library_analysis(identity_id: str, background_tasks: BackgroundTasks, *, retry: bool = False) -> dict:
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.ingest.normalize import FfmpegError, probe
    from ideogen_pipeline.video_intelligence import analysis

    with _analysis_lock:
        item = _library_item(identity_id)
        jobs = [job for job_id in item.analyzer_job_ids if (job := queue.get_job(job_id))]
        if not retry:
            for job in jobs:
                if analysis.compatible_complete(job):
                    return _analysis_response(job)
        active = next((job for job in jobs if job.id in _analysis_active), None)
        if active:
            return _analysis_response(active)
        owned = next((job for job in jobs if _owned_analysis(job)), None)
        if jobs and owned is None and not retry:
            raise HTTPException(409, "An incomplete analysis job is already linked to this source. Review it before starting another.")
        if owned is None:
            media = next((Path(ref) for ref in item.local_media_refs if Path(ref).is_file()), None)
            if media is None:
                raise HTTPException(409, "Local source media is missing. Download or upload it before analysis.")
            try:
                info = probe(media)
            except (FfmpegError, OSError) as error:
                raise HTTPException(400, "Source media is not a readable video.") from error
            if info.duration_sec <= 0 or info.width <= 0 or info.height <= 0 or not info.has_audio:
                raise HTTPException(400, "Analysis needs a readable video with audio.")
            source_ref = (f"library_source:{item.library_source_ids[0]}" if item.library_source_ids else
                          f"dataset_source:{item.dataset_source_ids[0]}" if item.dataset_source_ids else
                          f"creator_video:{item.creator_catalog_ids[0]}" if item.creator_catalog_ids else None)
            if source_ref is None:
                raise HTTPException(409, "This source has no stable record for analysis linkage.")
            provenance = {"source_ref": source_ref, "source_identity_id": item.identity_id,
                          "video_intelligence_profile": analysis.PROFILE, "canonical_url": item.normalized_url,
                          "platform": item.platform, "external_video_id": item.platform_media_id,
                          "media_sha256": item.media_sha256}
            job = queue.create_job("file", str(media), json.dumps(config.Settings().to_json()),
                                   title=item.source_title, source_provenance=provenance, job_mode="research")
        else:
            job = owned
            if not Path(job.source).is_file():
                raise HTTPException(409, "The linked analysis source media is missing.")
        _analysis_active[job.id] = {"stage": None, "progress": None}
    background_tasks.add_task(_run_library_analysis, job.id)
    return {"status": "queued", "job_id": job.id, "current_stage": None, "progress": None,
            "error_summary": None, "evidence": analysis.evidence(job), "profile": analysis.PROFILE}


def _source_status(identity_id: str, local_available: bool | None = None) -> dict:
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.video_intelligence.run_status import project_status

    identity = _evidence_identity(identity_id)
    states = {}
    evidence_jobs = set()
    for name, endpoint, fields in (
        ("transcript", library_transcript, ("segments",)),
        ("story", library_story, ("semantic_units", "story_segments")),
        ("visual", library_visual, ("groups",)),
        ("audio", library_audio, ("groups",)),
    ):
        try:
            detail = endpoint(identity_id)
            states[name] = "available" if any(detail.get(field) for field in fields) else "missing"
            if states[name] == "available" and detail.get("job_id"):
                evidence_jobs.add(detail["job_id"])
        except (HTTPException, OSError, ValueError, TypeError, KeyError, AttributeError):
            states[name] = "unknown"
    with _analysis_lock:
        active = dict(_analysis_active)
    result = project_status(identity_id, identity.analyzer_job_ids, config.db_path(), config.jobs_dir(),
                            states, active, local_available if local_available is not None else
                            any(Path(ref).is_file() for ref in identity.local_media_refs), evidence_jobs)
    state = result["analysis_state"]
    result["status"] = {"complete": "completed", "partial": "completed", "interrupted": "failed",
                        "never_analyzed": "not_analyzed"}.get(state, state)
    result["evidence_states"] = {key: ("analyzing" if state in {"queued", "running"} else
                                      "failed" if state in {"failed", "interrupted"} else "not_yet") if value == "missing" else value
                                 for key, value in result["evidence_availability"].items() if key != "dna"}
    result["evidence"] = {key: value == "available" for key, value in result["evidence_availability"].items()}
    job = queue.get_job(result["job_id"]) if result["job_id"] else None
    result["evidence"].update(
        media=any(Path(ref).is_file() for ref in identity.local_media_refs),
        diarization=bool(_read_cached_envelope(job.dir, "diarize")[0]) if job else False,
        source_analysis=bool(_read_cached_envelope(job.dir, "source_analysis")[0]) if job else False,
    )
    result["error_summary"] = ("Analysis was interrupted. Previous evidence is preserved." if state == "interrupted" else
                               "Latest analysis failed. Previous evidence is preserved." if state == "failed" else None)
    return result


@router.get("/library/{identity_id}/analysis-status")
def library_analysis_status(identity_id: str) -> dict:
    return _source_status(identity_id)


@router.get("/library/{identity_id}/intelligence")
def source_intelligence(identity_id: str) -> dict:
    from ideogen_pipeline.video_intelligence.intelligence import project_intelligence

    identity = _evidence_identity(identity_id)
    status = _source_status(identity_id)
    cached = []
    for label, reader, fields, inspector, category in (
        ("Speech", library_transcript, ("segments",), "Transcript", "observed"),
        ("Story", library_story, ("semantic_units", "story_segments", "hooks", "payoff_relationships"), "Story", "inferred"),
        ("Visual", library_visual, ("groups",), "Visual", "observed"),
        ("Audio", library_audio, ("groups",), "Audio", "observed"),
    ):
        try:
            detail = reader(identity_id)
            items = [{"label": field.replace("_", " ").capitalize(),
                      "value": f"{len(detail[field])} recorded {'categories' if field == 'groups' else 'items'}",
                      "evidence_class": category, "confidence": None, "source": "cached_evidence",
                      "method": detail.get("method"), "artifact": detail.get("artifact"), "inspect": inspector}
                     for field in fields if detail.get(field)]
            if items:
                cached.append({"label": label, "items": items})
        except (HTTPException, OSError, ValueError, TypeError, AttributeError):
            pass  # Canonical status already records unknown; never promote failed reads.
    result = project_intelligence(identity_id, identity.analyzer_job_ids, config.db_path(), config.jobs_dir(), status, cached)
    result["retry_supported"] = _source_retry_supported(identity_id, status)
    return result


def _evidence_identity(identity_id: str):
    from ideogen_pipeline.video_intelligence.identity import SourceIdentity

    raw = next((row for row in _project_index()["source_identities"] if row["source_id"] == identity_id), None)
    if raw is None:
        raise HTTPException(404, "Library source not found")
    return SourceIdentity.from_dict(raw)


def _transcript_segments(document: dict | None) -> list[dict]:
    if not isinstance(document, dict):
        return []
    document = document.get("data", document)
    if not isinstance(document, dict):
        return []
    rows = document.get("segments")
    if not isinstance(rows, list):
        return []
    def timestamp(value):
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 else None
    return [{"start_s": timestamp(row.get("start")), "end_s": timestamp(row.get("end")),
             "speaker": str(row["speaker"]) if isinstance(row.get("speaker"), (str, int)) else None,
             "text": row["text"]}
            for row in rows if isinstance(row, dict) and isinstance(row.get("text"), str)]


@router.get("/library/{identity_id}/transcript")
def library_transcript(identity_id: str) -> dict:
    from ideogen_pipeline.jobs import queue

    item = _evidence_identity(identity_id)
    result = {"job_id": None, "artifact": None, "segments": [], "media_url": None}
    jobs = sorted((job for job_id in item.analyzer_job_ids if (job := queue.get_job(job_id))),
                  key=lambda job: (job.created_at, job.id), reverse=True)
    for job in jobs:
        for name in ("diarize", "asr"):
            document, _ = _read_envelope(job.dir, name)
            segments = _transcript_segments(document)
            if not segments:
                continue
            result.update(job_id=job.id, artifact=name, segments=segments)
            ingest, _ = _read_envelope(job.dir, "ingest")
            media = (ingest or {}).get("media_path") if isinstance(ingest, dict) else None
            path = Path(media) if isinstance(media, str) and media else None
            if path is not None and not path.is_absolute():
                path = job.dir / path
            if path is not None and path.is_file():
                for root, prefix in ((job.dir.resolve(), f"/media/jobs/{quote(job.id, safe='')}/"),
                                     (config.home_dir().resolve(), "/media/")):
                    try:
                        relative = path.resolve().relative_to(root)
                    except ValueError:
                        continue
                    result["media_url"] = prefix + quote(relative.as_posix(), safe="/")
                    break
            return result
    # Dataset-only sources use their existing verified cache references.
    _, registry_root, _ = _paths()
    if item.dataset_source_ids and registry_root.is_dir():
        from ideogen_pipeline.dataset_factory.contracts import ArtifactRef
        from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
        registry = DatasetRegistry(registry_root)
        for source in registry.read("sources"):
            if source["source_id"] not in item.dataset_source_ids:
                continue
            for name in ("diarization", "asr"):
                reference = source.get("artifact_refs", {}).get(name)
                if not reference:
                    continue
                try:
                    path = registry.resolve_local_asset(ArtifactRef.from_dict(reference))
                    segments = _transcript_segments(json.loads(path.read_text()))
                except (OSError, ValueError, KeyError):
                    continue
                if segments:
                    result.update(artifact=f"dataset:{name}", segments=segments)
                    if any(Path(ref).is_file() for ref in item.local_media_refs):
                        result["media_url"] = f"/api/dataset/media/{source['media']['sha256']}"
                    return result
    return result


def _story_projection(document) -> dict | None:
    if not isinstance(document, dict):
        return None
    document = document.get("data", document)
    if not isinstance(document, dict):
        return None
    story = document.get("story_semantics", document)
    if not isinstance(story, dict) or not any(key in story for key in ("semantic_units", "story_segments")):
        return None
    fields = {
        "semantic_units": ("semantic_unit_id", "start_ms", "end_ms", "transcript", "primary_story_role", "secondary_roles", "confidence", "source"),
        "story_segments": ("story_id", "start_ms", "end_ms", "semantic_unit_ids", "topic_summary", "start_reason", "end_reason", "confidence", "source"),
        "hooks": ("id", "semantic_unit_id", "start_ms", "end_ms", "hook_types", "confidence"),
        "payoff_relationships": ("id", "story_id", "setup_unit_ids", "payoff_unit_id", "relationship", "confidence"),
    }
    provenance = story.get("provenance")
    result = {"status": story.get("status"), "method": provenance.get("method") if isinstance(provenance, dict) else None}
    for name, keys in fields.items():
        rows = story.get(name)
        result[name] = [{key: row[key] for key in keys if key in row}
                        for row in (rows if isinstance(rows, list) else []) if isinstance(row, dict)]
    return result


@router.get("/library/{identity_id}/story")
def library_story(identity_id: str) -> dict:
    from ideogen_pipeline.jobs import queue
    item = _evidence_identity(identity_id)
    jobs = sorted((job for job_id in item.analyzer_job_ids if (job := queue.get_job(job_id))),
                  key=lambda job: (job.created_at, job.id), reverse=True)
    for job in jobs:
        document, _ = _read_envelope(job.dir, "source_analysis")
        story = _story_projection(document)
        if story and (story["semantic_units"] or story["story_segments"]):
            return {"job_id": job.id, "artifact": "source_analysis.story_semantics", **story}
    _, registry_root, _ = _paths()
    if item.dataset_source_ids and registry_root.is_dir():
        from ideogen_pipeline.dataset_factory.contracts import ArtifactRef
        from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
        registry = DatasetRegistry(registry_root)
        for source in registry.read("sources"):
            if source["source_id"] not in item.dataset_source_ids:
                continue
            reference = source.get("artifact_refs", {}).get("semantic_timeline")
            if not reference:
                continue
            try:
                document = json.loads(registry.resolve_local_asset(ArtifactRef.from_dict(reference)).read_text())
                story = _story_projection(document)
            except (OSError, ValueError, KeyError):
                continue
            if story and (story["semantic_units"] or story["story_segments"]):
                return {"job_id": None, "artifact": "dataset:semantic_timeline", **story}
    return {"job_id": None, "artifact": None, "status": "unavailable", "method": None,
            "semantic_units": [], "story_segments": [], "hooks": [], "payoff_relationships": []}


def _visual_projection(document, job=None, scenes=None) -> list[dict]:
    if not isinstance(document, dict):
        document = {}
    document = document.get("data", document)
    if not isinstance(document, dict):
        document = {}
    groups: dict[str, list] = {}

    def seconds(value, scale=1):
        return value / scale if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 else None

    def add(category, row, kind, description, *, milliseconds=False, method=None):
        if not isinstance(row, dict):
            return
        start = seconds(row.get("timestamp_ms", row.get("start_ms")), 1000) if milliseconds else seconds(row.get("timestamp", row.get("start")))
        end = seconds(row.get("end_ms"), 1000) if milliseconds else seconds(row.get("end"))
        thumbnail = None
        if job:
            for key in ("frame_path", "thumbnail_path", "image_path", "frame_ref"):
                value = row.get(key)
                if not isinstance(value, str):
                    continue
                path = Path(value)
                if not path.is_absolute():
                    path = job.dir / path
                try:
                    relative = path.resolve().relative_to(job.dir.resolve())
                except ValueError:
                    continue
                if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                    thumbnail = f"/media/jobs/{quote(job.id, safe='')}/{quote(relative.as_posix(), safe='/')}"
                    break
        provenance = row.get("provenance") or {}
        method = method or (provenance.get("detector") if isinstance(provenance, dict) else None)
        value = row.get("confidence")
        groups.setdefault(category, []).append({
            "start_s": start, "end_s": end, "type": kind or "unknown", "description": description,
            "confidence": value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1 else None,
            "method": method, "status": row.get("status"), "thumbnail_url": thumbnail,
        })

    def rows(value):
        return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []

    editing = document.get("source_editing") or {}
    if isinstance(editing, dict):
        for name, category in (("shots", "Shots"), ("cuts", "Shots"), ("transitions", "Shots"), ("reframes", "Framing"), ("zooms", "Motion")):
            for row in rows(editing.get(name)):
                kind = row.get("type") or name
                description = row.get("subtype") or kind
                evidence = row.get("evidence") or {}
                if isinstance(evidence, dict) and evidence.get("classification"):
                    description = f"{description} · {evidence['classification']}"
                add(category, row, kind, description, milliseconds=True, method=row.get("source"))
    if not groups.get("Shots") and isinstance(scenes, list):
        for value in scenes:
            if seconds(value) is not None:
                add("Shots", {"timestamp": value}, "shot_boundary", "Cached scene boundary", method="scenes.json")
    observations = rows(document.get("visual_observations"))
    for row in observations or rows(document.get("raw_visual_observations")):
        if "face_count" in row:
            add("People", row, row.get("type") or "face_observation", f"Detected faces: {row['face_count']}")
    layout = document.get("source_layout")
    if isinstance(layout, dict) and layout.get("layout_mode"):
        add("Framing", layout, "source_layout", f"Cached layout: {layout['layout_mode']}")
    for row in rows(document.get("text_tracks")):
        if isinstance(row.get("text"), str):
            add("Graphics / Text", row, "ocr_text", row["text"])
    understanding = document.get("visual_understanding") or {}
    if isinstance(understanding, dict):
        for row in rows(understanding.get("visual_units")):
            kind = row.get("visual_type")
            if kind:
                add("Graphics / Text" if kind in {"screenshot", "meme_or_graphic"} else "Shots", row, kind, f"Cached interpretation: {kind}", milliseconds=True,
                    method="visual_understanding")
    for row in rows(document.get("raw_visual_semantic_observations")):
        value = row.get("frame_change_from_previous")
        if isinstance(value, (int, float)) and math.isfinite(value):
            add("Motion", row, "frame_change", f"Cached frame-change measure: {value}", method=row.get("model_or_detector"))
    return [{"category": category, "events": sorted(events, key=lambda event: (event["start_s"] is None, event["start_s"] or 0))}
            for category in ("Shots", "Framing", "People", "Motion", "Graphics / Text") if (events := groups.get(category))]


@router.get("/library/{identity_id}/visual")
def library_visual(identity_id: str) -> dict:
    from ideogen_pipeline.jobs import queue
    item = _evidence_identity(identity_id)
    jobs = sorted((job for job_id in item.analyzer_job_ids if (job := queue.get_job(job_id))),
                  key=lambda job: (job.created_at, job.id), reverse=True)
    for job in jobs:
        document, _ = _read_envelope(job.dir, "source_analysis")
        scenes, _ = _read_envelope(job.dir, "scenes")
        groups = _visual_projection(document, job, scenes)
        if groups:
            return {"job_id": job.id, "artifact": "source_analysis / scenes", "groups": groups}
    _, registry_root, _ = _paths()
    if item.dataset_source_ids and registry_root.is_dir():
        from ideogen_pipeline.dataset_factory.contracts import ArtifactRef
        from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
        registry = DatasetRegistry(registry_root)
        for source in registry.read("sources"):
            if source["source_id"] not in item.dataset_source_ids:
                continue
            references = source.get("artifact_refs", {})
            documents = {}
            for name in ("semantic_timeline", "scenes"):
                if name not in references:
                    continue
                try:
                    documents[name] = json.loads(registry.resolve_local_asset(ArtifactRef.from_dict(references[name])).read_text())
                except (OSError, ValueError, KeyError):
                    continue
            scenes = documents.get("scenes")
            if isinstance(scenes, dict):
                scenes = scenes.get("data")
            groups = _visual_projection(documents.get("semantic_timeline"), scenes=scenes)
            if groups:
                return {"job_id": None, "artifact": "dataset:semantic_timeline / scenes", "groups": groups}
    return {"job_id": None, "artifact": None, "groups": []}


def _audio_projection(source=None, events=None, diarize=None, asr=None, curves=None) -> list[dict]:
    def document(value):
        if not isinstance(value, dict):
            return {}
        value = value.get("data", value)
        return value if isinstance(value, dict) else {}
    def rows(value):
        return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []
    def number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    source, events, diarize, asr, curves = map(document, (source, events, diarize, asr, curves))
    intelligence = document(source.get("audio_intelligence", source))
    groups: dict[str, list] = {}
    def add(category, row, kind, description, evidence_class, *, milliseconds=False, method=None):
        start = row.get("timestamp_ms", row.get("start_ms")) if milliseconds else row.get("start")
        end = row.get("end_ms") if milliseconds else row.get("end")
        scale = 1000 if milliseconds else 1
        confidence = row.get("confidence")
        groups.setdefault(category, []).append({
            "start_s": start / scale if number(start) and start >= 0 else None,
            "end_s": end / scale if number(end) and end >= 0 else None,
            "type": kind, "description": description, "evidence_class": evidence_class,
            "confidence": confidence if number(confidence) and 0 <= confidence <= 1 else None,
            "method": method,
        })
    speech = rows(diarize.get("segments")) or rows(asr.get("segments"))
    for row in speech:
        if isinstance(row.get("text"), str):
            add("Speech", row, "speech_region", row["text"], "detector_output", method="Cached ASR / diarization")
    for row in rows(diarize.get("turns")):
        if "speaker" in row:
            add("Speakers", row, "speaker_turn", f"Speaker: {row['speaker']}", "detector_output", method="Cached diarization")
    for row in rows(events.get("raw_audio_observations")):
        if row.get("type") not in {"music", "sfx"}:
            continue
        labels = row.get("source_detector_labels")
        labels = ", ".join(str(value) for value in labels) if isinstance(labels, list) else ""
        kind = row.get("subtype") or row["type"]
        add("Music" if row["type"] == "music" else "SFX", row, kind,
            f"Detector labels: {labels}" if labels else f"Detector output: {kind}",
            "detector_output", method=row.get("model_or_detector"))
    for row in rows(events.get("timeline")):
        kind = row.get("type")
        if kind == "pause":
            add("Pauses", row, kind, "Cached transcript pause", "interpreted_label", method="Transcript timing rules")
        elif isinstance(kind, str):
            sources = row.get("sources")
            add("SFX", row, kind, f"Detected audio event: {kind}", "detector_output",
                method=" + ".join(str(value) for value in sources) if isinstance(sources, list) else None)
    for row in rows(intelligence.get("audio_segments")):
        kind = row.get("type")
        category = {"silence": "Pauses", "speech": "Speech", "speech_music": "Speech", "speech_with_music": "Speech", "music": "Music", "sfx": "SFX"}.get(kind, "Dynamics")
        if category == "Speech" and speech:
            continue
        if isinstance(kind, str):
            add(category, row, kind, f"Cached audio classification: {kind}", "interpreted_label", milliseconds=True,
                method=row.get("source_detector_model"))
    for row in rows(intelligence.get("music_segments")):
        presence = row.get("presence") if isinstance(row.get("presence"), str) else "unknown"
        description = f"{'Approximate presence' if row.get('dominance_is_approximate') else 'Cached presence'}: {presence}"
        if row.get("energy_trend") is not None:
            description += f" · Energy trend: {row['energy_trend']}"
        add("Music", row, "music_presence", description, "interpreted_label", milliseconds=True)
    for row in rows(intelligence.get("sfx_events")):
        kind = row.get("subtype") or row.get("type") or "unknown"
        add("SFX", row, kind, f"Cached SFX label: {kind}", "interpreted_label", milliseconds=True)
    dynamics = document(intelligence.get("dynamics"))
    measurements = [f"{key}: {dynamics[key]}" for key in ("average_rms", "median_rms", "dynamic_range_db_approx") if number(dynamics.get(key))]
    if measurements:
        add("Dynamics", {}, "signal_summary", " · ".join(measurements), "measured_signal", method="Cached RMS measurements")
    for name in ("transient_peaks", "strong_energy_changes"):
        for row in rows(dynamics.get(name)):
            values = [f"{key}: {row[key]}" for key in ("flux", "rms", "delta_rms") if number(row.get(key))]
            add("Dynamics", row, name, " · ".join(values) or name, "measured_signal", milliseconds=True, method="Cached RMS / spectral flux")
    for row in rows(dynamics.get("speech_pauses")):
        add("Pauses", row, "speech_pause", "Cached gap between speech regions", "interpreted_label", milliseconds=True)
    for row in rows(intelligence.get("ducking_events")):
        kind = row.get("type") or "unknown"
        add("Dynamics", row, kind, row.get("description") or kind, "interpreted_label", milliseconds=True)
    if not measurements:
        for name in ("rms", "flux", "dynamics"):
            values = curves.get(name)
            if isinstance(values, list) and values:
                grid = curves.get("grid_sec")
                description = f"Cached {name} curve: {len(values)} samples"
                if number(grid):
                    description += f" · Grid: {grid}s"
                add("Dynamics", {}, name, description, "measured_signal", method="curves.json")
    return [{"category": category, "events": sorted(events, key=lambda event: (event["start_s"] is None, event["start_s"] or 0))}
            for category in ("Speech", "Pauses", "Speakers", "Music", "SFX", "Dynamics") if (events := groups.get(category))]


@router.get("/library/{identity_id}/reference-shorts")
def library_reference_shorts(identity_id: str) -> dict:
    """Compact cached overlay; generation provenance is distinct from alignment verification."""
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline.video_intelligence.reference_shorts import project_reference_shorts

    identity = _evidence_identity(identity_id)
    _, registry_root, _ = _paths()
    jobs = [job for job_id in identity.analyzer_job_ids if (job := queue.get_job(job_id))]
    return {"schema_version": "reference_short_overlay_v1", "identity_id": identity_id,
            "shorts": project_reference_shorts(identity, registry_root, jobs)}


@router.get("/library/{identity_id}/compare")
def library_compare(identity_id: str, short_a: str | None = None, short_b: str | None = None):
    from ideogen_pipeline.video_intelligence.compare import project_compare

    identity = _evidence_identity(identity_id)
    try:
        return project_compare(_paths()[1], identity_id, identity.dataset_source_ids,
                               library_reference_shorts(identity_id)["shorts"], _review_items(), short_a, short_b)
    except json.JSONDecodeError as error:
        logger.exception("Compare projection encountered unreadable JSON")
        raise HTTPException(503, "Comparison evidence could not be read; please retry") from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except (OSError, KeyError, TypeError):
        logger.exception("Compare projection could not read cached records")
        raise HTTPException(503, "Comparison evidence could not be read; please retry")


@router.get("/library/{identity_id}/reference-shorts/{short_id}")
def library_reference_short_detail(identity_id: str, short_id: str) -> dict:
    from ideogen_pipeline.video_intelligence.reference_shorts import project_reference_detail

    identity = _evidence_identity(identity_id)
    overlay = library_reference_shorts(identity_id)
    if not any(short["short_id"] == short_id for short in overlay["shorts"]):
        raise HTTPException(status_code=404, detail="Reference short is not linked to this source")
    _, registry_root, _ = _paths()
    return project_reference_detail(registry_root, short_id, identity.dataset_source_ids)


def _repair_context(identity_id: str, short_id: str):
    identity = _evidence_identity(identity_id)
    item = next((row for row in _review_items() if row.short_id == short_id), None)
    if not item or item.source_identity != identity_id or item.source_id not in identity.dataset_source_ids:
        raise HTTPException(404, "Registered short is not linked to this source context")
    return identity, item


@router.get("/library/{identity_id}/reference-shorts/{short_id}/lineage")
def library_repair_lineage(identity_id: str, short_id: str):
    from ideogen_pipeline.dataset_factory.contracts import REPAIR_DIMENSIONS, REASON_TAGS
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.dataset_factory.repair import project_lineage, review_reference

    _, item = _repair_context(identity_id, short_id)
    try:
        result = project_lineage(DatasetRegistry(_paths()[1]), short_id)
        trigger = review_reference(item.current_review) if item.current_status == "needs_fix" and item.current_review else None
        return {**result, "source_identity": identity_id, "current_review_status": item.current_status,
                "can_request": trigger is not None, "triggering_review_id": trigger,
                "request_options": {"dimensions": sorted(REPAIR_DIMENSIONS), "reason_tags": sorted(REASON_TAGS)}}
    except (OSError, ValueError, KeyError, TypeError):
        logger.exception("Repair lineage could not be read")
        raise HTTPException(503, "Correction history could not be read; please retry")


class RepairChangeInput(BaseModel):
    dimension: str
    note: str | None = None


class RepairRequestInput(BaseModel):
    repair_request_id: str
    triggering_review_id: str
    requested_changes: list[RepairChangeInput]
    reason_tags: list[str] = []
    note: str | None = None


@router.post("/library/{identity_id}/reference-shorts/{short_id}/repair-requests", status_code=201)
def library_create_repair(identity_id: str, short_id: str, body: RepairRequestInput):
    from ideogen_pipeline.dataset_factory.contracts import RepairChange
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.dataset_factory.repair import create_repair_request

    identity, _ = _repair_context(identity_id, short_id)
    try:
        result = create_repair_request(DatasetRegistry(_paths()[1]), source_identity=identity_id,
            source_ids=identity.dataset_source_ids, parent_short_id=short_id,
            triggering_review_id=body.triggering_review_id, repair_request_id=body.repair_request_id,
            requested_changes=[RepairChange(change.dimension, change.note) for change in body.requested_changes],
            reason_tags=body.reason_tags, note=body.note, provenance={"source": "video_intelligence_human"})
        return result.to_dict()
    except json.JSONDecodeError:
        logger.exception("Repair registry contains unreadable JSON")
        raise HTTPException(503, "Repair records could not be read; please retry")
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except (OSError, KeyError, TypeError):
        logger.exception("Repair request could not be saved")
        raise HTTPException(503, "Repair request could not be confirmed; retry with the same request ID")


@router.get("/library/{identity_id}/audio")
def library_audio(identity_id: str) -> dict:
    from ideogen_pipeline.jobs import queue
    item = _evidence_identity(identity_id)
    jobs = sorted((job for job_id in item.analyzer_job_ids if (job := queue.get_job(job_id))),
                  key=lambda job: (job.created_at, job.id), reverse=True)
    for job in jobs:
        names = ("source_analysis", "events", "diarize", "asr", "curves")
        documents = [_read_envelope(job.dir, name)[0] for name in names]
        groups = _audio_projection(*documents)
        if groups:
            return {"job_id": job.id, "artifacts": [name for name, value in zip(names, documents) if value is not None], "groups": groups}
    _, registry_root, _ = _paths()
    if item.dataset_source_ids and registry_root.is_dir():
        from ideogen_pipeline.dataset_factory.contracts import ArtifactRef
        from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
        registry = DatasetRegistry(registry_root)
        for source in registry.read("sources"):
            if source["source_id"] not in item.dataset_source_ids:
                continue
            documents = {}
            for name in ("semantic_timeline", "diarization", "asr"):
                reference = source.get("artifact_refs", {}).get(name)
                if not reference:
                    continue
                try:
                    documents[name] = json.loads(registry.resolve_local_asset(ArtifactRef.from_dict(reference)).read_text())
                except (OSError, ValueError, KeyError):
                    continue
            groups = _audio_projection(documents.get("semantic_timeline"), diarize=documents.get("diarization"), asr=documents.get("asr"))
            if groups:
                return {"job_id": None, "artifacts": [f"dataset:{name}" for name in documents], "groups": groups}
    return {"job_id": None, "artifacts": [], "groups": []}


@router.post("/sources/upload", status_code=201)
def upload_source(file: UploadFile = File(...), title: str = Form(""), creator: str = Form("")) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        raise HTTPException(400, "Upload an MP4, MOV, MKV, WebM, or M4V video.")
    media_root = config.home_dir() / "video_intelligence" / "library_media"
    media_root.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    temp = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=media_root, prefix=".upload-", suffix=suffix, delete=False) as stream:
            temp = Path(stream.name)
            for chunk in iter(lambda: file.file.read(4 * 1024 * 1024), b""):
                size += len(chunk); digest.update(chunk); stream.write(chunk)
        if not size:
            raise HTTPException(400, "The uploaded file is empty.")
        from ideogen_pipeline.ingest.normalize import FfmpegError, probe
        try:
            media_info = probe(temp)
        except FfmpegError as error:
            raise HTTPException(400, "The uploaded file is not a readable video.") from error
        if media_info.duration_sec <= 0:
            raise HTTPException(400, "The uploaded video has no usable duration.")
        found = matching_source(library_items(), media_sha256=digest.hexdigest())
        if found["state"] == "already":
            return {"status": "already", "identity_id": found["identity_id"]}
        final = media_root / f"{digest.hexdigest()}{suffix}"
        if not final.exists():
            temp.replace(final)
        row = upload_record(digest=digest.hexdigest(), media_path=final, duration_s=media_info.duration_sec,
                            title=title or Path(file.filename or "").stem, creator=creator)
        _, _, intake_path = _paths()
        try:
            append_source(intake_path, row)
        except FileExistsError as error:
            raise HTTPException(409, str(error)) from error
        item = next((item for item in library_items() if row["source_id"] in item.library_source_ids), None)
        if not item:
            raise HTTPException(500, "Source was saved but Library projection is unavailable.")
        return {"status": "added", "identity_id": item.identity_id}
    finally:
        if temp:
            temp.unlink(missing_ok=True)


@router.get("/library")
def list_library(
    visibility: Literal["active", "archived", "all"] = "active",
    platform: str | None = None,
    creator: str | None = None,
    analysis_status: str | None = None,
    media_available: bool | None = None,
    dataset_available: bool | None = None,
    identity_state: Literal["verified", "probable", "unresolved", "conflict"] | None = None,
    long_form: bool | None = None,
    sort: Literal["newest", "title", "duration", "analysis_updated", "dataset_activity"] = "newest",
) -> dict:
    all_items = library_items()
    items = filter_library([item for item in all_items if visibility == "all" or item.visibility_state == visibility], platform=platform, creator=creator,
                           analysis_status=analysis_status, media_available=media_available,
                           dataset_available=dataset_available, identity_state=identity_state,
                           long_form=long_form, sort=sort)
    return {"schema_version": "video_intelligence_library_v1", "count": len(items),
            "total_count": len(all_items), "archived_count": sum(item.visibility_state == "archived" for item in all_items),
            "items": [item.to_dict() for item in items]}


@router.get("/library/{identity_id}")
def get_library_item(identity_id: str) -> dict:
    for item in library_items():
        if item.identity_id == identity_id:
            return item.to_dict()
    raise HTTPException(404, "Library identity not found")


if __package__:
    from .video_intelligence_learning_api import router as learning_router
else:
    from video_intelligence_learning_api import router as learning_router
router.include_router(learning_router)

if __package__:
    from .video_intelligence_retirement_api import router as retirement_router
else:
    from video_intelligence_retirement_api import router as retirement_router
router.include_router(retirement_router)
