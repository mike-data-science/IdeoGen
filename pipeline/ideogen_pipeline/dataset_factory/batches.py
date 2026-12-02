"""Local-first, variable-size Dataset Collection Batch v1."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Callable
from uuid import uuid4

from ..atomic_files import replace_file
from .contracts import (ArtifactRef, ORIGINS, PerformanceRecord, ShortRecord,
                        SourceRecord, TrainingExample)
from .importers import build_example_from_artifacts
from .registry import DatasetRegistry, artifact_ref, sha256_file

SCHEMA = "dataset_batch_v1"
VERSION = "dataset_batch_extraction_v1"
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _path(registry: DatasetRegistry, batch_id: str) -> Path:
    if not SAFE_ID.fullmatch(batch_id) or batch_id in {".", ".."}:
        raise ValueError("batch_id must be a safe, nonempty identifier")
    return registry.root / "batches" / batch_id / "manifest_v1.json"


def _save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        replace_file(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def load_batch(registry: DatasetRegistry, batch_id: str) -> dict:
    path = _path(registry, batch_id)
    if not path.is_file(): raise FileNotFoundError(path)
    manifest = json.loads(path.read_text())
    if manifest.get("schema_version") != SCHEMA or manifest.get("batch_id") != batch_id:
        raise ValueError("invalid batch manifest")
    return manifest


def list_batches(registry: DatasetRegistry) -> list[dict]:
    root = registry.root / "batches"
    if not root.exists(): return []
    batches = []
    for path in root.glob("*/manifest_v1.json"):
        batches.append(load_batch(registry, path.parent.name))
    return sorted(batches, key=lambda item: item["created_at"], reverse=True)


def create_batch(registry: DatasetRegistry, *, batch_id: str, source_id: str,
                 source_media: str | Path | None = None, source_url: str | None = None,
                 notes: str | None = None, collection_name: str | None = None,
                 source_title: str | None = None, creator: dict | None = None,
                 allow_pending_source: bool = False) -> dict:
    if not source_id or not SAFE_ID.fullmatch(source_id): raise ValueError("invalid source_id")
    path = _path(registry, batch_id)
    if path.exists(): raise FileExistsError(path)
    existing = next((row for row in registry.read("sources") if row["source_id"] == source_id), None)
    media = Path(source_media).resolve(strict=True) if source_media else None
    if media and not media.is_file(): raise FileNotFoundError(media)
    if not media and not existing and not source_url and not allow_pending_source:
        raise ValueError("source_media or source_url is required for a new source")
    digest = sha256_file(media) if media else existing["media"]["sha256"] if existing else None
    if existing and media and existing["media"]["sha256"] != digest:
        raise ValueError("source_id already points to different media")
    manifest = {"schema_version": SCHEMA, "batch_id": batch_id, "source_id": source_id,
                "source_media": str(media) if media else None, "source_sha256": digest,
                "source_url": source_url or (existing or {}).get("source_url"),
                "shorts": [], "created_at": _now(), "updated_at": _now(),
                "status": "awaiting_source_media" if not media and not existing else "collecting",
                "extraction_version": VERSION, "notes": notes,
                "collection_name": collection_name, "source_title": source_title,
                "creator": creator or {}}
    _save(path, manifest)
    return manifest


def attach_source_media(registry: DatasetRegistry, batch_id: str, media: str | Path) -> dict:
    """Attach an uploaded local source to a pending manifest; never replace a source."""
    manifest = load_batch(registry, batch_id)
    if manifest.get("source_media") or manifest.get("source_sha256"):
        raise ValueError("batch source media is already assigned")
    path = Path(media).resolve(strict=True)
    if not path.is_file(): raise FileNotFoundError(path)
    manifest["source_media"] = str(path)
    manifest["source_sha256"] = sha256_file(path)
    manifest["status"] = "collecting"
    manifest["updated_at"] = _now()
    _save(_path(registry, batch_id), manifest)
    return manifest


def add_short(registry: DatasetRegistry, *, batch_id: str, short_id: str,
              media: str | Path | None = None, url: str | None = None, origin: str = "unknown",
              platform: str | None = None, views: int | None = None, likes: int | None = None,
              comments: int | None = None, shares: int | None = None, saves: int | None = None,
              uploaded_at: str | None = None, creator: dict | None = None,
              notes: str | None = None, short_job_dir: str | Path | None = None,
              title: str | None = None, origin_detail: str | None = None) -> dict:
    manifest = load_batch(registry, batch_id)
    if not SAFE_ID.fullmatch(short_id): raise ValueError("invalid short_id")
    if any(row["short_id"] == short_id for row in manifest["shorts"]):
        raise ValueError("duplicate short_id in batch")
    if origin not in ORIGINS: raise ValueError("invalid origin")
    if not media and not url: raise ValueError("media or future URL reference is required")
    for name, value in (("views", views), ("likes", likes), ("comments", comments), ("shares", shares), ("saves", saves)):
        if value is not None and (type(value) is not int or value < 0): raise ValueError(f"invalid {name}")
    path = Path(media).resolve(strict=True) if media else None
    if path and not path.is_file(): raise FileNotFoundError(path)
    row = {"short_id": short_id, "media": str(path) if path else None,
           "media_sha256": sha256_file(path) if path else None, "url": url,
           "origin": origin, "origin_detail": origin_detail, "platform": platform, "title": title,
           "performance": {"views": views, "likes": likes, "comments": comments,
                           "shares": shares, "saves": saves, "uploaded_at": uploaded_at, "collected_at": _now()},
           "creator": creator or {}, "notes": notes,
           "short_job_dir": str(Path(short_job_dir).resolve()) if short_job_dir else None,
           "status": "pending" if path else "awaiting_local_media"}
    manifest["shorts"].append(row)
    manifest["updated_at"] = _now()
    _save(_path(registry, batch_id), manifest)
    return row


def _source_record(registry: DatasetRegistry, manifest: dict, source_job_dir: str | Path | None = None) -> dict:
    existing = next((row for row in registry.read("sources") if row["source_id"] == manifest["source_id"]), None)
    if existing: return existing
    if not manifest.get("source_media"):
        raise ValueError("source URL is a reference only; provide local source media before building")
    from ..reverse_edit.media import probe_media
    media = Path(manifest["source_media"])
    if sha256_file(media) != manifest["source_sha256"]: raise ValueError("source media changed after batch creation")
    metadata = probe_media(media)
    job = Path(source_job_dir) if source_job_dir else None
    job_probe: dict = {}
    refs: dict[str, ArtifactRef] = {}
    if job:
        ingest_path = job / "ingest.json"
        if not ingest_path.is_file(): raise ValueError("source job lacks ingest.json; cannot verify artifact identity")
        ingest = json.loads(ingest_path.read_text()).get("data") or {}
        job_media = Path(ingest.get("media_path") or "")
        if not job_media.is_file() or sha256_file(job_media) != manifest["source_sha256"]:
            raise ValueError("source job artifacts do not match batch source media")
        job_probe = ingest.get("probe") or {}
        for name, filename, kind in (
            ("asr", "asr.json", "source_asr"), ("diarization", "diarize.json", "source_diarization"),
            ("semantic_timeline", "source_analysis.json", "source_semantic_analysis"),
            ("scenes", "scenes.json", "source_scenes"), ("camera", "camera.json", "source_camera"),
        ):
            path = job / filename
            if path.is_file(): refs[name] = artifact_ref(path, kind)
    ref = artifact_ref(media, "source_video")
    record = SourceRecord("source_record_v1", manifest["source_id"], ref,
                          metadata["duration_ms"] / 1000, job_probe.get("fps"),
                          [job_probe["width"], job_probe["height"]] if job_probe.get("width") and job_probe.get("height") else None,
                          None, manifest.get("source_url"), refs, _now(),
                          {"batch_id": manifest["batch_id"], "extraction_version": VERSION,
                           "source_job_id": job.name if job else None,
                           "source_identity_id": manifest.get("source_identity_id"),
                           "display_title": manifest.get("source_title"), "creator": manifest.get("creator") or {}})
    registry.append("sources", record)
    registry.register_local_asset(ref, media)
    for name, reference in refs.items():
        filename = {"asr": "asr.json", "diarization": "diarize.json", "semantic_timeline": "source_analysis.json",
                    "scenes": "scenes.json", "camera": "camera.json"}[name]
        registry.register_local_asset(reference, job / filename)
    return record.to_dict()


def _short_record(registry: DatasetRegistry, manifest: dict, item: dict) -> dict:
    existing = next((row for row in registry.read("shorts") if row["short_id"] == item["short_id"]), None)
    if existing:
        if existing["source_id"] != manifest["source_id"] or existing["media"]["sha256"] != item["media_sha256"]:
            raise ValueError("short_id already points to different source/media")
        return existing
    from ..reverse_edit.media import probe_media
    media = Path(item["media"])
    if sha256_file(media) != item["media_sha256"]: raise ValueError("short media changed after batch add")
    ref = artifact_ref(media, "short_video")
    metadata = probe_media(media)
    record = ShortRecord("short_record_v1", item["short_id"], manifest["source_id"], ref,
                         metadata["duration_ms"] / 1000, item["origin"], item.get("platform"),
                         item.get("url"), item["performance"].get("uploaded_at"), None,
                         "batch_pending_analysis", _now(),
                         {"batch_id": manifest["batch_id"], "creator": item.get("creator") or {},
                          "notes": item.get("notes"), "display_title": item.get("title")})
    registry.append("shorts", record)
    registry.register_local_asset(ref, media)
    return record.to_dict()


def _performance(registry: DatasetRegistry, item: dict) -> None:
    raw = item["performance"]
    if not any(raw.get(key) is not None for key in ("views", "likes", "comments", "shares", "saves")):
        return
    identity = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()[:12]
    record_id = f"performance_{item['short_id']}_{identity}"
    if any(row["performance_id"] == record_id for row in registry.read("performance")): return
    record = PerformanceRecord("performance_record_v1", record_id, item["short_id"],
                               item.get("platform") or "unknown", raw["collected_at"], raw.get("uploaded_at"),
                               None, raw.get("views"), raw.get("likes"), raw.get("comments"), raw.get("shares"),
                               raw.get("saves"), item.get("creator", {}).get("followers"), None, None, None,
                               {"source": "batch_manifest_raw_metadata", "no_derived_score": True})
    registry.append("performance", record)


def build_batch(registry: DatasetRegistry, batch_id: str, *, source_job_dir: str | Path | None = None,
                generate_asr: bool = False, vocal_isolation: bool = False,
                local_visual: bool = False,
                progress: Callable[[dict[str, Any]], None] | None = None) -> dict:
    """Reuse source caches; per-short failures stay explicit and do not abort peers."""
    from ..reverse_edit.compare import run_compare

    manifest = load_batch(registry, batch_id)
    def emit(short_id: str | None, stage: str, status: str, **extra: Any) -> None:
        if progress: progress({"short_id": short_id, "stage": stage, "status": status, **extra})
    emit(None, "preparing_source", "running")
    source = _source_record(registry, manifest, source_job_dir)
    source_ref = ArtifactRef.from_dict(source["media"])
    source_path = registry.resolve_local_asset(source_ref)
    source_asr = source.get("artifact_refs", {}).get("asr")
    source_asr_path = None
    if source_asr:
        try: source_asr_path = registry.resolve_local_asset(ArtifactRef.from_dict(source_asr))
        except FileNotFoundError: pass
    example_by_short = {row["short_id"]: row for row in registry.read("examples")}
    result_rows = []
    cache_dir = registry.root / "batch_cache"
    for item in manifest["shorts"]:
        result = {"short_id": item["short_id"], "origin": item["origin"], "status": "pending"}
        if not item.get("media"):
            result.update(status="awaiting_local_media", warning="URL download is not implemented")
            result_rows.append(result)
            emit(item["short_id"], "awaiting_local_media", "partial", warning=result["warning"])
            continue
        try:
            emit(item["short_id"], "preparing", "running")
            _short_record(registry, manifest, item)
            _performance(registry, item)
            if item["short_id"] in example_by_short:
                example = TrainingExample.from_dict(example_by_short[item["short_id"]])
                result["status"] = "reused_example"
            else:
                output = registry.root / "batches" / batch_id / "analysis" / item["short_id"] / "reverse_edit_analysis_v1.json"
                if not output.is_file():
                    output.parent.mkdir(parents=True, exist_ok=True)
                    emit(item["short_id"], "reverse_alignment", "running")
                    run_compare(source_path=source_path, short_path=item["media"], output_path=output,
                                source_id=manifest["source_id"], short_id=item["short_id"],
                                source_job_dir=source_job_dir,
                                short_job_dir=item.get("short_job_dir"),
                                source_asr_path=source_asr_path,
                                source_artifact_dir=cache_dir, short_artifact_dir=cache_dir,
                                generate_asr=generate_asr, vocal_isolation=vocal_isolation,
                                local_visual=local_visual)
                emit(item["short_id"], "dataset_example", "running")
                example = build_example_from_artifacts(registry=registry, source_id=manifest["source_id"],
                                                       short_id=item["short_id"], reverse_edit_path=output)
                result["status"] = "built"
            result["example_id"] = example.example_id
            result["alignment_status"] = example.source_alignment.status
            result["verified_removals"] = sum(g.classification == "verified_removed_gap"
                                              for g in example.source_alignment.gaps)
            result["unresolved_evidence"] = len(example.source_alignment.abstentions)
            result["visual_dna"] = bool(example.visual_dna.framing or example.visual_dna.motion or
                                        example.visual_dna.cuts or example.visual_dna.graphics)
            result["audio_dna"] = bool(example.audio_dna.speech or example.audio_dna.music or example.audio_dna.sfx)
            result["caption_dna"] = bool(example.caption_dna.base_color or example.caption_dna.words_per_phrase)
            result["evidence_status"] = ("complete" if example.source_alignment.status in {"aligned", "known_generation"}
                                          and result["visual_dna"] and result["audio_dna"] and result["caption_dna"]
                                          else "partial")
            emit(item["short_id"], "complete", result["evidence_status"],
                 alignment_status=result["alignment_status"],
                 visual_dna=result["visual_dna"], audio_dna=result["audio_dna"],
                 caption_dna=result["caption_dna"])
        except (FileNotFoundError, ValueError, RuntimeError, OSError) as error:
            result.update(status="failed", warning=str(error))
            emit(item["short_id"], "failed", "failed", warning=str(error))
        result_rows.append(result)
    complete = bool(result_rows) and all(row["status"] in {"built", "reused_example"} for row in result_rows)
    manifest["status"] = "built" if complete else "partial"
    manifest["updated_at"] = _now()
    for item, result in zip(manifest["shorts"], result_rows): item["status"] = result["status"]
    _save(_path(registry, batch_id), manifest)
    available = [row for row in result_rows if row["status"] in {"built", "reused_example"}]
    summary = {"schema_version": "dataset_batch_summary_v1", "batch_id": batch_id,
               "source_id": manifest["source_id"], "status": manifest["status"],
               "shorts_total": len(result_rows), "shorts_ingested": len(available),
               "aligned": sum(row.get("alignment_status") == "aligned" for row in available),
               "failed_alignment": sum(row.get("alignment_status") != "aligned" for row in available),
               "visual_dna_coverage": sum(row.get("visual_dna", False) for row in available),
               "audio_dna_coverage": sum(row.get("audio_dna", False) for row in available),
               "caption_dna_coverage": sum(row.get("caption_dna", False) for row in available),
               "verified_removals": sum(row.get("verified_removals", 0) for row in available),
               "unresolved_evidence": sum(row.get("unresolved_evidence", 0) for row in available),
               "origins": {origin: sum(row["origin"] == origin for row in result_rows)
                           for origin in sorted({row["origin"] for row in result_rows})},
               "performance_metadata_coverage": sum(any(item["performance"].get(key) is not None
                                                        for key in ("views", "likes", "comments", "shares", "saves"))
                                                    for item in manifest["shorts"]),
               "shorts": result_rows, "updated_at": _now()}
    directory = _path(registry, batch_id).parent
    _save(directory / "batch_summary.json", summary)
    lines = [f"# Dataset batch {batch_id}", "", f"Source: {manifest['source_id']}",
             f"Status: {summary['status']}",
             f"Shorts ingested: {summary['shorts_ingested']}/{summary['shorts_total']}",
             f"Aligned: {summary['aligned']}",
             f"Failed alignment: {summary['failed_alignment']}",
             f"Visual / audio / caption DNA: {summary['visual_dna_coverage']} / "
             f"{summary['audio_dna_coverage']} / {summary['caption_dna_coverage']}",
             f"Verified removals: {summary['verified_removals']}",
             f"Unresolved evidence: {summary['unresolved_evidence']}", "",
             "| Short | Origin | Result | Alignment |", "| --- | --- | --- | --- |"]
    lines += [f"| {row['short_id']} | {row['origin']} | {row['status']} | {row.get('alignment_status', '—')} |"
              for row in result_rows]
    (directory / "batch_summary.md").write_text("\n".join(lines) + "\n")
    return summary
