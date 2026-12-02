"""Learning projection and explicit reference intake over Dataset infrastructure."""
from ideogen_pipeline.file_locks import acquire_file_lock
import json
import logging
import threading
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field, field_validator

if __package__:
    from . import dataset_api as dataset
else:
    import dataset_api as dataset

from ideogen_pipeline.dataset_factory import batches, reference_intake
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.video_intelligence.learning import dataset_health, project_learning

router = APIRouter()
if __package__:from .video_intelligence_calibration_api import router as calibration_router
else:from video_intelligence_calibration_api import router as calibration_router
router.include_router(calibration_router)
logger = logging.getLogger(__name__)
def source_api():
    if __package__:
        from . import video_intelligence_api
    else:
        import video_intelligence_api
    return video_intelligence_api


Sections = Literal["overview", "sources", "shorts", "examples", "reviews", "preferences", "performance", "intakes"]


def learning(identity=None, section="sources", offset=0, limit=20, batch_id=None):
    vi = source_api()
    if identity:
        vi._evidence_identity(identity)
    try:
        reg = DatasetRegistry(vi._paths()[1])
        items = vi.library_items()
        return project_learning(reg, vi._review_items(items), items, identity_id=identity,
                                section=section, offset=offset, limit=limit, batch_id=batch_id)
    except (ValueError, OSError, KeyError, TypeError):
        logger.exception("Learning records could not be read")
        raise HTTPException(503, "Learning records could not be read. Retry without changing records.") from None


@router.get("/learning")
def global_learning(section: Sections = "overview", offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), batch_id: str | None = None):
    return learning(section=section, offset=offset, limit=limit, batch_id=batch_id)


@router.get("/learning/health")
def learning_health():
    vi = source_api()
    try:
        return dataset_health(DatasetRegistry(vi._paths()[1]))
    except (ValueError, OSError, KeyError, TypeError):
        raise HTTPException(503, "Dataset protection could not be verified. Existing backup tools remain available.") from None


@router.get("/learning/reference-dna")
def reference_dna(
    operation: Literal["presentation_reference", "selection_reference", "retention_reference", "motion_reference", "broll_reference"] | None = None,
    topic: str = Query("", max_length=1000), duration_s: float | None = Query(None, gt=0, allow_inf_nan=False),
    creator_id: str | None = None, style_id: str | None = None, profile_id: str | None = None,
    exclude_source_ids: list[str] = Query([]), exclude_source_identity_ids: list[str] = Query([]),
    exclude_job_ids: list[str] = Query([]), exclude_short_ids: list[str] = Query([]), exclude_creator_ids: list[str] = Query([]),
    offset: int = Query(0, ge=0), limit: int = Query(3, ge=1, le=20),
):
    """Read existing evidence or retrieve eligible local cases; no CREATE side effects."""
    from ideogen_pipeline.dataset_factory.reference_dna import project_reference_dna, retrieve_references, OPERATIONS

    vi = source_api()
    try:
        root = vi._paths()[1]
        if not root.is_dir(): raise OSError("Dataset registry is unavailable")
        references = project_reference_dna(DatasetRegistry(root), vi._project_index()["source_identities"])
        counts = {op: sum(r["eligibility"][op]["eligible"] for r in references) for op in OPERATIONS}
        items = retrieve_references(references, {"topic_summary": topic, "duration_s": duration_s}, operation,
            creator_id=creator_id, style_id=style_id, profile_id=profile_id, limit=limit,
            exclusions={"source_ids": exclude_source_ids, "source_identity_ids": exclude_source_identity_ids,
                        "job_ids": exclude_job_ids, "short_ids": exclude_short_ids, "creator_ids": exclude_creator_ids}) if operation else references[offset:offset+limit]
        return {"schema_version": "reference_dna_projection_v1", "total_references": len(references),
                "eligibility_counts": counts, "operation": operation, "items": items}
    except (ValueError, OSError, KeyError, TypeError):
        logger.exception("Reference evidence could not be read")
        raise HTTPException(503, "Reference evidence could not be read. Existing records remain unchanged.") from None


@router.get("/library/{identity_id}/learning")
def source_learning(identity_id: str, section: Sections = "shorts", offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return learning(identity_id, section, offset, limit)


class ReferenceMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str | None = None
    title: str | None = None
    origin: Literal["human", "ideogen", "opus", "vizard", "submagic", "unknown"] | None = None
    platform: str | None = None
    note: str | None = None
    creator_name: str | None = None
    followers: int | None = Field(None, ge=0, strict=True)
    origin_detail: str | None = None
    uploaded_at: str | None = None
    views: int | None = Field(None, ge=0, strict=True)
    likes: int | None = Field(None, ge=0, strict=True)
    comments: int | None = Field(None, ge=0, strict=True)
    shares: int | None = Field(None, ge=0, strict=True)
    saves: int | None = Field(None, ge=0, strict=True)


class ReferenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[dict]

    @field_validator("items")
    @classmethod
    def metadata(cls, rows):
        for row in rows:
            ReferenceMetadata.model_validate({k: v for k, v in row.items() if k not in {"media", "file_index"}})
        return rows
    origin: str = "unknown"
    generate_asr: bool = False
    local_visual: bool = False


def launch(reg, batch_id):
    lock = (reg.root / "batches" / batch_id / "analysis_status_v1.lock").open("a+")
    try:
        acquire_file_lock(lock, blocking=False)
    except BlockingIOError:
        lock.close()
        raise HTTPException(409, "Reference intake is already running.") from None
    try:
        manifest = batches.load_batch(reg, batch_id)
        status_path = reg.root / "batches" / batch_id / "analysis_status_v1.json"
        status = json.loads(status_path.read_text()) if status_path.is_file() else {"batch_id": batch_id, "shorts": {}}
        for entry in manifest["shorts"]:
            previous = status["shorts"].get(entry["short_id"], {})
            if previous.get("status") not in {"existing", "possible_match"}:
                status["shorts"][entry["short_id"]] = {"short_id": entry["short_id"], "title": entry.get("title") or entry.get("url") or "Uploaded short", "status": "queued"}
        status.update(phase="running", stage="queued")
        batches._save(status_path, status)
        threading.Thread(target=reference_intake.run_intake, args=(reg, batch_id, lock),
                         name=f"dataset-reference-{batch_id}", daemon=True).start()
    except Exception:
        lock.close()
        raise


def prepare(identity_id, body):
    vi = source_api()
    item = vi._library_item(identity_id)
    options = {"origin": body.origin, "generate_asr": body.generate_asr, "local_visual": body.local_visual}
    from ideogen_pipeline.jobs import queue
    for job_id in vi._evidence_identity(identity_id).analyzer_job_ids:
        job = queue.get_job(job_id)
        if job:
            cached = vi._read_cached_envelope(job.dir, "ingest")[0] or {}
            if cached.get("media_path") in item.local_media_refs:
                options["source_job_dir"] = str(job.dir)
                break
    reg = DatasetRegistry(vi._paths()[1])
    try:
        result = reference_intake.prepare_intake(reg, item, body.items, options)
    except (ValueError, OSError):
        logger.exception("Reference intake could not be prepared")
        raise HTTPException(409, "Reference intake needs readable local source media and a consistent source relationship.") from None
    launch(reg, result["batch_id"])
    return result


@router.post("/library/{identity_id}/reference-intakes", status_code=202)
def reference_urls(identity_id: str, body: ReferenceInput):
    if any("media" in entry or "file_index" in entry for entry in body.items):
        raise HTTPException(400, "Use upload for files; local paths are not accepted.")
    return prepare(identity_id, body)


@router.post("/library/{identity_id}/reference-intakes/upload", status_code=202)
def reference_upload(identity_id: str, items: str = Form(...), options: str = Form("{}"), files: list[UploadFile] = File(...)):
    vi = source_api()
    vi._library_item(identity_id)
    try:
        entries = json.loads(items)
        if not isinstance(entries, list) or len(entries) != len(files) or any(not isinstance(row, dict) for row in entries):
            raise ValueError()
        if any("media" in entry for entry in entries):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(400, "Provide one metadata row per uploaded file.") from None
    try:
        settings = ReferenceInput(items=entries, **json.loads(options))
    except (ValueError, TypeError):
        raise HTTPException(400, "Invalid evidence build options.") from None
    reg = DatasetRegistry(vi._paths()[1])
    upload_id = "collection_" + uuid4().hex[:16]
    for entry, file in zip(settings.items, files):
        entry["media"] = str(dataset._stored_upload(reg, upload_id, file))
    return prepare(identity_id, settings)


def owned_batch(identity_id, batch_id):
    vi = source_api()
    item = vi._library_item(identity_id)
    reg = DatasetRegistry(vi._paths()[1])
    try:
        manifest = batches.load_batch(reg, batch_id)
    except (OSError, ValueError):
        raise HTTPException(404, "Reference intake not found.") from None
    if manifest.get("source_identity_id") != identity_id and manifest["source_id"] not in item.dataset_source_ids:
        raise HTTPException(404, "Reference intake is not linked to this source.")
    return reg, manifest


@router.get("/library/{identity_id}/reference-intakes/{batch_id}")
def reference_status(identity_id: str, batch_id: str):
    reg, _ = owned_batch(identity_id, batch_id)
    return reference_intake.intake_status(reg, batch_id)


@router.post("/library/{identity_id}/reference-intakes/{batch_id}/resume", status_code=202)
def resume_reference(identity_id: str, batch_id: str):
    reg, _ = owned_batch(identity_id, batch_id)
    launch(reg, batch_id)
    return {"batch_id": batch_id, "phase": "running"}


@router.post("/library/{identity_id}/reference-intakes/{batch_id}/attach", status_code=202)
def attach_saved_intake(identity_id: str, batch_id: str):
    """Resolve only a mutable intake draft; never rewrite a registered source relationship."""
    from pathlib import Path
    from ideogen_pipeline.dataset_factory.registry import sha256_file
    from ideogen_pipeline.video_intelligence.intake import validate_source_url
    vi = source_api()
    item = vi._library_item(identity_id)
    reg = DatasetRegistry(vi._paths()[1])
    try:
        manifest = batches.load_batch(reg, batch_id)
    except (ValueError, OSError):
        raise HTTPException(404, "Saved intake not found.") from None
    if manifest.get("source_identity_id") not in {None, identity_id}:
        raise HTTPException(409, "This intake belongs to a different source.")
    original = next((s for s in reg.read("sources") if s["source_id"] == manifest["source_id"]), None)
    if original and original["source_id"] not in item.dataset_source_ids:
        raise HTTPException(409, "A registered source relationship cannot be reassigned.")
    media = next((Path(p) for p in item.local_media_refs if Path(p).is_file()), None)
    if media is None:
        raise HTTPException(409, "Download or upload the source before continuing this intake.")
    digest = sha256_file(media)
    if manifest.get("source_sha256") and manifest["source_sha256"] != digest:
        raise HTTPException(409, "Source media does not match the saved intake.")
    if manifest.get("source_url") and not manifest.get("source_sha256"):
        try:
            same = validate_source_url(manifest["source_url"])[0] == validate_source_url(item.normalized_url)[0]
        except (ValueError, TypeError):
            same = False
        if not same:
            raise HTTPException(409, "The saved source URL does not match. No source relationship was changed.")
    exact = next((s for s in reg.read("sources") if s["media"]["sha256"] == digest), None)
    if exact and exact["source_id"] not in item.dataset_source_ids:
        raise HTTPException(409, "Open the verified existing learning source to continue this intake.")
    lock = (reg.root / "batches" / batch_id / "analysis_status_v1.lock").open("a+")
    try:
        acquire_file_lock(lock, blocking=False)
    except BlockingIOError:
        lock.close()
        raise HTTPException(409, "Reference intake is already running.") from None
    try:
        if batches.load_batch(reg, batch_id) != manifest:
            raise HTTPException(409, "Intake changed during validation. Reload before attaching it.")
        manifest.update(source_identity_id=identity_id, source_media=str(media), source_sha256=digest,
                        source_id=exact["source_id"] if exact else manifest["source_id"])
        batches._save(batches._path(reg, batch_id), manifest)
    finally:
        lock.close()
    launch(reg, batch_id)
    return {"batch_id": batch_id, "phase": "running", "shorts": {}}
