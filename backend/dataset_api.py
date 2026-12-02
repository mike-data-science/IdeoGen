"""Narrow, read-mostly Dataset Explorer API. Registry rows remain append-only."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import threading
from urllib.parse import urlparse
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from ideogen_pipeline.atomic_files import replace_file
from ideogen_pipeline.dataset_factory.batches import (
    add_short, attach_source_media, build_batch, create_batch, list_batches, load_batch,
)
from ideogen_pipeline.dataset_factory.contracts import ArtifactRef, HumanLabel, HumanLabelRecord, Preference
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.file_locks import acquire_file_lock

router = APIRouter(prefix="/api/dataset", tags=["dataset"])
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "data/dataset_registry/ideogen_dataset"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
MAX_UPLOAD_BYTES = 12 * 1024**3


def registry() -> DatasetRegistry:
    return DatasetRegistry(os.environ.get("IDEOGEN_DATASET_REGISTRY", str(DEFAULT_ROOT)))


def dataset_job_dependencies(job_dir: str | Path) -> list[dict[str, str]]:
    """Return dataset artifacts whose registered local copy lives in a job.

    Dataset rows are intentionally independent from Projects, but imported media may
    still use a project file as its local cache. Project deletion must not silently
    remove those bytes.
    """
    reg = registry()
    referenced: set[str] = set()

    def collect(value: object) -> None:
        if isinstance(value, dict):
            for item in value.values(): collect(item)
        elif isinstance(value, list):
            for item in value: collect(item)
        elif isinstance(value, str) and value.startswith("artifact:sha256:"):
            referenced.add(value)

    for collection in ("sources", "shorts", "examples", "preferences", "human_edits",
                       "human_labels", "performance"):
        for row in reg.read(collection): collect(row)
    index = reg.root / "local_cache_index_v1.jsonl"
    if not index.is_file() or not referenced: return []
    root = Path(job_dir).resolve()
    dependencies: dict[str, dict[str, str]] = {}
    for line in index.read_text().splitlines():
        try: row = json.loads(line)
        except json.JSONDecodeError: continue
        if row.get("uri") not in referenced: continue
        path = Path(str(row.get("local_path", ""))).resolve()
        try: path.relative_to(root)
        except ValueError: continue
        dependencies[row["uri"]] = {"uri": row["uri"], "local_path": str(path)}
    return sorted(dependencies.values(), key=lambda item: item["uri"])


def find(rows: list[dict], key: str, value: str) -> dict:
    for row in rows:
        if row[key] == value:
            return row
    raise HTTPException(404, f"{key} not found")


def local_media(reg: DatasetRegistry, row: dict) -> Path | None:
    try:
        return reg.resolve_local_asset(ArtifactRef.from_dict(row["media"]))
    except (FileNotFoundError, ValueError):
        return None


def _opening_text(reg: DatasetRegistry, example: dict | None) -> str | None:
    if not example: return None
    ref = example.get("caption_dna", {}).get("timing_ref")
    if not ref: return None
    try:
        timeline = json.loads(reg.resolve_local_asset(ArtifactRef.from_dict(ref)).read_text())
        words = (timeline.get("tracks") or {}).get("captions") or []
        text = " ".join(str(w.get("text") or "") for w in (words[0].get("words") or [])[:9]).strip() if words else ""
        return text or None
    except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError, KeyError):
        return None


def _short_metadata(reg: DatasetRegistry, short_id: str) -> dict:
    for batch in list_batches(reg):
        for item in batch["shorts"]:
            if item["short_id"] == short_id:
                return item
    return {}


def _source_title(source: dict, manifest: dict | None = None) -> str:
    explicit = (manifest or {}).get("source_title") or source.get("provenance", {}).get("display_title")
    if explicit: return str(explicit)
    url = source.get("source_url")
    if url:
        host = urlparse(url).hostname
        if host: return f"Source from {host}"
    return "Existing source video"


def _stored_upload(reg: DatasetRegistry, batch_id: str, upload: UploadFile) -> Path:
    """Bounded streaming copy; browser filenames never become server paths."""
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in VIDEO_EXTENSIONS:
        raise HTTPException(400, "upload must be a supported video file")
    directory = reg.root / "uploads" / batch_id
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid4().hex}{suffix}"
    size = 0
    try:
        with path.open("xb") as output:
            while chunk := upload.file.read(4 * 1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "video exceeds the configured upload limit")
                output.write(chunk)
            output.flush(); os.fsync(output.fileno())
        if not size: raise HTTPException(400, "video file is empty")
        from ideogen_pipeline.reverse_edit.media import probe_media
        media = probe_media(path)
        if not media.get("has_video") or media.get("duration_ms", 0) <= 0:
            raise HTTPException(400, "uploaded file is not a readable video")
        return path
    except Exception:
        path.unlink(missing_ok=True)
        raise


class CollectionInput(BaseModel):
    collection_name: str = Field(min_length=1, max_length=160)
    source_title: str = Field(min_length=1, max_length=160)
    creator_name: str | None = Field(default=None, max_length=160)
    source_url: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=4000)
    existing_source_id: str | None = None


@router.post("/collections", status_code=201)
def create_collection(body: CollectionInput):
    reg = registry()
    if body.existing_source_id:
        find(reg.read("sources"), "source_id", body.existing_source_id)
    batch_id = f"collection_{uuid4().hex[:16]}"
    source_id = body.existing_source_id or f"source_{uuid4().hex[:16]}"
    try:
        manifest = create_batch(reg, batch_id=batch_id, source_id=source_id,
                                source_url=body.source_url or None, notes=body.notes,
                                collection_name=body.collection_name.strip(),
                                source_title=body.source_title.strip(),
                                creator={"name": body.creator_name.strip()} if body.creator_name else {},
                                allow_pending_source=True)
    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(400, str(error)) from error
    return {"batch_id": batch_id, "source_id": source_id, "status": manifest["status"]}


@router.post("/collections/{batch_id}/source-upload")
def upload_source(batch_id: str, file: UploadFile = File(...)):
    reg = registry()
    try: manifest = load_batch(reg, batch_id)
    except (FileNotFoundError, ValueError): raise HTTPException(404, "collection not found") from None
    if manifest.get("source_sha256"):
        raise HTTPException(409, "source media is already assigned")
    path = _stored_upload(reg, batch_id, file)
    try:
        updated = attach_source_media(reg, batch_id, path)
    except (FileNotFoundError, ValueError) as error:
        path.unlink(missing_ok=True)
        raise HTTPException(409, str(error)) from error
    return {"batch_id": batch_id, "source_sha256": updated["source_sha256"],
            "status": updated["status"], "bytes": path.stat().st_size}


@router.post("/collections/{batch_id}/shorts/bulk")
def upload_shorts(batch_id: str, items: str = Form(...), files: list[UploadFile] = File(default=[])):
    reg = registry()
    try: load_batch(reg, batch_id)
    except (FileNotFoundError, ValueError): raise HTTPException(404, "collection not found") from None
    try: metadata = json.loads(items)
    except json.JSONDecodeError: raise HTTPException(400, "invalid short metadata JSON") from None
    if not isinstance(metadata, list) or not 1 <= len(metadata) <= 200 or any(not isinstance(x, dict) for x in metadata):
        raise HTTPException(400, "items must be a nonempty list of at most 200 short records")
    indexes = [x.get("file_index") for x in metadata if x.get("file_index") is not None]
    if any(type(i) is not int or i < 0 or i >= len(files) for i in indexes) or len(set(indexes)) != len(indexes):
        raise HTTPException(400, "invalid or repeated file_index")
    if set(indexes) != set(range(len(files))):
        raise HTTPException(400, "every uploaded file must have exactly one metadata row")
    if any(x.get("file_index") is None and not x.get("url") for x in metadata):
        raise HTTPException(400, "each short needs local media or a future URL reference")
    results = []
    for item in metadata:
        path = None
        try:
            if item.get("file_index") is not None:
                path = _stored_upload(reg, batch_id, files[item["file_index"]])
            creator = item.get("creator") or {}
            if not isinstance(creator, dict): raise ValueError("creator must be an object")
            short_id = f"short_{uuid4().hex[:20]}"
            row = add_short(reg, batch_id=batch_id, short_id=short_id, media=path, url=item.get("url"),
                            origin=item.get("origin") or "unknown", platform=item.get("platform"),
                            views=item.get("views"), likes=item.get("likes"), comments=item.get("comments"),
                            shares=item.get("shares"), saves=item.get("saves"),
                            uploaded_at=item.get("uploaded_at"), creator=creator,
                            notes=item.get("notes"), title=item.get("title"),
                            origin_detail=item.get("origin_detail"))
            results.append({"short_id": short_id, "title": row.get("title"), "status": row["status"],
                            "bytes": path.stat().st_size if path else 0})
        except (HTTPException, ValueError, FileNotFoundError, OSError) as error:
            if path: path.unlink(missing_ok=True)
            results.append({"title": item.get("title"), "status": "failed", "error": str(error)})
    return {"batch_id": batch_id, "items": results,
            "accepted": sum(x["status"] != "failed" for x in results)}


def _status_path(reg: DatasetRegistry, batch_id: str) -> Path:
    # load_batch validates the identifier and existence before constructing a path.
    load_batch(reg, batch_id)
    return reg.root / "batches" / batch_id / "analysis_status_v1.json"


def _write_status(path: Path, value: dict) -> None:
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _read_status(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return json.loads(path.read_text())  # Existing Windows status files may use the local code page.


class BuildInput(BaseModel):
    generate_asr: bool = False
    vocal_isolation: bool = False
    local_visual: bool = False


@router.post("/batches/{batch_id}/build", status_code=202)
def start_build(batch_id: str, body: BuildInput):
    reg = registry()
    try: manifest = load_batch(reg, batch_id)
    except (FileNotFoundError, ValueError): raise HTTPException(404, "collection not found") from None
    if not manifest.get("source_sha256"):
        raise HTTPException(400, "upload the source video before analysis")
    if not any(item.get("media") for item in manifest["shorts"]):
        raise HTTPException(400, "add at least one local short video before analysis")
    status_path = _status_path(reg, batch_id)
    lock_file = status_path.with_suffix(".lock")
    lock = lock_file.open("a+")
    try:
        acquire_file_lock(lock, blocking=False)
    except BlockingIOError:
        lock.close()
        raise HTTPException(409, "collection analysis is already running") from None
    except OSError:
        lock.close()
        raise
    status = {"schema_version": "dataset_batch_analysis_status_v1", "batch_id": batch_id,
              "phase": "running", "stage": "queued", "started_at": datetime.now(timezone.utc).isoformat(),
              "updated_at": datetime.now(timezone.utc).isoformat(),
              "shorts": {item["short_id"]: {"stage": "queued", "status": "queued"} for item in manifest["shorts"]}}
    def worker() -> None:
        def progress(event: dict) -> None:
            status["stage"] = event["stage"]
            if event.get("short_id"):
                status["shorts"][event["short_id"]] = {key: value for key, value in event.items() if key != "short_id"}
            status["updated_at"] = datetime.now(timezone.utc).isoformat()
            _write_status(status_path, status)
        try:
            summary = build_batch(reg, batch_id, generate_asr=body.generate_asr,
                                  vocal_isolation=body.vocal_isolation, local_visual=body.local_visual,
                                  progress=progress)
            status.update(phase="finished", stage="finished", summary=summary)
        except Exception as error:
            status.update(phase="failed", stage="failed", error=str(error))
        finally:
            status["updated_at"] = datetime.now(timezone.utc).isoformat()
            try:
                _write_status(status_path, status)
            finally:
                lock.close()

    try:
        _write_status(status_path, status)
        threading.Thread(target=worker, name=f"dataset-build-{batch_id}", daemon=True).start()
    except Exception:
        lock.close()
        raise
    return {"batch_id": batch_id, "phase": "running", "status_url": f"/api/dataset/batches/{batch_id}/status"}


@router.get("/batches/{batch_id}/status")
def build_status(batch_id: str):
    reg = registry()
    if batch_id.startswith("existing_"):
        source = find(reg.read("sources"), "source_id", batch_id[len("existing_"):])
        manifest = _virtual_batch(reg, source)
        return {"schema_version": "dataset_batch_analysis_status_v1", "batch_id": batch_id,
                "phase": "finished", "stage": "imported", "shorts": {
                    item["short_id"]: {"stage": item["status"], "status": item["status"]}
                    for item in manifest["shorts"]}}
    try: path = _status_path(reg, batch_id)
    except (FileNotFoundError, ValueError): raise HTTPException(404, "collection not found") from None
    if path.is_file():
        status = _read_status(path)
        if status.get("phase") == "running":
            with path.with_suffix(".lock").open("a+") as lock:
                try:
                    acquire_file_lock(lock, blocking=False)
                except BlockingIOError:
                    return status
                # The worker may have written its final status since our first read.
                status = _read_status(path)
                if status.get("phase") == "running":
                    status.update(phase="interrupted", stage="interrupted",
                                  error="Analysis stopped before completion; restart the collection analysis.")
        return status
    manifest = load_batch(reg, batch_id)
    summary_path = path.parent / "batch_summary.json"
    if manifest["status"] in {"built", "partial"} and summary_path.is_file():
        return {"schema_version": "dataset_batch_analysis_status_v1", "batch_id": batch_id,
                "phase": "finished", "stage": "finished", "summary": json.loads(summary_path.read_text()),
                "shorts": {item["short_id"]: {"stage": item["status"], "status": item["status"]}
                           for item in manifest["shorts"]}}
    return {"schema_version": "dataset_batch_analysis_status_v1", "batch_id": batch_id,
            "phase": "not_started", "stage": "not_started",
            "shorts": {item["short_id"]: {"stage": item["status"], "status": item["status"]} for item in manifest["shorts"]}}


@router.get("/review-queue")
def review_queue():
    reg = registry()
    rows = [_short_view(reg, short) for short in reg.read("shorts")]
    order = {"needs_fix": 0, "unreviewed": 1, "approved": 2, "rejected": 3}
    return {"shorts": sorted(rows, key=lambda x: (order.get(x["review_status"], 4), -float(x["duration_s"]))) }


def _backup_enabled() -> bool:
    from ideogen_pipeline.dataset_factory.object_store import azure_configuration
    settings = azure_configuration()
    return bool(settings['allow_ui'] and (settings['account'] and settings['container'] or settings['local_export_root']))


@router.get("/backup/status")
def backup_status():
    from ideogen_pipeline.dataset_factory.backup_v2 import BackupService
    return BackupService().projection()


class BackupRequest(BaseModel):
    action: Literal['prepare', 'upload'] = 'prepare'
    backend: Literal['azure', 'local'] = 'azure'
    backup_id: str | None = None


@router.post("/backup", status_code=202)
def start_backup(request: BackupRequest | None = None):
    """Same entry point; preparation never authorizes a large upload."""
    if not _backup_enabled():
        raise HTTPException(403, "An operator must enable and configure backup storage")
    from ideogen_pipeline.dataset_factory.backup_v2 import BackupService
    service = BackupService(); request = request or BackupRequest()
    try:
        if request.action == 'upload':
            if not request.backup_id: raise ValueError('Backup ID required')
            run = service.load(request.backup_id)
            if not run.get('requires_upload_approval') or run.get('fatal_count'): raise ValueError('Backup is not ready for upload')
            service.save(run, requires_upload_approval=False)
            service.launch(run, upload=True)
        else:
            run = service.new(request.backend); service.launch(run)
    except (ValueError, FileNotFoundError): raise HTTPException(400, 'Backup request is invalid or not ready') from None
    except RuntimeError: raise HTTPException(409, 'Another backup is active') from None
    return {'backup_id': run['backup_id'], 'phase': 'running', 'status_url': '/api/dataset/backup/status'}


@router.get('/backup/connection')
def backup_connection():
    from ideogen_pipeline.dataset_factory.backup_v2 import BackupService
    return BackupService().connection()


@router.post('/backup/verify', status_code=202)
def verify_backup_restore():
    if not _backup_enabled(): raise HTTPException(403, 'Backup operations are not enabled')
    from ideogen_pipeline.dataset_factory.backup_v2 import BackupService
    service = BackupService()
    source = next((r for r in service.history() if r['status'] == 'VERIFIED'), None)
    if source is None: raise HTTPException(409, 'No verified backup is available')
    try:
        run = service.new(source['backend'], source['manifest_path'])
        service.save(run, **{k: source[k] for k in ('manifest_path','snapshot_id','manifest_sha256','source_git_state','object_count','total_bytes','remote_verification','azure_account_ref','container_ref')})
        service.launch(run, verify_only=True)
    except RuntimeError: raise HTTPException(409, 'Another backup is active') from None
    return {'backup_id':run['backup_id'],'phase':'running'}


def _virtual_batch(reg: DatasetRegistry, source: dict) -> dict:
    shorts = [s for s in reg.read("shorts") if s["source_id"] == source["source_id"]]
    return {"schema_version": "dataset_batch_view_v1", "batch_id": f"existing_{source['source_id']}",
            "source_id": source["source_id"], "source_media": None, "shorts": [
                {"short_id": s["short_id"], "origin": s["origin"], "platform": s["platform"],
                 "performance": {}, "status": s["analysis_status"]} for s in shorts],
            "created_at": source["created_at"], "status": "existing_collection",
            "collection_name": _source_title(source), "source_title": _source_title(source),
            "extraction_version": "existing_registry", "virtual": True}


def _batches(reg: DatasetRegistry) -> list[dict]:
    actual = list_batches(reg)
    covered = {row["source_id"] for row in actual}
    return sorted(actual + [_virtual_batch(reg, s) for s in reg.read("sources")
                            if s["source_id"] not in covered], key=lambda row: row["created_at"], reverse=True)


def _short_view(reg: DatasetRegistry, short: dict) -> dict:
    examples = [e for e in reg.read("examples") if e["short_id"] == short["short_id"]]
    labels = [l for l in reg.read("human_labels") if l["short_id"] == short["short_id"]]
    performance = [p for p in reg.read("performance") if p["short_id"] == short["short_id"]]
    example = examples[-1] if examples else None
    metadata = _short_metadata(reg, short["short_id"])
    opening = _opening_text(reg, example)
    display_title = metadata.get("title") or short.get("provenance", {}).get("display_title") or opening
    if not display_title:
        display_title = f"{short['origin'].title()} short · {short['duration_s']:.1f}s"
    return {**short, "origin_detail": metadata.get("origin_detail"),
            "media_url": f"/api/dataset/media/{short['media']['sha256']}" if local_media(reg, short) else None,
            "thumbnail_url": f"/api/dataset/media/{short['media']['sha256']}/thumbnail" if local_media(reg, short) else None,
            "example_id": example["example_id"] if example else None,
            "story_id": example.get("story_id") if example else None,
            "alignment_status": example["source_alignment"]["status"] if example else "unavailable",
            "alignment_confidence": (example["confidence"].get("source_mapping") if example["confidence"].get("source_mapping") is not None
                                     else max((s["confidence"] for s in example["source_alignment"]["aligned_spans"]
                                               if s["decision"] != "UNKNOWN" and s["confidence"] is not None), default=None)) if example else None,
            "hook_type": example["story_dna"].get("opening_type") if example else None,
            "display_title": display_title, "opening_text": opening,
            "story_roles": list(example["story_dna"].get("roles", {})) if example else [],
            "review_status": labels[-1]["label"]["status"] if labels else
                (example["human_labels"][-1]["status"] if example and example["human_labels"] else "unreviewed"),
            "performance": performance[-1] if performance else None}


@router.get("/home")
def home():
    reg = registry()
    sources, shorts, examples, labels = (reg.read("sources"), reg.read("shorts"),
                                         reg.read("examples"), reg.read("human_labels"))
    analyzed = {row["short_id"]: row for row in examples}
    latest_labels = {row["short_id"]: row["label"]["status"] for row in labels}
    for example in examples:
        if example["short_id"] not in latest_labels and example.get("human_labels"):
            latest_labels[example["short_id"]] = example["human_labels"][-1]["status"]
    manifest_path = reg.root / "manifest_v1.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    snapshot_id = manifest.get("backup_snapshot_id")
    backup_path = reg.root / "backups" / snapshot_id / "manifest.json" if snapshot_id else None
    backup = json.loads(backup_path.read_text()) if backup_path and backup_path.is_file() else {}
    return {"summary": reg.summary(), "sources": [{"source_id": s["source_id"],
            "display_title": _source_title(s), "duration_s": s["duration_s"],
            "media_available": local_media(reg, s) is not None} for s in sources],
            "workflow": {"unanalyzed": sum(s["short_id"] not in analyzed for s in shorts),
                         "pending_review": sum(latest_labels.get(s["short_id"], "unreviewed") == "unreviewed" for s in shorts),
                         "needs_fix": sum(v == "needs_fix" for v in latest_labels.values()),
                         "unresolved_alignment": sum(e["source_alignment"]["status"] not in {"aligned", "known_generation"}
                                                     for e in examples)},
            "batches": [{"batch_id": b["batch_id"], "source_id": b["source_id"],
            "short_count": len(b["shorts"]), "status": b["status"], "created_at": b["created_at"],
            "collection_name": b.get("collection_name") or _source_title(next((s for s in sources if s["source_id"] == b["source_id"]), {})),
            "virtual": b.get("virtual", False)} for b in _batches(reg)],
            "backup": {"snapshot_id": snapshot_id, "status": manifest.get("media_backup_status", "unknown"),
                       "snapshot_created_at": backup.get("created_at"), "verified_at": manifest.get("backup_verified_at"),
                       "can_create": _backup_enabled()}}


@router.get("/batches")
def batches():
    return {"batches": _batches(registry())}


@router.get("/batches/{batch_id}")
def batch(batch_id: str):
    reg = registry()
    if batch_id.startswith("existing_"):
        source = find(reg.read("sources"), "source_id", batch_id[len("existing_"):])
        manifest = _virtual_batch(reg, source)
    else:
        try:
            manifest = load_batch(reg, batch_id)
        except (FileNotFoundError, ValueError):
            raise HTTPException(404, "batch not found") from None
    source = next((row for row in reg.read("sources") if row["source_id"] == manifest["source_id"]), None)
    shorts = {s["short_id"]: s for s in reg.read("shorts")}
    items = []
    for item in manifest["shorts"]:
        row = shorts.get(item["short_id"])
        items.append({**item, **(_short_view(reg, row) if row else {"media_url": None,
                      "alignment_status": "unavailable", "review_status": "unreviewed"})})
    source_view = ({**source, "media_url": f"/api/dataset/media/{source['media']['sha256']}"
                    if local_media(reg, source) else None,
                    "display_title": _source_title(source, manifest)} if source else
                   {"source_id": manifest["source_id"], "duration_s": 0, "media_url": None,
                    "source_url": manifest.get("source_url"), "analysis_status": "pending",
                    "display_title": manifest.get("source_title") or "Source awaiting upload"})
    return {"manifest": manifest, "source": source_view,
            "shorts": items}


@router.get("/sources/{source_id}")
def source(source_id: str):
    reg = registry(); row = find(reg.read("sources"), "source_id", source_id)
    return {**row, "display_title": _source_title(row),
            "media_url": f"/api/dataset/media/{row['media']['sha256']}" if local_media(reg, row) else None}


@router.get("/shorts/{short_id}")
def short(short_id: str):
    reg = registry(); return _short_view(reg, find(reg.read("shorts"), "short_id", short_id))


@router.get("/examples/{example_id}")
def example(example_id: str):
    reg = registry(); return find(reg.read("examples"), "example_id", example_id)


@router.get("/shorts/{short_id}/alignment")
def alignment(short_id: str):
    reg = registry(); find(reg.read("shorts"), "short_id", short_id)
    examples = [e for e in reg.read("examples") if e["short_id"] == short_id]
    return examples[-1]["source_alignment"] if examples else {"status": "unavailable", "aligned_spans": [], "gaps": [], "abstentions": ["analysis_not_available"]}


@router.get("/shorts/{short_id}/dna")
def dna(short_id: str):
    reg = registry(); find(reg.read("shorts"), "short_id", short_id)
    examples = [e for e in reg.read("examples") if e["short_id"] == short_id]
    if not examples:
        return {"status": "unavailable", "story_dna": None, "edit_dna": [], "visual_dna": None,
                "audio_dna": None, "caption_dna": None, "multimodal_events": []}
    example = examples[-1]
    result = {key: example[key] for key in ("story_dna", "edit_dna", "visual_dna", "audio_dna",
                                             "caption_dna", "multimodal_events")}
    result["story_units"] = []
    result["story_beats"] = []
    result["source_transcript_snippets"] = []
    source = find(reg.read("sources"), "source_id", example["source_id"])
    asr_ref = source.get("artifact_refs", {}).get("asr")
    if asr_ref:
        try:
            document = json.loads(reg.resolve_local_asset(ArtifactRef.from_dict(asr_ref)).read_text())
            segments = document.get("data", document).get("segments", [])
            spans = example["source_alignment"].get("aligned_spans", [])
            for span in spans:
                source_range = span.get("source_s")
                if not source_range or span.get("decision") == "UNKNOWN":
                    continue
                matched = [segment.get("text", "").strip() for segment in segments
                           if segment.get("start", float("inf")) < source_range[1]
                           and segment.get("end", -1) > source_range[0]]
                result["source_transcript_snippets"].append({"source_s": source_range,
                                                               "text": " ".join(matched)[:240]})
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError, TypeError):
            pass
    ref = source.get("artifact_refs", {}).get("semantic_timeline")
    if ref:
        try:
            document = json.loads(reg.resolve_local_asset(ArtifactRef.from_dict(ref)).read_text())
            units = document.get("data", document).get("story_semantics", {}).get("semantic_units", [])
            selected = set(example["story_dna"].get("semantic_unit_ids", []))
            result["story_units"] = [unit for unit in units if unit.get("semantic_unit_id") in selected]
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError):
            pass
    reverse_uri = example.get("provenance", {}).get("artifact_refs", {}).get("reverse_edit")
    if isinstance(reverse_uri, str) and reverse_uri.startswith("artifact:sha256:"):
        digest = reverse_uri.rsplit(":", 1)[-1]
        try:
            document = json.loads(reg.resolve_local_asset(ArtifactRef(reverse_uri, digest, "reverse_edit")).read_text())
            result["story_beats"] = [{"role": role, **beat} for role, beats in (document.get("story") or {}).items()
                                     if isinstance(beats, list) for beat in beats if isinstance(beat, dict)]
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError):
            pass
    return result


def _asset(reg: DatasetRegistry, digest: str) -> Path:
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise HTTPException(400, "invalid artifact hash")
    known = {row["media"]["sha256"] for collection in ("sources", "shorts") for row in reg.read(collection)}
    if digest not in known: raise HTTPException(404, "artifact not found")
    try:
        return reg.resolve_local_asset(ArtifactRef(f"artifact:sha256:{digest}", digest, "media"))
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "media unavailable locally") from None


def _video_media_type(path: Path) -> str:
    """Identify common browser video containers even for hash-only restore names."""
    try:
        with path.open("rb") as stream:
            header = stream.read(16)
    except OSError:
        return "application/octet-stream"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if header.startswith(b"RIFF") and header[8:12] == b"AVI ":
        return "video/x-msvideo"
    return "application/octet-stream"


@router.get("/media/{digest}")
def media(digest: str):
    path = _asset(registry(), digest)
    return FileResponse(path, media_type=_video_media_type(path))


@router.get("/media/{digest}/thumbnail")
def thumbnail(digest: str):
    path = _asset(registry(), digest)
    try:
        output = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "0.5", "-i", str(path),
                                 "-frames:v", "1", "-vf", "scale=320:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"],
                                capture_output=True, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(404, "thumbnail unavailable") from None
    if not output.stdout: raise HTTPException(404, "thumbnail unavailable")
    return Response(output.stdout, media_type="image/jpeg")


@router.get("/media/{digest}/frame")
def frame(digest: str, at_s: float = Query(ge=0, le=86400)):
    reg = registry()
    row = next((item for kind in ("shorts", "sources") for item in reg.read(kind)
                if item["media"]["sha256"] == digest), None)
    if row is None: raise HTTPException(404, "media not found")
    if at_s > row["duration_s"]: raise HTTPException(400, "frame time exceeds media duration")
    path = _asset(reg, digest)
    try:
        output = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{at_s:.3f}",
                                 "-i", str(path), "-frames:v", "1", "-vf", "scale=480:-2",
                                 "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"],
                                capture_output=True, timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(404, "frame unavailable") from None
    if not output.stdout: raise HTTPException(404, "frame unavailable")
    return Response(output.stdout, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


class ReviewInput(BaseModel):
    short_id: str
    status: str
    reason_tags: list[str] = Field(default_factory=list)
    issues: list[dict] = Field(default_factory=list)
    note: str | None = None


@router.post("/reviews")
def review(body: ReviewInput):
    reg = registry()
    label = HumanLabel(body.status, body.reason_tags, body.issues, None,
                       datetime.now(timezone.utc).isoformat(), body.note)
    record = HumanLabelRecord("human_label_record_v1", f"label_{uuid4().hex}", body.short_id, label)
    try: reg.append("human_labels", record)
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    return record.to_dict()


class PreferenceInput(BaseModel):
    short_a_id: str
    short_b_id: str
    outcome: str
    reason_tags: list[str] = Field(default_factory=list)


@router.post("/preferences")
def preference(body: PreferenceInput):
    reg = registry()
    try:
        short_a = find(reg.read("shorts"), "short_id", body.short_a_id)
        short_b = find(reg.read("shorts"), "short_id", body.short_b_id)
        if short_a["source_id"] != short_b["source_id"]:
            raise ValueError("comparison shorts must share a source")
        stories = {row["short_id"]: row.get("story_id") for row in reg.read("examples")}
        if stories.get(body.short_a_id) and stories.get(body.short_b_id) and stories[body.short_a_id] != stories[body.short_b_id]:
            raise ValueError("comparison shorts have different known stories")
        record = Preference("preference_v1", f"preference_{uuid4().hex}", body.short_a_id,
                            body.short_b_id, body.outcome, body.reason_tags, [],
                            datetime.now(timezone.utc).isoformat(), {"source": "dataset_explorer_human"})
        reg.append("preferences", record)
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    return record.to_dict()
