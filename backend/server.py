"""Ideogen web backend.

FastAPI server that:
 - exposes video intelligence, studio generation, and dataset factory APIs
 - streams pipeline progress over WebSocket
 - serves rendered clip files at /media/
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException, Request, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

if __package__:
    from .path_safety import MEDIA_TYPES, file_within, is_public_media_path, is_relative_file_path, public_media_url
    from .clip_render_jobs import ClipRenderJobs
else:
    from path_safety import MEDIA_TYPES, file_within, is_public_media_path, is_relative_file_path, public_media_url
    from clip_render_jobs import ClipRenderJobs

_clip_render_jobs = ClipRenderJobs.from_environment()

# ---- resolve the pipeline package ------------------------------------------
# The pipeline lives at ../pipeline relative to this file. Add it to sys.path
# so we can import it directly (same as the Tauri shell did via `uv run`).
BACKEND_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = BACKEND_DIR.parent / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

# ---- hotfix: speechbrain lazy module inspector crash -----------------------
# When tools like uvicorn watchfiles or sklearn threadpoolctl scan sys.modules,
# they check hasattr(module, '__file__'). SpeechBrain's k2_fsa LazyModule
# intercepts this, fails to load k2, and throws an ImportError that crashes
# the pipeline. We patch it to correctly raise AttributeError for '__file__'.
try:
    import speechbrain.utils.importutils
    _orig_getattr = speechbrain.utils.importutils.LazyModule.__getattr__
    def _safe_getattr(self, item):
        if item == "__file__":
            raise AttributeError()
        return _orig_getattr(self, item)
    speechbrain.utils.importutils.LazyModule.__getattr__ = _safe_getattr
except ImportError:
    pass

from ideogen_pipeline import config  # noqa: E402
from ideogen_pipeline.artifact_paths import project_artifact, relocate_render_outputs, source_artifact  # noqa: E402
from ideogen_pipeline.edits.media_api import register_clip_overlay_route  # noqa: E402
# Force reload to pick up ytdlp.py changes
from ideogen_pipeline.jobs import queue  # noqa: E402
from ideogen_pipeline import creator_sources, generation_config, research_queue  # noqa: E402
try:  # Supports both `uvicorn backend.server:app` and running inside backend/.
    from backend.analyzer_views import analyzer_detail, analyzer_summary, source_video_dna  # noqa: E402
except ModuleNotFoundError:  # pragma: no cover - deployment entrypoint variant
    from analyzer_views import analyzer_detail, analyzer_summary, source_video_dna  # type: ignore[no-redef]  # noqa: E402

# ---- app setup -------------------------------------------------------------
app = FastAPI(title="Ideogen", version="0.1.0")
if __package__:
    from backend.campaign_discovery_api import router as campaign_discovery_router
else:
    from campaign_discovery_api import router as campaign_discovery_router
app.include_router(campaign_discovery_router)
if __package__:
    from backend.editorial_context_api import router as editorial_context_router
else:
    from editorial_context_api import router as editorial_context_router
app.include_router(editorial_context_router)
try:
    from backend.dataset_api import dataset_job_dependencies, router as dataset_router
except ModuleNotFoundError:  # deployment entrypoint variant
    from dataset_api import dataset_job_dependencies, router as dataset_router
app.include_router(dataset_router)
try:
    from backend.video_intelligence_api import router as video_intelligence_router
except ModuleNotFoundError:  # deployment entrypoint variant
    from video_intelligence_api import router as video_intelligence_router
app.include_router(video_intelligence_router)
if __package__:
    from backend.video_intelligence_collections_api import router as collection_router
else:
    from video_intelligence_collections_api import router as collection_router
app.include_router(collection_router)
if __package__:
    from backend.regional_ground_truth_api import router as ground_truth_router
else:
    from regional_ground_truth_api import router as ground_truth_router
app.include_router(ground_truth_router)
if __package__:
    from backend.graphic_boundary_truth_api import router as graphic_truth_router
else:
    from graphic_boundary_truth_api import router as graphic_truth_router
app.include_router(graphic_truth_router)
if __package__:
    from backend.visual_retrieval_benchmark_api import router as retrieval_foundation_router
else:
    from visual_retrieval_benchmark_api import router as retrieval_foundation_router
app.include_router(retrieval_foundation_router)
if __package__:
    from backend.system_lab_sandbox_api import router as sandbox_router
else:
    from system_lab_sandbox_api import router as sandbox_router
app.include_router(sandbox_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def _requires_laptop_download(source: str = "") -> bool:
    """Direct in-VM download is enabled for all sources."""
    return False


# ---- WebSocket hub for pipeline events ------------------------------------
_ws_clients: set[WebSocket] = set()
_ws_lock = threading.Lock()


async def _broadcast(payload: dict) -> None:
    """Send a JSON event to every connected WebSocket client."""
    data = json.dumps(payload)
    with _ws_lock:
        clients = list(_ws_clients)
    for ws in clients:
        try:
            await ws.send_text(data)
        except Exception:
            with _ws_lock:
                _ws_clients.discard(ws)


def _broadcast_sync(payload: dict) -> None:
    """Thread-safe broadcast from a non-async context (pipeline threads)."""
    data = json.dumps(payload)
    with _ws_lock:
        clients = list(_ws_clients)
    for ws in clients:
        try:
            asyncio.run_coroutine_threadsafe(ws.send_text(data), _loop)
        except Exception:
            with _ws_lock:
                _ws_clients.discard(ws)


_loop: asyncio.AbstractEventLoop  # set in startup


def recover_interrupted_clipping_jobs() -> None:
    """Mark any clipping jobs interrupted by a crash/reboot as failed so they don't appear stuck forever."""
    with queue._connect() as conn:
        rows = conn.execute("SELECT id FROM jobs WHERE status = 'running'").fetchall()
        for row in rows:
            job_id = row["id"]
            conn.execute(
                "UPDATE jobs SET status = 'failed', error = 'Interrupted: server rebooted during execution. Click Resume to continue.' WHERE id = ?",
                (job_id,),
            )
            conn.execute(
                "UPDATE stage_runs SET status = 'failed', finished_at = ?, error = 'Interrupted: server rebooted during execution' WHERE job_id = ? AND status = 'running'",
                (time.time(), job_id),
            )


@app.on_event("startup")
async def _capture_loop() -> None:
    global _loop
    _loop = asyncio.get_running_loop()
    recover_interrupted_clipping_jobs()
    research_queue.recover_interrupted_analyses()
    _start_next_research_analysis()
    if __package__:
        from backend.video_intelligence_collections_api import recover_collections
    else:
        from video_intelligence_collections_api import recover_collections
    recover_collections()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    with _ws_lock:
        _ws_clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive; we don't need client msgs
    except WebSocketDisconnect:
        pass
    finally:
        with _ws_lock:
            _ws_clients.discard(ws)


# ---- helpers ---------------------------------------------------------------
def _is_generic_title(value: str | None) -> bool:
    if value is None:
        return True
    s = str(value).strip()
    if not s:
        return True
    lowered = s.lower()
    if lowered in {"media", "video", "clip"}:
        return True
    if lowered.startswith("http://") or lowered.startswith("https://"):
        return True
    return False


def _title_from_info_json(job_dir: Path) -> str | None:
    candidates: list[str] = []
    for path in sorted(job_dir.glob("*.info.json")):
        try:
            payload = json.loads(path.read_text(errors="replace"))
        except Exception:
            continue
        for key in ("title", "fulltitle", "id"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                candidates.append(val.strip())
        if not candidates:
            for key in ("_type",):
                val = payload.get(key)
                if isinstance(val, str) and val.strip():
                    candidates.append(val.strip())
    for candidate in candidates:
        if not _is_generic_title(candidate):
            return candidate
    return None


def _resolve_job_title(job: queue.Job) -> str | None:
    if job.title and not _is_generic_title(job.title):
        return job.title
    try:
        title = _title_from_info_json(job.dir)
        if title:
            return title
    except Exception:
        pass
    if job.source and job.source.startswith(("http://", "https://")):
        try:
            from ideogen_pipeline.ingest import ytdlp
            meta = ytdlp.fetch_meta(job.source, lambda *_: None)
            if meta.title and not _is_generic_title(meta.title):
                return meta.title
        except Exception:
            pass
    if job.source:
        source_title = Path(job.source).stem
        if source_title and not _is_generic_title(source_title):
            return source_title
    return None


def _home() -> Path:
    return config.home_dir()


def _stages():
    """Normal clipping plan; delegated to shared ideogen_pipeline.stages factory."""
    from ideogen_pipeline.stages import build_clipping_stages

    return build_clipping_stages(include_post_render_analysis=True)


def _research_stages():
    """Whole-source Video DNA plan; delegated to shared ideogen_pipeline.stages factory."""
    from ideogen_pipeline.stages import build_research_stages

    return build_research_stages()


def _stages_for_job(job: queue.Job):
    return _research_stages() if job.job_mode == "research" else _stages()


def _read_stage(job_dir: Path, name: str):
    """Read a checkpoint file and return its data section, or None."""
    path = job_dir / f"{name}.json"
    if not path.exists():
        return None
    try:
        envelope = json.loads(path.read_bytes())
        if not isinstance(envelope, dict):
            return None
        data=envelope.get("data")
        return relocate_render_outputs(job_dir,data) if name=='render' else data
    except (ValueError, OSError):
        return None


def _source_media_url(job_dir: Path, saved_path: object) -> str | None:
    home = _home()
    return public_media_url(home, source_artifact(job_dir, saved_path, external_root=home))


# ---- API endpoints ---------------------------------------------------------

# -- Setup & Settings --

@app.get("/api/setup")
def get_setup():
    secrets = _home() / "secrets.json"
    has_key = False
    if secrets.exists():
        try:
            data = json.loads(secrets.read_text(errors="replace"))
            has_key = bool(data.get("gemini_api_key", "").strip())
        except Exception:
            pass
    onboarded = (_home() / "onboarded").exists()
    return {"has_gemini_key": has_key, "onboarded": onboarded}


@app.post("/api/setup/onboard")
def mark_onboarded():
    config.ensure_home()
    (_home() / "onboarded").write_text("1")
    return {"ok": True}


@app.post("/api/settings/gemini-key")
async def save_gemini_key(body: dict):
    key = body.get("key", "").strip()
    if not key:
        raise HTTPException(400, "key is required")
    config.ensure_home()
    path = _home() / "secrets.json"
    current = {}
    if path.exists():
        try:
            current = json.loads(path.read_text(errors="replace"))
        except Exception:
            pass
    current["gemini_api_key"] = key
    path.write_text(json.dumps(current, indent=2))
    return True


@app.post("/api/settings/pexels-key")
async def save_pexels_key(body: dict):
    key = body.get("key", "").strip()
    if not key:
        raise HTTPException(400, "key is required")
    config.ensure_home()
    path = _home() / "secrets.json"
    current = {}
    if path.exists():
        try:
            current = json.loads(path.read_text(errors="replace"))
        except Exception:
            pass
    current["pexels_api_key"] = key
    path.write_text(json.dumps(current, indent=2))
    return True


@app.get("/api/ollama/status")
def check_ollama():
    import subprocess
    try:
        out = subprocess.run(
            ["curl", "-s", "-m", "3", "http://localhost:11434/api/tags"],
            capture_output=True, timeout=5,
        )
        if out.returncode != 0:
            return {"running": False, "models": []}
        data = json.loads(out.stdout)
        models = [m["name"] for m in data.get("models", [])]
        return {"running": True, "models": models}
    except Exception:
        return {"running": False, "models": []}


# -- Jobs --

@app.get("/api/jobs")
def list_jobs():
    try:
        from backend.studio_jobs import duplicate_groups, list_project_jobs
    except ModuleNotFoundError:
        # Supports the existing direct `server:app` launch from backend/.
        from studio_jobs import duplicate_groups, list_project_jobs

    # One local database read; no network metadata lookups or per-job migrations.
    with queue._connect() as conn:
        jobs = [queue._row_to_job(row) for row in conn.execute("SELECT * FROM jobs").fetchall()]
        stage_runs_by_job = {}
        for row in conn.execute(
            "SELECT job_id, stage, status, started_at FROM stage_runs ORDER BY started_at DESC"
        ).fetchall():
            stage_runs_by_job.setdefault(row["job_id"], []).append(dict(row))
        titles = {}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='campaign_videos'").fetchone():
            titles = {
                row["job_id"]: row["title"] for row in conn.execute(
                    "SELECT job_id, title FROM campaign_videos WHERE job_id IS NOT NULL AND title IS NOT NULL ORDER BY added_at"
                ).fetchall()
            }
    summaries = list_project_jobs(jobs, titles, stage_runs_by_job)
    jobs_by_id = {job.id: job for job in jobs}
    duplicate_info = duplicate_groups(jobs, {summary["id"]: summary for summary in summaries})

    for summary in summaries:
        job = jobs_by_id.get(summary["id"])
        if not job:
            continue
        if duplicate := duplicate_info.get(job.id):
            summary["duplicate"] = duplicate
        media_candidates = [job.dir / "media.info.json", *job.dir.glob("media*.info.json"), job.dir / "media.json"]
        media_path = next((path for path in media_candidates if path.exists()), None)
        ingest_title = None
        try:
            ingest = json.loads((job.dir / "ingest.json").read_text(errors="replace"))
            ingest_title = (ingest.get("data", ingest) or {}).get("title")
        except (OSError, ValueError, TypeError):
            pass
        if media_path is None:
            if ingest_title:
                summary["title"] = ingest_title
            continue
        try:
            media = json.loads(media_path.read_text(errors="replace"))
            media = media.get("data", media)
            # Downloader metadata has changed names over time, so accept the
            # common variants without making old jobs lose their card details.
            summary["title"] = media.get("fulltitle") or media.get("title") or ingest_title or summary.get("title")
            summary["views"] = media.get("view_count", media.get("views", media.get("viewCount")))
            thumbnails = media.get("thumbnails") or []
            thumbnail = media.get("thumbnail_path") or media.get("thumbnail_file") or media.get("thumbnail") or media.get("thumbnail_url")
            if not thumbnail and isinstance(thumbnails, list):
                # yt-dlp stores several remote image variants here. Prefer
                # the final (normally largest) URL when no local image exists.
                for candidate in reversed(thumbnails):
                    if isinstance(candidate, dict) and candidate.get("url"):
                        thumbnail = candidate["url"]
                        break
            if thumbnail and not summary.get("thumbnail_url"):
                thumbnail_path = Path(str(thumbnail).replace("\\", "/"))
                resolved_thumbnail = thumbnail_path if thumbnail_path.is_file() else job.dir / thumbnail_path.name
                if resolved_thumbnail.is_file():
                    try:
                        summary["thumbnail_url"] = "/media/" + resolved_thumbnail.relative_to(config.home_dir()).as_posix()
                    except ValueError:
                        summary["thumbnail_url"] = str(resolved_thumbnail)
                else:
                    summary["thumbnail_url"] = str(thumbnail)
        except (OSError, ValueError, TypeError):
            continue
    return summaries


@app.get("/api/jobs/{job_id}/thumbnail")
def project_source_thumbnail(job_id: str):
    """Cache a frame from an uploaded source when a project has no supplied thumbnail."""
    import subprocess

    job = queue.get_job(job_id)
    if not job or getattr(job, "job_mode", "clipping") == "research":
        raise HTTPException(404, "thumbnail unavailable")
    poster = job.dir / "source-poster.jpg"
    if poster.is_symlink():
        raise HTTPException(404, "thumbnail unavailable")
    if not poster.is_file():
        ingest = _read_stage(job.dir, "ingest") or {}
        media_path = ingest.get("media_path") if isinstance(ingest, dict) else None
        if not isinstance(media_path, str):
            raise HTTPException(404, "thumbnail unavailable")
        home = _home().resolve()
        source = source_artifact(job.dir, media_path, external_root=home)
        if (source is None or not source.is_relative_to(home)
                or source.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm"}):
            raise HTTPException(404, "thumbnail unavailable")
        temporary = job.dir / f"source-poster.{threading.get_ident()}.tmp.jpg"
        try:
            result = subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "1", "-i", str(source),
                 "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", "-y", str(temporary)],
                capture_output=True, timeout=10, check=False,
            )
            if result.returncode != 0 or not temporary.is_file() or temporary.stat().st_size == 0:
                raise HTTPException(404, "thumbnail unavailable")
            temporary.replace(poster)
        except (OSError, subprocess.TimeoutExpired):
            raise HTTPException(404, "thumbnail unavailable") from None
        finally:
            temporary.unlink(missing_ok=True)
    return FileResponse(poster, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    import shutil
    job = queue.get_job(job_id)
    if not job:
        raise HTTPException(404, "project not found")
    if getattr(job, "job_mode", "clipping") == "research":
        raise HTTPException(409, "research jobs cannot be deleted from Projects")
    if getattr(job, "status", "pending") in {"waiting_for_worker", "downloading", "uploading", "running"}:
        raise HTTPException(409, "active projects cannot be deleted")
    jobs_root = config.jobs_dir().resolve()
    job_dir = job.dir.resolve()
    try:
        job_dir.relative_to(jobs_root)
    except ValueError as err:
        raise HTTPException(400, "refusing to delete a path outside the jobs directory") from err
    dependencies = dataset_job_dependencies(job_dir)
    if dependencies:
        raise HTTPException(409, {
            "message": "This project supplies media or evidence used by Dataset. Back up or relink the Dataset artifacts before deleting it.",
            "dataset_artifacts": len(dependencies),
        })
    if job_dir.exists():
        shutil.rmtree(job_dir)
    with queue._connect() as conn:
        for table in ("stage_runs", "generation_configs", "generation_config_runs", "analysis_runs", "pilot_stage_observations", "pilot_qa_labels"):
            conn.execute(f"DELETE FROM {table} WHERE job_id=?", (job_id,))
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    return {"ok": True, "job_id": job_id}


@app.get("/api/jobs/{job_id}/results")
def job_results(job_id: str):
    job = queue.get_job(job_id)
    if not job or not job.dir.exists():
        raise HTTPException(404, f"no job dir for {job_id}")
    job_dir = job.dir
    from ideogen_pipeline.cached_source import read_cached_source
    try:
        read_cached_source(job, job.source)
        cache_available = True
    except (OSError, ValueError):
        cache_available = False
    ingest = _read_stage(job_dir, "ingest")
    if isinstance(ingest, dict):
        ingest["media_url"] = _source_media_url(job_dir, ingest.get("media_path"))
    rendered = _read_stage(job_dir, "render")
    if isinstance(rendered, dict) and isinstance(rendered.get("outputs"), list):
        home = _home()
        for output in rendered["outputs"]:
            if isinstance(output, dict):
                original = project_artifact(job_dir, output.get("path"), preferred_directory="clips")
                poster = project_artifact(job_dir, output.get("thumbnail_path"), preferred_directory="clips")
                output.update(media_url=public_media_url(home, original), thumbnail_url=public_media_url(home, poster))
    return {
        "job_id": job_id,
        "cached_source_available": cache_available,
        "dir": str(job_dir),
        "ingest": ingest,
        "score": _read_stage(job_dir, "score"),
        "camera": _read_stage(job_dir, "camera"),
        "render": rendered,
        "events": _read_stage(job_dir, "events"),
        "candidates": _read_stage(job_dir, "candidates"),
        "clipping_evidence": _read_stage(job_dir, "clipping_evidence"),
    }


@app.get("/api/jobs/{job_id}/lifecycle")
def job_lifecycle(job_id: str):
    """Return the existing job/stage bookkeeping for lifecycle detail UI."""
    try:
        from backend.studio_jobs import list_project_jobs
    except ModuleNotFoundError:
        from studio_jobs import list_project_jobs
    job = queue.get_job(job_id)
    if not job or getattr(job, "job_mode", "clipping") == "research":
        raise HTTPException(404, "normal project not found")
    with queue._connect() as conn:
        rows = [dict(row) for row in conn.execute(
            "SELECT stage, status, started_at, finished_at, error FROM stage_runs WHERE job_id=? ORDER BY started_at",
            (job_id,),
        ).fetchall()]
    summary = list_project_jobs([job], stage_runs_by_job={job_id: rows})[0]
    by_stage = {row["stage"]: row for row in rows}
    if summary["status"] in {"waiting_for_worker", "downloading", "uploading"}:
        source_state = "active"
        source_label = {
            "waiting_for_worker": "Waiting for local downloader",
            "downloading": "Downloading",
            "uploading": "Uploading source",
        }[summary["status"]]
    else:
        source_state = "completed" if summary["ingested"] else "waiting"
        source_label = "Source"
    detail_stages = [{"id": "source", "label": source_label, "state": source_state, "progress": None, "message": source_label}]
    for stage in summary["pipeline_stages"]:
        stage_id, label = stage["id"], stage["label"]
        row = by_stage.get(stage_id)
        checkpointed = (job.dir / f"{stage_id}.json").is_file()
        state = "waiting"
        if row and row["status"] == "failed":
            state = "failed"
        elif row and row["status"] == "running":
            state = "active"
        elif (row and row["status"] == "done") or checkpointed:
            state = "completed"
        runtime = None
        if row and row.get("started_at") is not None:
            end = row.get("finished_at") or time.time()
            runtime = max(0, end - row["started_at"])
        detail_stages.append({
            "id": stage_id, "label": label, "state": state,
            "progress": None, "message": row.get("error") if row and row.get("error") else None,
            "runtime_sec": runtime, "error": row.get("error") if row else None,
        })
    return {
        "job_id": job_id,
        "title": summary["title"],
        "source": summary["source"],
        "thumbnail_url": summary.get("thumbnail_url"),
        "status": summary["status"],
        "current_stage": summary["current_stage"],
        "progress": summary["stage_progress"],
        "clip_count": summary["clip_count"],
        "rendered": summary["rendered"],
        "error": summary.get("error"),
        "stages": detail_stages,
    }


@app.get("/api/analyzer/videos")
def analyzer_videos():
    """List completed short-form jobs backed by persisted Analyzer artifacts."""
    summaries = [analyzer_summary(job) for job in queue.list_jobs(limit=500)]
    return [item for item in summaries if item is not None]


@app.get("/api/analyzer/videos/{job_id}")
def analyzer_video_detail(job_id: str):
    """Normalize one job's checkpoints for the read-only Analyzer UI."""
    job = queue.get_job(job_id)
    if not job or not job.dir.exists():
        raise HTTPException(404, f"no job dir for {job_id}")
    with queue._connect() as conn:
        rows = conn.execute(
            "SELECT * FROM pilot_qa_labels WHERE job_id=? ORDER BY start_sec, created_at",
            (job_id,),
        ).fetchall()
    detail = analyzer_detail(job, rows)
    if detail is None:
        raise HTTPException(404, f"job {job_id} has no completed short-form analysis")
    return detail


class CreatorSourceRequest(BaseModel):
    source: str


class CreatorPerformanceRequest(BaseModel):
    label: str | None = None


class CreatorReferencesRequest(BaseModel):
    reference: bool | None = None
    editing_reference: bool | None = None


class CreatorSelectionRequest(BaseModel):
    video_ids: list[int]
    selected: bool
    reason: str | None = None


class ResearchWorkerStatusRequest(BaseModel):
    claim_token: str
    status: str
    error: str | None = None


class SourceWorkerStatusRequest(BaseModel):
    status: str
    error: str | None = None


@app.get("/api/analyzer/sources")
def analyzer_creator_sources():
    """List persisted YouTube creator research sources; no downloads or jobs."""
    return creator_sources.list_creators()


@app.post("/api/analyzer/sources")
def add_analyzer_creator_source(body: CreatorSourceRequest):
    """Fetch a creator's flat YouTube catalog and upsert its metadata."""
    try:
        return creator_sources.refresh_creator(body.source)
    except creator_sources.CreatorSourceError as err:
        raise HTTPException(400, str(err)) from err


@app.post("/api/analyzer/sources/{creator_id}/refresh")
def refresh_analyzer_creator_source(creator_id: int):
    existing = creator_sources.creator_detail(creator_id)
    if not existing:
        raise HTTPException(404, "creator source not found")
    try:
        return creator_sources.refresh_creator(existing["canonical_channel_url"])
    except creator_sources.CreatorSourceError as err:
        raise HTTPException(400, str(err)) from err


@app.get("/api/analyzer/sources/{creator_id}")
def analyzer_creator_source_detail(creator_id: int):
    detail = creator_sources.creator_detail(creator_id)
    if not detail:
        raise HTTPException(404, "creator source not found")
    return detail


@app.put("/api/analyzer/source-videos/{video_id}/performance")
def update_creator_video_performance(video_id: int, body: CreatorPerformanceRequest):
    if body.label not in creator_sources.LABELS and body.label is not None:
        raise HTTPException(400, "label must be strong, average, weak, unclassified, or null")
    video = creator_sources.set_manual_label(video_id, body.label)
    if not video:
        raise HTTPException(404, "creator video not found")
    return video


@app.put("/api/analyzer/source-videos/{video_id}/references")
def update_creator_video_references(video_id: int, body: CreatorReferencesRequest):
    if body.reference is None and body.editing_reference is None:
        raise HTTPException(400, "provide reference and/or editing_reference")
    video = creator_sources.set_references(video_id, body.reference, body.editing_reference)
    if not video:
        raise HTTPException(404, "creator video not found")
    return video


@app.put("/api/analyzer/sources/{creator_id}/selection")
def update_creator_video_selection(creator_id: int, body: CreatorSelectionRequest):
    if body.selected and body.reason not in creator_sources.SELECTION_REASONS:
        raise HTTPException(400, "a valid selection reason is required")
    try:
        detail = creator_sources.set_selection(creator_id, body.video_ids, body.selected, body.reason)
    except creator_sources.CreatorSourceError as err:
        raise HTTPException(400, str(err)) from err
    if not detail:
        raise HTTPException(404, "creator source not found")
    return detail


@app.post("/api/analyzer/sources/{creator_id}/selection/clear")
def clear_creator_video_selection(creator_id: int):
    detail = creator_sources.clear_selection(creator_id)
    if not detail:
        raise HTTPException(404, "creator source not found")
    return detail


@app.post("/api/analyzer/sources/{creator_id}/selection/auto")
def auto_select_creator_video_sample(creator_id: int):
    detail = creator_sources.auto_select_sample(creator_id)
    if not detail:
        raise HTTPException(404, "creator source not found")
    return detail


@app.post("/api/analyzer/sources/{creator_id}/research-queue")
def queue_selected_creator_videos(creator_id: int):
    try:
        return research_queue.queue_selected(creator_id)
    except research_queue.ResearchQueueError as err:
        raise HTTPException(404, str(err)) from err


@app.get("/api/analyzer/research-queue")
def analyzer_research_queue():
    return research_queue.list_items()


@app.post("/api/analyzer/research-queue/{item_id}/retry")
def retry_analyzer_research_queue_item(item_id: int):
    try:
        item = research_queue.retry(item_id)
    except research_queue.ResearchQueueError as err:
        raise HTTPException(400, str(err)) from err
    if not item:
        raise HTTPException(404, "research queue item not found")
    if item["status"] == "waiting_for_analysis":
        _start_next_research_analysis()
    return item


def _start_next_research_analysis() -> dict | None:
    """Start one durable research claim, leaving all other uploads waiting."""
    while claim := research_queue.claim_next_analysis(os.getpid()):
        item_id = claim["queue_item_id"]
        token = claim["analysis_token"]
        job = queue.get_job(claim["job_id"])
        if not job:
            research_queue.mark_failed(item_id, "Linked pipeline job was not found.", token)
            continue
        media = job.dir / "media.mkv"
        if not media.exists():
            research_queue.mark_failed(item_id, "Uploaded source media was not found.", token)
            continue
        threading.Thread(
            target=_run_pipeline_thread,
            args=(job, _research_stages()),
            kwargs={
                "source": "research_queue", "research_queue_item_id": item_id,
                "research_analysis_token": token,
            },
            daemon=True,
        ).start()
        return claim
    return None


def _run_pipeline_thread(
    job: queue.Job,
    stages_to_run: list | None = None,
    source: str = "studio",
    research_queue_item_id: int | None = None,
    research_analysis_token: str | None = None,
) -> None:
    """Run the pipeline in a background thread, broadcasting progress via WS."""
    from ideogen_pipeline import analysis_runs

    analysis_run = None

    def emit(stage: str, fraction: float, message: str) -> None:
        _broadcast_sync({
            "event": "progress",
            "job_id": job.id,
            "stage": stage,
            "fraction": fraction,
            "message": message,
            "source": source,
        })

    _broadcast_sync({"event": "job", "job_id": job.id, "dir": str(job.dir), "source": source})
    try:
        analysis_run = analysis_runs.create_analysis_run(job)
        if research_queue_item_id is not None and research_analysis_token is None:
            research_queue.mark_analyzing(research_queue_item_id)
        results = queue.run_stages(job, stages_to_run or _stages_for_job(job), emit)

        completed_job = queue.get_job(job.id) or job
        completed_dna = source_video_dna(completed_job, analysis_run)
        if completed_dna is not None:
            analysis_runs.complete_analysis_run(
                completed_job, analysis_run["analysis_run_id"], completed_dna
            )
        else:
            analysis_runs.mark_analysis_run_unavailable(
                analysis_run["analysis_run_id"], "Completed source analysis artifacts are unavailable."
            )

        # Save transcript to DB if ASR ran
        if "asr" in results and "ingest" in results:
            try:
                from ideogen_pipeline.campaigns import store
                video_url = results["ingest"].get("url") or job.source
                store.store_transcript(
                    video_url=video_url,
                    campaign_id=None,
                    title=results["ingest"].get("title"),
                    channel=results["ingest"].get("channel"),
                    duration_sec=results["ingest"].get("duration"),
                    transcript=results["asr"].get("segments", []),
                    word_count=results["asr"].get("word_count", 0)
                )
            except Exception as e:
                print("Failed to save transcript to DB:", e)
        summary = {
            "event": "result",
            "ok": True,
            "job_id": job.id,
            "stages": list(results.keys()),
            "title": results.get("ingest", {}).get("title"),
            "source": source,
        }
        _broadcast_sync(summary)
        if research_queue_item_id is not None:
            if research_analysis_token is None:
                research_queue.mark_completed(research_queue_item_id)
            else:
                research_queue.mark_completed(research_queue_item_id, research_analysis_token)
    except Exception as err:
        if analysis_run is not None:
            analysis_runs.fail_analysis_run(analysis_run["analysis_run_id"], str(err))
        if research_queue_item_id is not None:
            if research_analysis_token is None:
                research_queue.mark_failed(research_queue_item_id, str(err))
            else:
                research_queue.mark_failed(research_queue_item_id, str(err), research_analysis_token)
        _broadcast_sync({
            "event": "result",
            "ok": False,
            "job_id": job.id,
            "error": str(err),
        })
    finally:
        if research_analysis_token is not None:
            _start_next_research_analysis()


@app.post("/api/jobs")
async def run_job(body: dict):
    source = body.get("source", "")
    llm = body.get("llm")
    gemini_model = body.get("gemini_model")
    captions = body.get("captions")
    caption_color = body.get("caption_color")
    asr_model = body.get("asr_model")
    if not source:
        raise HTTPException(400, "source is required")

    source_type = "url" if source.startswith(("http://", "https://")) else "file"
    settings = config.Settings()
    if llm:
        settings.llm_mode = llm
    if gemini_model:
        settings.gemini_model = gemini_model
    if captions:
        settings.caption_preset = captions
    if caption_color:
        settings.caption_color = caption_color
    if asr_model:
        settings.asr_model = asr_model

    generation_payload = body.get("generation_config")
    if generation_payload is not None:
        try:
            generation_payload = generation_config.merge_config_overrides(
                generation_config.config_from_settings(settings), generation_payload
            )
        except ValueError as err:
            raise HTTPException(400, str(err)) from err
    cached_job = None
    cached_documents = None
    cached_id = (generation_payload or {}).get('user_overrides', {}).get('cached_source_job_id')
    if cached_id:
        from ideogen_pipeline.cached_source import read_cached_source
        cached_job = queue.get_job(str(cached_id))
        if not cached_job:
            raise HTTPException(400, 'Cached source job not found')
        try:
            cached_documents = read_cached_source(cached_job, source)
        except (OSError, ValueError) as err:
            raise HTTPException(400, str(err)) from err
    try:
        job = queue.create_job(
            source_type, source, json.dumps(settings.to_json()),
            generation_config_payload=generation_payload,
        )
    except ValueError as err:
        raise HTTPException(400, str(err)) from err

    # Run the full pipeline in Studio. Diarization requires both ingest + asr outputs.
    if cached_job:
        from ideogen_pipeline.cached_source import seed_cached_source
        seed_cached_source(job, cached_job, cached_documents, clipping_only=True)
    threading.Thread(target=_run_pipeline_thread, args=(job, _stages()), daemon=True).start()
    
    # Return immediately; let WebSocket events notify the UI of progress.
    # Do NOT block in a wait loop — if the pipeline thread crashes, this
    # would hang forever and freeze the entire backend.
    return {"ok": True, "job_id": job.id}


# -- Generation configuration --

@app.get("/api/style-profiles")
def list_style_profiles():
    return {"profiles": generation_config.list_profiles()}


@app.get("/api/style-profiles/{profile_id}")
def get_style_profile(profile_id: str):
    profile = generation_config.get_profile(profile_id)
    if profile is None:
        raise HTTPException(404, "style profile not found")
    return profile


@app.post("/api/style-profiles", status_code=201)
def create_style_profile(body: dict):
    try:
        return generation_config.save_profile(body)
    except ValueError as err:
        raise HTTPException(400, str(err)) from err


@app.put("/api/style-profiles/{profile_id}")
def update_style_profile(profile_id: str, body: dict):
    if generation_config.get_profile(profile_id) is None:
        raise HTTPException(404, "style profile not found")
    try:
        return generation_config.save_profile(body, profile_id=profile_id)
    except ValueError as err:
        raise HTTPException(400, str(err)) from err


@app.get("/api/gold-clips")
def get_gold_clips():
    gold_dir = BACKEND_DIR.parent / "gold"
    if not gold_dir.exists():
        gold_dir = Path("/data/IDEOGEN_gold_archive")
    dna = {}
    dna_path = gold_dir / "editor_dna_v2.json"
    if dna_path.exists():
        try:
            dna = json.loads(dna_path.read_text(errors="replace"))
        except Exception:
            pass

    datasets = []
    for d_name in ["Antonv1", "Boxerv1", "Lacyv1"]:
        d_dna_path = gold_dir / d_name / "results" / "editor_dna_v1.json"
        clips = []
        if d_dna_path.exists():
            try:
                data = json.loads(d_dna_path.read_text(errors="replace"))
                clip_features = data.get("clip_level_features", {})
                for cid, feat in clip_features.items():
                    clips.append({
                        "clip_id": cid,
                        "origin": feat.get("origin", "human_manual"),
                        "duration_s": feat.get("duration_s", 0),
                        "opening": feat.get("story_order", {}).get("opening", {}),
                        "retention_passages": feat.get("story_order", {}).get("retained_passage_sequence", []),
                    })
            except Exception:
                pass
        datasets.append({
            "dataset": d_name,
            "clips": clips,
        })

    dylan_clips = [
        {
            "id": "DfDglUjIoqs",
            "title": "Dylan Page - Split Seam Hook Straddle",
            "video_url": "/media/gold/dylan_refs/DfDglUjIoqs.mp4",
            "preview_img": "/media/gold/dylan_refs/DfDglUjIoqs_1s.jpg",
            "source_url": "https://www.instagram.com/p/DfDglUjIoqs/",
            "features": "60/40 split ratio, hook pill at split seam (auto-hides at 3.2s), Montserrat uppercase captions with shadow near letters"
        },
        {
            "id": "DehzX-Whm-u",
            "title": "Dylan Page - Full 9:16 to Split Curtain Reveal",
            "video_url": "/media/gold/dylan_refs/DehzX-Whm-u.mp4",
            "preview_img": "/media/gold/dylan_refs/DehzX_trans1.jpg",
            "source_url": "https://www.instagram.com/p/DehzX-Whm-u/",
            "features": "Starts full 9:16 speaker, smooth 0.20s curtain slide down to 60/40 split, top hook card hides on split transition"
        },
        {
            "id": "De1n_5AIk4T",
            "title": "Dylan Page - Dynamic 100% Cover B-Roll & Typography",
            "video_url": "/media/gold/dylan_refs/De1n_5AIk4T.mp4",
            "preview_img": "/media/gold/dylan_refs/De1n_5AIk4T_1s.jpg",
            "source_url": "https://www.instagram.com/p/De1n_5AIk4T/",
            "features": "100% cover-fit B-roll, no black bars, high-speed shadow captioning at lower-middle"
        }
    ]

    retention_rules = [
        {
            "title": "Minimum Duration Floor (20-30s+)",
            "description": "Never generate short 10-15s clips. Minimum clip target is 20-30s with sweet spot around 30-45s for complete story arcs."
        },
        {
            "title": "Multi-Unit Story Arc & Micro-Cleanup",
            "description": "Chain Hook -> Context -> Proof -> Payoff. Clean dead-air pauses > 650ms to maintain rapid pacing."
        },
        {
            "title": "Dylan Page Visual Transitions",
            "description": "Transitions from full 9:16 to split B-roll use a 0.20s curtain shrink downwards. Both source and B-roll cover 100% of their frame."
        },
        {
            "title": "Hook Lifecycle & Caption Placement",
            "description": "Hook pill automatically deletes after ~3.2-3.4s. Captions use Montserrat Black uppercase with soft letter shadows and zero background box."
        }
    ]

    return {
        "status": "ok",
        "datasets": datasets,
        "dylan_references": dylan_clips,
        "retention_rules": retention_rules,
        "dna_summary": {
            "version": dna.get("schema_version", "editor_dna_v2"),
            "cross_dataset_rules": [
                "at_least_one_transcript_validated_source_omission (Anton 3/3, Boxer 2/2, Lacy 2/3)",
                "non_contiguous_source_passages_with_verified_internal_gap",
                "tightened_dead_air_and_word_boundaries"
            ]
        }
    }


@app.get("/api/jobs/{job_id}/generation-config")
def get_job_generation_config(job_id: str):
    try:
        return generation_config.get_project_config(job_id)
    except KeyError:
        raise HTTPException(404, "job not found") from None


@app.put("/api/jobs/{job_id}/generation-config")
def save_job_generation_config(job_id: str, body: dict):
    payload = body.get("config", body)
    try:
        return generation_config.save_project_config(job_id, payload)
    except KeyError:
        raise HTTPException(404, "job not found") from None
    except ValueError as err:
        raise HTTPException(400, str(err)) from err


@app.post("/api/jobs/{job_id}/generation-config/preview")
def preview_job_generation_config(job_id: str, body: dict | None = None):
    payload = None if body is None else body.get("config", body)
    try:
        return generation_config.preview_project_config(job_id, payload)
    except KeyError:
        raise HTTPException(404, "job not found") from None
    except ValueError as err:
        raise HTTPException(400, str(err)) from err


@app.post("/api/jobs/upload")
async def upload_and_run(
    video: UploadFile = File(...),
    llm: str = "ollama",
    gemini_model: str | None = None,
    captions: str | None = None,
    asr_model: str | None = None,
    generation_config_payload: str | None = Form(None, alias="generation_config"),
):
    """Accept a video file upload, save to a temp location, and start a job."""
    config.ensure_home()
    upload_dir = _home() / "uploads"
    upload_dir.mkdir(exist_ok=True)

    dest = upload_dir / video.filename
    with open(dest, "wb") as f:
        content = await video.read()
        f.write(content)

    settings = config.Settings()
    settings.llm_mode = llm
    if gemini_model:
        settings.gemini_model = gemini_model
    if captions:
        settings.caption_preset = captions
    if asr_model:
        settings.asr_model = asr_model

    from ideogen_pipeline.campaigns import store
    campaign_dir = "standalone"
    with store._connect() as conn:
        c = conn.execute("SELECT id FROM campaigns LIMIT 1").fetchone()
        if c:
            campaign_dir = store.get_campaign_dir(c["id"])

    generation_payload = None
    if generation_config_payload:
        try:
            generation_payload = generation_config.merge_config_overrides(
                generation_config.config_from_settings(settings),
                json.loads(generation_config_payload),
            )
        except json.JSONDecodeError as err:
            raise HTTPException(400, "generation_config must be valid JSON") from err
        except ValueError as err:
            raise HTTPException(400, str(err)) from err
    try:
        job = queue.create_job(
            "file", str(dest), json.dumps(settings.to_json()), campaign_dir=campaign_dir,
            generation_config_payload=generation_payload,
        )
    except ValueError as err:
        raise HTTPException(400, str(err)) from err
    threading.Thread(target=_run_pipeline_thread, args=(job,), daemon=True).start()
    return {"ok": True, "job_id": job.id}


@app.post("/api/jobs/{job_id}/resume")
async def resume_job(job_id: str, body: dict | None = None):
    body = body or {}
    job = queue.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"No job {job_id}")

    llm = body.get("llm")
    gemini_model = body.get("gemini_model")
    captions_val = body.get("captions")
    camera = body.get("camera")
    asr_model = body.get("asr_model")
    if llm or gemini_model or captions_val or camera or asr_model:
        settings = config.Settings.from_json(json.loads(job.settings_json))
        if llm:
            settings.llm_mode = llm
        if gemini_model:
            settings.gemini_model = gemini_model
        if captions_val:
            settings.caption_preset = captions_val
        if camera:
            settings.camera.speaker_change = camera
        if asr_model:
            settings.asr_model = asr_model
        new_json = json.dumps(settings.to_json())
        with queue._connect() as conn:
            conn.execute("UPDATE jobs SET settings_json = ? WHERE id = ?", (new_json, job.id))
        generation_config.update_supported_settings(job.id, settings)
        job = queue.get_job(job_id)

    threading.Thread(target=_run_pipeline_thread, args=(job,), daemon=True).start()
    return {"ok": True, "job_id": job_id}


# -- Clip editing --

register_clip_overlay_route(app, lambda job_id: queue.get_job(job_id), lambda: _home())

@app.post("/api/jobs/{job_id}/edit/{edit_cmd}")
async def edit_tool(job_id: str, edit_cmd: str, body: dict | None = None):
    """Read editor context, preview a trim, or suggest visuals."""
    body = body or {}
    job = queue.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"no job {job_id}")

    job_dir = Path(job.dir)
    clip = body.get("clip", 0)

    if edit_cmd == "context":
        from ideogen_pipeline.edits import render_clip as rc
        context = rc.context_for_clip(job_dir, clip)
        return {"ok": True, **context, "media_url": _source_media_url(job_dir, context.get("media_path"))}

    if edit_cmd in {"pause-preview", "framing-preview", "caption-preview"}:
        from ideogen_pipeline.edits import render_clip as rc
        preview_fn = {"pause-preview": rc.preview_pause_cuts, "framing-preview": rc.preview_framing,
                      "caption-preview": rc.preview_caption_cues}[edit_cmd]
        try:
            preview = await asyncio.to_thread(preview_fn, job_dir, body)
        except FileNotFoundError as exc:
            raise HTTPException(409, "Source analysis is unavailable for this preview.") from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True, **preview}

    if edit_cmd == "suggest-visuals":
        from ideogen_pipeline.edits import store
        from ideogen_pipeline.edits.render_clip import suggest_visuals_for_clip

        settings = config.Settings.from_json(json.loads(job.settings_json))
        prefer = body.get("prefer", "pexels")
        try:
            current = await asyncio.to_thread(suggest_visuals_for_clip, job_dir, clip, settings.llm_mode, prefer)
            current, revision = store.edit_snapshot(job_dir, clip, current.to_json())
        except Exception as err:
            return {"ok": False, "error": str(err)}
        return {"ok": True, "edit": current.to_json(), "edit_revision": revision}

    raise HTTPException(400, f"unknown edit command: {edit_cmd}")


@app.post("/api/jobs/{job_id}/clips/{clip_index}/render")
async def render_clip(job_id: str, clip_index: int, if_match: Annotated[str | None, Header()] = None):
    """Start a clip re-render in a background thread with WS progress."""
    job = queue.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"no job {job_id}")
    if clip_index < 0:
        raise HTTPException(400, 'Clip index must be nonnegative')
    from ideogen_pipeline.edits import render_clip as rc, store
    job_dir = Path(job.dir)
    render_options = {}
    if if_match is not None:
        try:
            render_options["edit_snapshot"] = await asyncio.to_thread(rc.snapshot_edit_for_render, job_dir, clip_index, if_match)
        except store.EditConflict as exc:
            raise HTTPException(412, str(exc)) from exc
        except (store.EditStateError, FileNotFoundError) as exc:
            raise HTTPException(409, 'Saved clip state is unavailable for export.') from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    render_claim = _clip_render_jobs.claim_lease(job_id)
    if render_claim.reason == 'project_busy':
        raise HTTPException(409, 'A clip from this project is already rendering. Wait for it to finish.')
    if not render_claim.accepted:
        raise HTTPException(429, 'Clip render capacity is busy. Retry after the current render finishes.',headers={'Retry-After':'3'})

    def do_render():
        def emit(fraction: float, message: str):
            _broadcast_sync({
                "event": "progress",
                "job_id": job_id,
                "clip_index": clip_index,
                "stage": "render",
                "fraction": fraction,
                "message": message,
            })

        try:
            entry = rc.render_clip_edit(job_dir, clip_index, emit, **render_options)
            _broadcast_sync({"event": "result", "job_id": job_id, "clip_index": clip_index, "ok": True, "output": entry})
        except Exception as err:
            _broadcast_sync({"event": "result", "job_id": job_id, "clip_index": clip_index, "ok": False, "error": str(err)})
        finally:
            _clip_render_jobs.release(job_id,render_claim.token)

    try:
        threading.Thread(target=do_render, daemon=True).start()
    except Exception:
        _clip_render_jobs.release(job_id,render_claim.token)
        raise
    return {"ok": True, "job_id": job_id, "clip_index": clip_index}
@app.put("/api/jobs/{job_id}/edits")
async def save_clip_edits(job_id: str, body: dict, if_match: Annotated[str | None, Header()] = None):
    job = queue.get_job(job_id)
    if not job or not job.dir.exists():
        raise HTTPException(404, "Job not found")
    from ideogen_pipeline.edits import store
    try:
        saved = await asyncio.to_thread(store.merge_patch, job.dir, body, expected_revision=if_match)
    except store.EditConflict as exc:
        raise HTTPException(412, str(exc)) from exc
    except store.EditStateError as exc:
        raise HTTPException(409,str(exc)) from exc
    except (TypeError,ValueError) as exc:
        raise HTTPException(400,str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(409,str(exc)) from exc
    return {"ok": True, "edit_revision": store.edit_revision(saved[next(iter(body))])} if len(body) == 1 else {"ok": True}


# -- Export --

@app.get("/api/jobs/{job_id}/clips/{clip_index}/preview")
def preview_clip(job_id: str, clip_index: int):
    """Redirect to a cached, versioned playback copy with byte-range support."""
    from urllib.parse import quote
    from ideogen_pipeline.render.preview import ensure_preview

    job = queue.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    rendered = _read_stage(job.dir, "render") or {}
    output = next((o for o in rendered.get("outputs", []) if o.get("clip") == clip_index), None)
    if not output:
        raise HTTPException(404, "Rendered clip not found")
    source = project_artifact(job.dir,output.get('path'),preferred_directory='clips')
    if source is None:
        raise HTTPException(404, "Clip file missing")
    try:
        preview = ensure_preview(source, float(output["duration"]))
    except RuntimeError as err:
        raise HTTPException(503, str(err)) from err
    relative = preview.relative_to(_home().resolve()).as_posix()
    return RedirectResponse(f"/media/{quote(relative, safe='/')}", headers={"Cache-Control": "no-store"})

@app.get("/api/jobs/{job_id}/clips/{clip_index}/download")
async def download_clip(job_id: str, clip_index: int, title: str | None = None):
    """Serve a rendered clip file for browser download."""
    job = queue.get_job(job_id)
    if not job or not job.dir.exists():
        raise HTTPException(404, "Job not found")
    render_data = _read_stage(job.dir, "render")
    if not render_data:
        raise HTTPException(404, "no render data")
    outputs = render_data.get("outputs", [])
    match = next((o for o in outputs if o.get("clip") == clip_index), None)
    if not match:
        raise HTTPException(404, f"no output for clip {clip_index}")
    clip_path = project_artifact(job.dir,match.get('path'),preferred_directory='clips')
    if clip_path is None:
        raise HTTPException(404, "clip file missing")
    filename = f"{title or 'ideogen-clip'}.mp4"
    return FileResponse(clip_path, media_type="video/mp4", filename=filename)


@app.get("/api/jobs/{job_id}/clips/{clip_index}/edit-data")
def download_edit_data(job_id: str, clip_index: int):
    """Download the exact resolved edit document used for a generated MP4."""
    job = queue.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    rendered = _read_stage(job.dir, "render") or {}
    output = next((item for item in rendered.get("outputs", []) if item.get("clip") == clip_index), None)
    if not output or not output.get("edit_timeline"):
        raise HTTPException(404, "Edit data unavailable for this clip")
    path = project_artifact(job.dir,output['edit_timeline'],preferred_directory='clips')
    if path is None:
        raise HTTPException(404, "Edit data missing")
    return FileResponse(path, media_type="application/json", filename=f"clip_{clip_index:02d}.edit_timeline_v1.json")


# -- Instagram --

@app.get("/api/instagram/status")
def ig_status():
    path = _home() / "instagram.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(errors="replace"))
            return {"connected": True, "username": data.get("username")}
        except Exception:
            pass
    return {"connected": False}


@app.post("/api/instagram/sync")
def ig_sync():
    from ideogen_pipeline.insights import calibration
    return calibration.sync()


@app.post("/api/instagram/connect")
def ig_connect(body: dict):
    from queue import Queue
    from ideogen_pipeline.insights import instagram
    app_id = body.get("appId", "")
    app_secret = body.get("appSecret", "")
    if not isinstance(app_id, str) or not isinstance(app_secret, str):
        raise HTTPException(400, "appId and appSecret must be text")
    app_id, app_secret = app_id.strip(), app_secret.strip()
    if not app_id or not app_secret:
        raise HTTPException(400, "appId and appSecret required")

    def events():
        messages = Queue()

        def connect_in_worker():
            try:
                conn = instagram.connect(
                    app_id, app_secret, open_browser=False,
                    on_authorize=lambda url: messages.put({"authorization_url": url}),
                )
                messages.put({"ok": True, "username": conn.get("username")})
            except Exception:
                # Provider exceptions may contain credentials; never stream them.
                messages.put({"error": "Instagram connection failed. Check approval, App ID/Secret, and SSH port 8137 forwarding, then retry."})

        threading.Thread(target=connect_in_worker, daemon=True).start()
        while True:
            message = messages.get()
            yield json.dumps(message) + "\n"
            if "ok" in message or "error" in message:
                break

    return StreamingResponse(events(), media_type="application/x-ndjson", headers={
        "Cache-Control": "no-store", "X-Accel-Buffering": "no",
    })

@app.get("/api/instagram/overview")
def ig_overview():
    from ideogen_pipeline.insights import calibration
    return calibration.overview()


@app.post("/api/instagram/link")
async def ig_link(body: dict):
    from ideogen_pipeline.insights import calibration
    job_id = body["job_id"]
    clip = body["clip"]
    media_id = body["media_id"]
    source = body.get("source", "manual")
    platform = body.get("platform")
    job = queue.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"no job {job_id}")
    score_data = queue.read_checkpoint(job, "score", 1)
    if not score_data:
        raise HTTPException(400, "job has no score checkpoint")
    clips = score_data["clips"]
    from ideogen_pipeline.creative_templates import source_index_for_output
    moment_index=source_index_for_output(job.dir,clip)
    if not 0 <= moment_index < len(clips):
        raise HTTPException(400, f"clip index out of range (0..{len(clips) - 1})")
    calibration.link_clip(
        job_id, clip, media_id, clips[moment_index],
        link_source=source,
        config_version=score_data.get("scoring_config_version", 1),
        platform=platform,
    )
    return {"ok": True}


@app.post("/api/instagram/unlink")
async def ig_unlink(body: dict):
    from ideogen_pipeline.insights import calibration
    removed = calibration.unlink(body["media_id"])
    return {"ok": True, "removed": removed}


@app.post("/api/instagram/reject")
async def ig_reject(body: dict):
    from ideogen_pipeline.insights import calibration
    calibration.reject_match(body["media_id"], body["job_id"], body["clip"])
    return {"ok": True}


# -- Multi-platform Feedback Loop (Instagram, YouTube Shorts, TikTok) --

@app.get("/api/loop/{platform}/status")
def loop_status(platform: str):
    norm = platform.lower()
    if norm == "instagram":
        return ig_status()
    if norm not in ("youtube", "tiktok"):
        raise HTTPException(400, "Unsupported platform")
    from ideogen_pipeline.insights import social
    conn = social.load_connection(norm)
    if conn:
        return {"connected": True, "username": conn.get("username"), "channel_url": conn.get("channel_url")}
    return {"connected": False}


@app.post("/api/loop/{platform}/connect")
def loop_connect(platform: str, body: dict):
    norm = platform.lower()
    if norm not in ("youtube", "tiktok"):
        raise HTTPException(400, "Use /api/instagram/connect for Instagram OAuth")
    from ideogen_pipeline.insights import social
    channel_input = str(body.get("channel") or body.get("handle") or body.get("url") or "").strip()
    if not channel_input:
        raise HTTPException(400, "Channel handle or URL is required")
    try:
        conn = social.connect(norm, channel_input)
        return {"ok": True, "username": conn.get("username"), "channel_url": conn.get("channel_url")}
    except social.SocialError as err:
        raise HTTPException(400, str(err)) from err


@app.post("/api/loop/{platform}/disconnect")
def loop_disconnect(platform: str):
    norm = platform.lower()
    if norm == "instagram":
        path = _home() / "instagram.json"
        if path.exists():
            path.unlink(missing_ok=True)
        return {"ok": True}
    if norm not in ("youtube", "tiktok"):
        raise HTTPException(400, "Unsupported platform")
    from ideogen_pipeline.insights import social
    social.disconnect(norm)
    return {"ok": True}


@app.post("/api/loop/{platform}/sync")
def loop_sync(platform: str):
    norm = platform.lower()
    if norm == "instagram":
        from ideogen_pipeline.insights import calibration
        return calibration.sync()
    if norm not in ("youtube", "tiktok"):
        raise HTTPException(400, "Unsupported platform")
    from ideogen_pipeline.insights import social
    return social.sync(norm)


@app.get("/api/loop/{platform}/overview")
def loop_overview(platform: str):
    norm = platform.lower()
    if norm not in ("instagram", "youtube", "tiktok"):
        raise HTTPException(400, "Unsupported platform")
    from ideogen_pipeline.insights import calibration
    return calibration.overview(norm)


@app.post("/api/jobs/{job_id}/clips/{clip_index}/feedback")
async def clip_feedback(job_id: str, clip_index: int, body: dict | None = None):
    """Store a review decision for a clip so the ranking model can learn."""
    body = body or {}
    label = body.get("label", "approved")
    if label not in {"approved", "rejected", "neutral"}:
        raise HTTPException(400, "label must be approved, rejected, or neutral")
    job = queue.get_job(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    score_data = queue.read_checkpoint(job, "score", 1)
    if not score_data:
        raise HTTPException(400, "job has no score checkpoint")
    clips = score_data.get("clips", [])
    from ideogen_pipeline.creative_templates import source_index_for_output
    moment_index=source_index_for_output(job.dir,clip_index)
    if not 0 <= moment_index < len(clips):
        raise HTTPException(400, "clip index out of range")
    clip = clips[moment_index]
    from ideogen_pipeline.campaigns import store
    campaign_id = store.campaign_id_for_dir(job.campaign_dir) or "standalone"
    record = store.record_feedback(
        campaign_id,
        label=label,
        job_id=job_id,
        clip_index=clip_index,
        video_url=clip.get("video_url"),
        start_sec=clip.get("start"),
        end_sec=clip.get("end"),
        reason=body.get("reason"),
        score=float(clip.get("score", 0.0)),
    )
    return {"ok": True, "feedback": record}


# -- Campaigns & Analytics --

@app.get("/api/campaigns")
def list_campaigns():
    from ideogen_pipeline.campaigns import store
    return store.list_campaigns()

@app.post("/api/campaigns")
def create_campaign(body: dict):
    from ideogen_pipeline.campaigns import store
    name = body.get("name")
    if not name:
        raise HTTPException(400, "name required")
    return store.create_campaign(name, body.get("description", ""), body.get("rules", ""))

@app.get("/api/campaigns/{campaign_id}")
def get_campaign(campaign_id: str):
    from ideogen_pipeline.campaigns import store
    c = store.get_campaign(campaign_id)
    if not c:
        raise HTTPException(404, "campaign not found")
        
    # Check local job status for videos
    for v in c.get("videos", []):
        job_id = v.get("job_id")
        has_ingest = False
        has_asr = False
        if job_id:
            job = queue.get_job(job_id)
            if job and job.dir.exists():
                job_dir = job.dir
                ingest = _read_stage(job_dir, "ingest")
                if ingest:
                    has_ingest = True
                if (job_dir / "asr.json").exists():
                    has_asr = True
                if ingest:
                    probe = ingest.get("probe") or {}
                    v["width"] = probe.get("width")
                    v["height"] = probe.get("height")
                    media_path = ingest.get("media_path")
                    if media_path:
                        media_name = str(media_path).replace("\\", "/").rsplit("/", 1)[-1]
                        v["media_url"] = f"/media/jobs/{job.campaign_dir + '/' if job.campaign_dir else ''}{job.id}/{media_name}"
        v["has_ingest"] = has_ingest
        v["has_asr"] = has_asr
        
    # Include moments too
    c["moments"] = store.campaign_moments(campaign_id, limit=100)
    return c

@app.post("/api/campaigns/{campaign_id}/videos/{video_id}/refresh")
async def refresh_campaign_video(campaign_id: str, video_id: int):
    from ideogen_pipeline.campaigns import store

    video = next((v for v in store.campaign_videos(campaign_id) if v["id"] == video_id), None)
    if not video or not video.get("job_id"):
        raise HTTPException(404, "campaign video has no pipeline job")
    job = queue.get_job(video["job_id"])
    if not job:
        raise HTTPException(404, "pipeline job not found")
    queue.invalidate_checkpoints(job)
    # Do not let a failed replacement download fall back to the previous media.
    for old_media in job.dir.glob("media.*"):
        old_media.unlink(missing_ok=True)
    with queue._connect() as conn:
        conn.execute(
            "UPDATE jobs SET source_type = 'url', source = ? WHERE id = ?",
            (video["video_url"], job.id),
        )
    queue.set_job_status(job.id, "pending")
    threading.Thread(target=_run_pipeline_thread, args=(job, _stages()), daemon=True).start()
    return {"ok": True, "job_id": job.id, "message": "source refresh started"}

@app.put("/api/campaigns/{campaign_id}")
def update_campaign(campaign_id: str, body: dict):
    from ideogen_pipeline.campaigns import store
    if not store.update_campaign(campaign_id, body.get("name"), body.get("description"), body.get("rules")):
        raise HTTPException(404, "campaign not found")
    return {"ok": True}

@app.delete("/api/campaigns/{campaign_id}")
def delete_campaign(campaign_id: str):
    from ideogen_pipeline.campaigns import store
    store.delete_campaign(campaign_id)
    return {"ok": True}

@app.post("/api/campaigns/{campaign_id}/videos")
def add_campaign_video(campaign_id: str, body: dict):
    from ideogen_pipeline.campaigns import store, transcripts
    url = body.get("url")
    if not url:
        raise HTTPException(400, "url required")
    # Quick metadata fetch if possible, else just add
    try:
        from ideogen_pipeline.ingest import ytdlp
        meta = ytdlp.fetch_meta(url, lambda f, m: None)
        video = store.add_video(
            campaign_id, url,
            title=meta.title,
            duration_sec=meta.duration_sec,
            channel_subscribers=meta.raw.get("channel_follower_count"),
            channel=meta.raw.get("channel") or meta.raw.get("uploader")
        )
    except Exception:
        video = store.add_video(campaign_id, url)
    return video

@app.delete("/api/campaigns/{campaign_id}/videos/{video_id}")
def delete_campaign_video(campaign_id: str, video_id: int):
    from ideogen_pipeline.campaigns import store
    store.remove_video(campaign_id, video_id)
    return {"ok": True}

@app.get("/api/campaigns/{campaign_id}/transcripts")
def get_campaign_transcripts(campaign_id: str, q: str | None = None):
    from ideogen_pipeline.campaigns import store
    if q:
        return store.search_transcripts(campaign_id, q)
    return store.campaign_transcripts(campaign_id)

@app.post("/api/campaigns/{campaign_id}/clips")
def add_campaign_clip(campaign_id: str, body: dict):
    from ideogen_pipeline.campaigns import store
    role = body.get("role", "mine")
    if "clip_url" not in body:
        raise HTTPException(400, "clip_url required")
    return store.add_clip(campaign_id, role, **body)

@app.put("/api/campaigns/{campaign_id}/clips/{clip_id}")
def update_campaign_clip(campaign_id: str, clip_id: int, body: dict):
    from ideogen_pipeline.campaigns import store
    if not store.update_clip(clip_id, **body):
        raise HTTPException(404, "clip not found")
    return {"ok": True}

@app.delete("/api/campaigns/{campaign_id}/clips/{clip_id}")
def delete_campaign_clip(campaign_id: str, clip_id: int):
    from ideogen_pipeline.campaigns import store
    store.delete_clip(clip_id)
    return {"ok": True}

@app.post("/api/campaigns/{campaign_id}/clips/analyze")
def api_analyze_clip(campaign_id: str, body: dict):
    from ideogen_pipeline.campaigns import clip_analyzer, store
    import sqlite3
    url = body.get("url")
    role = body.get("role", "competitor")
    settings = body.get("settings", {"download": True, "transcribe": True, "analyze": True})
    if not url:
        raise HTTPException(400, "url required")
        
    # Insert placeholder so it appears in UI immediately
    try:
        placeholder = store.add_clip(
            campaign_id, role,
            clip_url=url,
            title="Processing...",
            thumbnail_path=""
        )
        clip_id = placeholder["id"]
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Clip is already added or processing")
        
    def _do_analyze():
        print(f"[_do_analyze] Starting analysis for {url} (campaign: {campaign_id})")
        def emit(fraction: float, message: str):
            _broadcast_sync({
                "event": "progress",
                "stage": "clip_analysis",
                "campaign_id": campaign_id,
                "url": url,
                "fraction": fraction,
                "message": message
            })
            
        try:
            result = clip_analyzer.analyze_clip(campaign_id, url, role, emit, settings=settings)
            
            # Remove keys that shouldn't be updated or are managed by update_clip
            update_data = {k: v for k, v in result.items() if k not in ("campaign_id", "role") and v is not None}
            store.update_clip(clip_id, **update_data)
            
            # Fetch the final updated clip
            final_clip = next((c for c in store.campaign_clips(campaign_id) if c["id"] == clip_id), None)
            
            print(f"[_do_analyze] Successfully updated clip ID: {clip_id}")
            _broadcast_sync({
                "event": "result",
                "ok": True,
                "stage": "clip_analysis",
                "campaign_id": campaign_id,
                "url": url,
                "clip": final_clip,
            })
        except Exception as err:
            print(f"[_do_analyze] Exception occurred: {err}")
            import traceback
            traceback.print_exc()
            # Remove the placeholder on failure
            store.delete_clip(clip_id)
            _broadcast_sync({
                "event": "result",
                "ok": False,
                "stage": "clip_analysis",
                "campaign_id": campaign_id,
                "url": url,
                "error": str(err)
            })
            
    threading.Thread(target=_do_analyze, daemon=True).start()
    
    # Broadcast an immediate event so the UI refreshes and shows the placeholder
    _broadcast_sync({
        "event": "result",
        "ok": True,
        "stage": "clip_analysis_started",
        "campaign_id": campaign_id,
    })
    
    return {"ok": True, "message": "Analysis started"}

@app.post("/api/campaigns/{campaign_id}/clips/import-csv")
async def api_import_clips_csv(campaign_id: str, request: Request):
    from ideogen_pipeline.campaigns import store
    import csv
    import io
    
    body = await request.body()
    try:
        text = body.decode('utf-8')
        reader = csv.DictReader(io.StringIO(text))
        
        updated_count = 0
        for row in reader:
            # Map YouTube Studio CSV headers to our fields
            # E.g. "Video Title", "Views", "Average percentage viewed (%)"
            title = row.get("Video title", row.get("Video Title", ""))
            
            # Find the clip by title or another identifier (we might need to search by title)
            clips = store.campaign_clips(campaign_id)
            match = next((c for c in clips if title in (c.get("title") or "")), None)
            
            if match:
                updates = {}
                
                # Helper to safely parse numbers
                def parse_num(val):
                    try:
                        return float(val.replace(',', '').replace('%', ''))
                    except:
                        return None
                        
                views = parse_num(row.get("Views", ""))
                if views is not None:
                    updates["views"] = int(views)
                    
                likes = parse_num(row.get("Likes", ""))
                if likes is not None:
                    updates["likes"] = int(likes)
                    
                watch_pct = parse_num(row.get("Average percentage viewed (%)", ""))
                if watch_pct is not None:
                    updates["watch_time_pct"] = watch_pct
                    
                avg_view_dur = row.get("Average view duration", "")
                if avg_view_dur:
                    parts = avg_view_dur.split(':')
                    if len(parts) == 3: # hh:mm:ss
                        updates["avg_view_duration_sec"] = int(parts[0])*3600 + int(parts[1])*60 + int(parts[2])
                        
                impressions = parse_num(row.get("Impressions", ""))
                if impressions is not None:
                    updates["impressions"] = int(impressions)
                    
                ctr = parse_num(row.get("Impressions click-through rate (%)", ""))
                if ctr is not None:
                    updates["ctr"] = ctr
                    
                if updates:
                    store.update_clip(match["id"], **updates)
                    updated_count += 1
                    
        return {"ok": True, "updated": updated_count}
    except Exception as e:
        raise HTTPException(400, f"Failed to parse CSV: {str(e)}")

@app.post("/api/campaigns/{campaign_id}/analyze")
async def analyze_campaign(campaign_id: str, request: Request):
    """Trigger the pipeline to extract and score clips for a campaign."""
    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
        
    from ideogen_pipeline.campaigns import analyzer
    llm = body.get("llm_mode", "ollama")
    gemini_model = body.get("gemini_model", "gemini-3.6-flash")
    video_urls = body.get("video_urls", None)
    
    def _do_analyze():
        def emit(fraction: float, message: str):
            _broadcast_sync({
                "event": "progress",
                "stage": "analysis",
                "campaign_id": campaign_id,
                "fraction": fraction,
                "message": message
            })

        try:
            count = analyzer.prepare_analysis(campaign_id, llm, gemini_model, emit, video_urls)
            
            # Auto-run the LLM scoring step without requiring manual MCP intervention
            from ideogen_pipeline import config
            import json
            campaign_dir = store.get_campaign_dir(campaign_id)
            pending_file = config.jobs_dir() / campaign_dir / "pending_scoring.json"
            
            if pending_file.exists():
                from ideogen_pipeline.scoring import llm as llm_mod, rubric
                from concurrent.futures import ThreadPoolExecutor
                
                candidates = json.loads(pending_file.read_text(errors="replace"))
                emit(0.2, f"Starting AI scoring for {len(candidates)} candidates...")
                
                client = llm_mod.make_client(llm, gemini_model)
                
                def score_candidate(c):
                    text = c.get("transcript_text", "")
                    context = {"duration": c.get("end_sec", 0) - c.get("start_sec", 0), "events_desc": "none detected"}
                    prompt = rubric.t1_prompt(text, context)
                    try:
                        scored = client.generate_json(prompt, rubric.T1_SCHEMA)
                        c["t1_raw"] = scored
                        c["llm_hook_score"] = scored.get("hook", 0)
                        c["llm_funniness"] = scored.get("funniness", 0)
                        c["llm_shock"] = scored.get("shock", 0)
                        c["llm_curiosity_gap"] = scored.get("curiosity_gap", 0)
                        c["llm_value_score"] = scored.get("value", 0)
                        c["llm_summary"] = scored.get("summary", "")
                        c["llm_self_contained"] = scored.get("self_contained", True)
                        c["llm_hook_type"] = scored.get("hook_type", "none")
                    except Exception as e:
                        print(f"Error scoring candidate: {e}")
                    return c

                scored_candidates = []
                completed = 0
                with ThreadPoolExecutor(max_workers=5) as ex:
                    for c in ex.map(score_candidate, candidates):
                        scored_candidates.append(c)
                        completed += 1
                        if completed % 5 == 0 or completed == len(candidates):
                            emit(0.2 + (0.6 * (completed / max(1, len(candidates)))), f"Scored {completed}/{len(candidates)} moments...")

                emit(0.85, "Finalizing analysis...")
                analyzer.complete_analysis(campaign_id, scored_candidates, progress=emit)

            _broadcast_sync({
                "event": "result",
                "ok": True,
                "stage": "analysis_prepared",
                "campaign_id": campaign_id,
                "count": count,
                "message": "Analysis fully completed!"
            })
        except Exception as err:
            _broadcast_sync({
                "event": "result",
                "ok": False,
                "stage": "analysis_prepared",
                "campaign_id": campaign_id,
                "error": str(err),
            })
    threading.Thread(target=_do_analyze, daemon=True).start()
    return {"ok": True}

@app.get("/api/campaigns/{campaign_id}/moments")
def get_campaign_moments(campaign_id: str, unclipped: bool = False):
    from ideogen_pipeline.campaigns import store
    return store.campaign_moments(campaign_id, unclipped_only=unclipped)

@app.get("/api/campaigns/{campaign_id}/hooks")
def get_campaign_hooks(campaign_id: str):
    from ideogen_pipeline.campaigns import store
    clips = store.campaign_clips(campaign_id)
    # Aggregate by template
    templates = {}
    for c in clips:
        if c.get("views") and c.get("hook_template"):
            t = c["hook_template"]
            if t not in templates:
                templates[t] = {"count": 0, "total_views": 0, "clips": []}
            templates[t]["count"] += 1
            templates[t]["total_views"] += c["views"]
            templates[t]["clips"].append({
                "text": c.get("hook_text"),
                "views": c["views"],
                "role": c.get("role")
            })
            
    result = []
    for t, data in templates.items():
        data["clips"].sort(key=lambda x: x["views"], reverse=True)
        result.append({
            "template": t,
            "count": data["count"],
            "avg_views": round(data["total_views"] / data["count"]),
            "top_clips": data["clips"][:3]
        })
    result.sort(key=lambda x: x["avg_views"], reverse=True)
    return result

@app.get("/api/campaigns/{campaign_id}/insights")
def get_campaign_insights(campaign_id: str):
    from ideogen_pipeline.campaigns import store, learning
    weights = learning.compute_feature_weights(campaign_id)
    return {
        "feature_weights": weights,
        "feedback": learning.feedback_summary(campaign_id),
    }


@app.get("/api/campaigns/{campaign_id}/analyzer/video-ranking")
def get_video_ranking(campaign_id: str):
    from ideogen_pipeline.campaigns import store
    moments = store.campaign_moments(campaign_id, unclipped_only=False)
    
    videos = {}
    for m in moments:
        v = m.get("video_url")
        if not v:
            continue
        if v not in videos:
            videos[v] = {"video_url": v, "clip_potential": 0, "total_score": 0.0}
        
        score = m.get("recommendation_score", 0)
        # Threshold to be considered a "high potential" clip
        if score > 0.6:
            videos[v]["clip_potential"] += 1
        videos[v]["total_score"] += score
        
    ranking = list(videos.values())
    ranking.sort(key=lambda x: (x["clip_potential"], x["total_score"]), reverse=True)
    return ranking

class ImproveHookRequest(BaseModel):
    matched_transcript: str
    competitor_visual_hook: str

@app.post("/api/campaigns/{campaign_id}/analyzer/improve-hook")
def improve_hook(campaign_id: str, req: ImproveHookRequest):
    from ideogen_pipeline.scoring import llm as llm_mod
    client = llm_mod.make_client()
    
    prompt = f"""
You are an expert short-form video strategist and copywriter.
A competitor had a highly successful clip with the following transcript:
"{req.matched_transcript}"

And they used this visual hook (on-screen text):
"{req.competitor_visual_hook or 'None'}"

Your task is to reframe this idea. Provide 3 completely fresh, highly engaging visual text hooks, and 3 audio hooks (the spoken first sentence) that capture the same psychology and audience interest, but in our own unique words so we don't plagiarize. Keep them punchy and under 10 words.

Return JSON in this format exactly:
{{
  "visual_hooks": ["...", "...", "..."],
  "audio_hooks": ["...", "...", "..."]
}}
"""
    schema = {
        "type": "object",
        "properties": {
            "visual_hooks": {"type": "array", "items": {"type": "string"}},
            "audio_hooks": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["visual_hooks", "audio_hooks"]
    }
    
    result = client.generate_json(prompt, schema)
    return result

class HashtagSearchRequest(BaseModel):
    hashtag: str

@app.post("/api/campaigns/{campaign_id}/hashtag-search")
def hashtag_search(campaign_id: str, req: HashtagSearchRequest):
    import subprocess
    from ideogen_pipeline import config
    
    # We will run a background thread to fetch yt-dlp search and then add videos to campaign
    def _search_and_add():
        bin_path = config.bin_dir() / ("yt-dlp.exe" if sys.platform == "win32" else "yt-dlp_macos" if sys.platform == "darwin" else "yt-dlp_linux")
        search_query = f"ytsearch5:#{req.hashtag.replace('#', '')}"
        
        try:
            out = subprocess.run(
                [str(bin_path), "-J", "--flat-playlist", search_query],
                capture_output=True, text=True, check=True
            )
            data = json.loads(out.stdout)
            entries = data.get("entries", [])
            urls = []
            for e in entries:
                if e.get("url"):
                    urls.append(e["url"])
            
            # Now add them as competitor clips
            for url in urls:
                try:
                    from ideogen_pipeline.campaigns import store
                    # ensure it's in the DB
                    if not store.campaign_videos(campaign_id):
                        pass # just referencing the DB
                    
                    queue.enqueue(
                        job_type="analyze_clip",
                        payload={
                            "campaign_id": campaign_id,
                            "clip_url": url,
                            "role": "competitor"
                        }
                    )
                except Exception as e:
                    print(f"Error adding hashtag clip {url}: {e}")
                    
        except Exception as e:
            print(f"Hashtag search failed: {e}")

    threading.Thread(target=_search_and_add, daemon=True).start()
    return {"ok": True, "message": "Search started in background."}


@app.get("/api/campaigns/{campaign_id}/analyzer/hook-recommendations")
def get_hook_recommendations(campaign_id: str):
    from ideogen_pipeline.campaigns import store
    clips = store.campaign_clips(campaign_id)
    
    visual_success = 0
    audio_success = 0
    total = 0
    
    for c in clips:
        if c.get("role") != "competitor":
            continue
        
        v = c.get("views") or 0
        if v > 1000:
            total += 1
            if c.get("hook_text_overlay"):
                visual_success += 1
            if c.get("audio_hook"):
                audio_success += 1
                
    if total == 0:
        return {
            "recommendation": "Not enough competitor data yet to recommend a hook strategy.", 
            "visual_score": 0, 
            "audio_score": 0
        }
        
    visual_ratio = visual_success / total
    audio_ratio = audio_success / total
    
    if visual_ratio > audio_ratio and visual_ratio > 0.5:
        rec = "Visual hooks (on-screen text) are performing strongly for competitors in this niche. We highly recommend adding constant text hooks (detected via Tesseract) in the first 3 seconds."
    elif audio_ratio > visual_ratio and audio_ratio > 0.5:
        rec = "Audio hooks (strong spoken first 3 seconds) are driving retention for competitors. Focus on script writing and verbal delivery over text."
    else:
        rec = "Both visual and audio hooks are showing similar success. Use a strong combination of spoken hooks + text overlays."
        
    return {
        "recommendation": rec,
        "visual_score": round(visual_ratio * 100),
        "audio_score": round(audio_ratio * 100)
    }


@app.get("/api/campaigns/{campaign_id}/competitor-matches")
def get_competitor_matches(campaign_id: str, video_url: str):
    from ideogen_pipeline.campaigns import store, similarity
    
    transcripts = store.campaign_transcripts(campaign_id)
    source_t = None
    for t in transcripts:
        if t["video_url"] == video_url:
            source_t = t["transcript"]
            break
            
    if not source_t:
        return []
        
    clips = store.campaign_clips(campaign_id)
    matches = []
    
    for c in clips:
        if c.get("role") != "competitor":
            continue
            
        clip_text = c.get("transcript_excerpt") or c.get("audio_hook") or c.get("hook_text_overlay")
        if not clip_text:
            continue
            
        match = similarity.find_clip_in_transcript(clip_text, source_t)
        if match:
            matches.append({
                "clip_url": c.get("clip_url"),
                "competitor_text": clip_text,
                "visual_hook": c.get("hook_text_overlay"),
                "matched_in_video": match["matched_text"],
                "start_sec": match["start"],
                "end_sec": match["end"],
                "confidence": match["score"],
            })
            
    matches.sort(key=lambda x: x["start_sec"])
    return matches


# -- Media file serving ------------------------------------------------------

# This replaces Tauri's convertFileSrc().

@app.get("/media/{path:path}")
async def serve_media(path: str):
    """Serve files from IDEOGEN_HOME. The frontend requests paths relative
    to the home dir (e.g. /media/jobs/<id>/render_0.mp4)."""
    if not is_public_media_path(path):
        raise HTTPException(404, "file not found")
    home = _home()
    full = file_within(home, path)
    if full is not None and not is_public_media_path(full.relative_to(home.resolve()).as_posix()):
        full = None
    if full is None and path.startswith("jobs/"):
        parts = path.split("/")
        if len(parts) >= 3:
            job = queue.get_job(parts[1])
            if job and job.dir:
                full = file_within(job.dir, "/".join(parts[2:]))

    if full is None and path.startswith("gold/"):
        relative = path.removeprefix("gold/")
        full = (file_within(BACKEND_DIR.parent / "gold", relative)
                or file_within(Path("/data/IDEOGEN_gold_archive"), relative))
    if full is None and path.startswith("ideagen/"):
        full = file_within(Path("/data/ideagen"), path.removeprefix("ideagen/"))
    if full is None:
        raise HTTPException(404, "file not found")
    content_type = MEDIA_TYPES.get(full.suffix.lower(), "application/octet-stream")
    headers = {"Cache-Control": "private, max-age=31536000, immutable"} if ".previews" in full.parts else None
    return FileResponse(full, media_type=content_type, headers=headers)

# -- Static Frontend serving for Azure --
@app.exception_handler(404)
async def custom_404_handler(request, exc):
    frontend_dist = BACKEND_DIR.parent / "app" / "dist"
    index = frontend_dist / "index.html"
    
    # If the user is requesting an API route that doesn't exist, return JSON 404
    relative = request.url.path.lstrip("/")
    if request.url.path.startswith(("/api/", "/media/")) or (relative and not is_relative_file_path(relative)):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
        
    # If they are requesting a file that exists in dist, serve it
    file_path = file_within(frontend_dist, relative)
    if file_path is not None:
        return FileResponse(file_path)
        
    # Otherwise, fallback to index.html for React Router
    if index.exists():
        return FileResponse(index)
        
    return JSONResponse({"detail": "Not Found"}, status_code=404)


