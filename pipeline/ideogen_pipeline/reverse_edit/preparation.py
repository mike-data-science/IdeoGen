"""Persistent, cacheable signatures and conservative reuse of job evidence."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from .media import cheap_short_analysis, probe_media
from .signatures import AssetSignature, words_from_segments

def _cache_temp(path, value):
    encoded=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'w') as stream:
            stream.write(encoded);stream.flush();os.fsync(stream.fileno())
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return Path(name)


def _publish_cache(temp, path):
    os.link(temp,path)  # Exclusive atomic publication; never replace an existing cache.
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)


SIGNATURE_ARTIFACT_VERSION = "source_signature_v1"
ASR_ARTIFACT_VERSION = "reverse_asr_v1"


def file_fingerprint(path: str | Path) -> dict[str, Any]:
    """Cheap cache identity: metadata plus bounded head/tail samples."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as media:
        digest.update(media.read(65536))
        if stat.st_size > 65536:
            media.seek(max(0, stat.st_size - 65536))
            digest.update(media.read(65536))
    return {"path": str(path), "size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns,
            "sample_sha256": digest.hexdigest()}


def _checkpoint(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    data = payload.get("data", payload)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid checkpoint data: {path}")
    return data


def _job_matches(job_dir: Path, media_path: Path) -> bool:
    ingest_path = job_dir / "ingest.json"
    if not ingest_path.exists():
        return False
    ingest = _checkpoint(ingest_path)
    value = ingest.get("media_path")
    if not value:
        return False
    ingested = Path(value)
    if not ingested.is_absolute():
        ingested = job_dir / ingested
    if ingested.resolve() == media_path.resolve():
        return True
    if ingested.exists():
        left, right = file_fingerprint(ingested), file_fingerprint(media_path)
        return left["size_bytes"] == right["size_bytes"] and left["sample_sha256"] == right["sample_sha256"]
    return False


@dataclass
class PreparedAsset:
    signature: AssetSignature
    signature_path: Path
    cache_hit: bool
    transcript_segments: list[dict[str, Any]]
    short_analysis: dict[str, Any] | None
    warnings: list[str]
    analysis_path: Path | None = None
    asr_path: Path | None = None
    asr_cache_hit: bool = False
    asr_data: dict[str, Any] | None = None


def _asr_data(path: Path, media_path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if payload.get("schema_version") == ASR_ARTIFACT_VERSION:
        if payload.get("media_fingerprint") != file_fingerprint(media_path):
            raise ValueError(f"ASR artifact belongs to different media: {path}")
        data = payload.get("data")
    else:
        if not _job_matches(path.parent, media_path):
            raise ValueError(f"ASR checkpoint cannot be verified against media: {path}")
        data = payload.get("data", payload)
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError(f"Invalid ASR artifact: {path}")
    return data


def prepare_asr_artifact(*, media_path: Path, artifact_dir: Path,
                         verified_job: Path | None, explicit_path: str | Path | None,
                         generate: bool, progress=None) -> tuple[Path | None, dict[str, Any] | None, bool]:
    """Reuse exact-media ASR or invoke IDEOGEN's existing AsrStage once."""
    from ..asr.stage import ASR_MODEL, AsrStage

    if explicit_path:
        path = Path(explicit_path).resolve(strict=True)
        return path, _asr_data(path, media_path), True
    job_asr = verified_job / "asr.json" if verified_job else None
    if job_asr and job_asr.exists():
        return job_asr, _asr_data(job_asr, media_path), True
    identity = file_fingerprint(media_path)
    key = {"media": identity, "model": ASR_MODEL, "stage_schema_version": AsrStage.schema_version,
           "artifact_version": ASR_ARTIFACT_VERSION}
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]
    path = artifact_dir / "reverse_edit" / "asr" / f"asr_{digest}.{ASR_ARTIFACT_VERSION}.json"
    if path.exists():
        payload = json.loads(path.read_text())
        if payload.get("cache_key") != key:
            raise ValueError(f"ASR cache metadata mismatch: {path}")
        return path, _asr_data(path, media_path), True
    if not generate:
        return None, None, False
    path.parent.mkdir(parents=True, exist_ok=True)
    # The adapter supplies only the StageContext fields AsrStage actually uses.
    # No job is created and no other Analyzer stages are run.
    ctx = SimpleNamespace(
        prior={"ingest": {"audio_path": str(media_path)}}, job_dir=path.parent,
        settings=SimpleNamespace(asr_model=ASR_MODEL),
        emit=lambda fraction, message: progress(fraction, message) if progress else None,
    )
    data = AsrStage().run(ctx)
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError("IDEOGEN ASR stage returned no transcript segments")
    try:
        whisperx_version = metadata.version("whisperx")
    except metadata.PackageNotFoundError:
        whisperx_version = None
    payload = {"stage": "asr", "schema_version": ASR_ARTIFACT_VERSION,
               "created_at": datetime.now(timezone.utc).isoformat(),
               "media_fingerprint": identity, "cache_key": key,
               "provenance": {"source": "detector", "implementation": "ideogen_pipeline.asr.stage.AsrStage",
                              "stage_schema_version": AsrStage.schema_version,
                              "model": data.get("model"), "language": data.get("language"),
                              "whisperx_version": whisperx_version},
               "data": data}
    temp = _cache_temp(path,payload)
    try:
        try:
            _publish_cache(temp, path)
        except FileExistsError:
            return path, _asr_data(path, media_path), True
    finally:
        temp.unlink(missing_ok=True)
    return path, data, False


def prepare_asset(*, media_path: str | Path, asset_id: str, role: str, artifact_dir: str | Path,
                  job_dir: str | Path | None = None, asr_path: str | Path | None = None,
                  include_visual: bool = True, generate_asr: bool = False,
                  asr_progress=None) -> PreparedAsset:
    """Prepare one source/short; ASR runs only when explicitly requested."""
    if role not in {"source", "short"} or not asset_id:
        raise ValueError("role must be source or short and asset_id must be nonempty")
    path = Path(media_path).resolve(strict=True)
    warnings = []
    verified_job = Path(job_dir).resolve() if job_dir else None
    if verified_job and not _job_matches(verified_job, path):
        warnings.append("job_ingest_does_not_match_media; job ASR/analysis ignored")
        verified_job = None
    transcript_file, asr_data, asr_cached = prepare_asr_artifact(
        media_path=path, artifact_dir=Path(artifact_dir), verified_job=verified_job,
        explicit_path=asr_path, generate=generate_asr, progress=asr_progress)
    segments = (asr_data.get("segments") or []) if asr_data else []
    if not isinstance(segments, list):
        raise ValueError("ASR segments must be a list")
    if not transcript_file:
        warnings.append("asr_unavailable; no ASR/model run was started")
    source_analysis_path = verified_job / "source_analysis.json" if verified_job else None
    analysis = (_checkpoint(source_analysis_path) if source_analysis_path and source_analysis_path.exists() else None)
    if role == "short" and analysis is None:
        warnings.append("short_visual_semantics_ocr_unavailable; scene detection only")
    speaker_ref = verified_job / "diar_embeddings.npy" if verified_job else None
    if speaker_ref and not speaker_ref.exists():
        speaker_ref = None
    identity = file_fingerprint(path)
    asr_identity = file_fingerprint(transcript_file) if transcript_file else None
    key = {"version": SIGNATURE_ARTIFACT_VERSION, "role": role, "asset_id": asset_id,
           "media": identity, "asr": asr_identity, "include_visual": include_visual}
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]
    directory = Path(artifact_dir) / "reverse_edit" / "signatures"
    signature_path = directory / f"{role}_{digest}.{SIGNATURE_ARTIFACT_VERSION}.json"
    if signature_path.exists():
        envelope = json.loads(signature_path.read_text())
        if envelope.get("schema_version") != SIGNATURE_ARTIFACT_VERSION or envelope.get("input_fingerprint") != key:
            raise ValueError(f"Signature cache artifact mismatches requested media: {signature_path}")
        return PreparedAsset(AssetSignature.from_dict(envelope["signature"]), signature_path,
                             True, segments, analysis, warnings,
                             analysis_path=source_analysis_path if analysis is not None else None,
                             asr_path=transcript_file, asr_cache_hit=asr_cached, asr_data=asr_data)
    prior_signature = None
    if directory.exists():
        for candidate in directory.glob(f"{role}_*.{SIGNATURE_ARTIFACT_VERSION}.json"):
            prior = json.loads(candidate.read_text())
            prior_key = prior.get("input_fingerprint") or {}
            if all(prior_key.get(field) == key[field] for field in ("version", "role", "asset_id", "media", "include_visual")):
                prior_signature = AssetSignature.from_dict(prior["signature"])
                break
    if prior_signature:
        signature = AssetSignature.from_dict({**prior_signature.to_dict(),
            "transcript_words": words_from_segments(segments),
            "transcript_artifact_ref": str(transcript_file) if transcript_file else None,
            "speaker_embedding_ref": str(speaker_ref) if speaker_ref else None,
            "provenance": {**prior_signature.provenance,
                           "asr_reused": asr_cached, "asr_model": (asr_data or {}).get("model"),
                           "asr_language": (asr_data or {}).get("language")}})
    else:
        metadata = probe_media(path)
        signature = AssetSignature.from_asset(
            asset_id=asset_id, duration_ms=metadata["duration_ms"],
            media_kind="video" if metadata["has_video"] else "audio",
            audio_path=path if metadata["has_audio"] else None,
            visual_path=path if metadata["has_video"] and include_visual else None,
            transcript_segments=segments,
            transcript_artifact_ref=str(transcript_file) if transcript_file else None,
            speaker_embedding_ref=str(speaker_ref) if speaker_ref else None,
            provenance={"source": "detector", "audio_method": "ffmpeg-8khz-250ms-spectral-v1" if metadata["has_audio"] else None,
                        "visual_method": "opencv-dhash-250ms-v1" if metadata["has_video"] and include_visual else None,
                        "asr_reused": asr_cached, "asr_model": (asr_data or {}).get("model"),
                        "asr_language": (asr_data or {}).get("language"),
                        "speaker_embedding_reused": False, "media_fingerprint": identity},
        )
    envelope = {"schema_version": SIGNATURE_ARTIFACT_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "input_fingerprint": key, "signature": signature.to_dict(),
                "evidence_availability": {"audio": bool(signature.audio_frames),
                                          "asr": bool(segments), "visual_hashes": bool(signature.visual_hashes),
                                          "speaker_embedding_reference": bool(speaker_ref)}}
    directory.mkdir(parents=True, exist_ok=True)
    temp = _cache_temp(signature_path,envelope)
    try:
        try:
            _publish_cache(temp, signature_path)
        except FileExistsError:
            existing = json.loads(signature_path.read_text())
            if existing.get("input_fingerprint") != key:
                raise ValueError(f"Conflicting signature artifact: {signature_path}")
            return PreparedAsset(AssetSignature.from_dict(existing["signature"]), signature_path,
                                 True, segments, analysis, warnings,
                                 analysis_path=source_analysis_path if analysis is not None else None,
                                 asr_path=transcript_file, asr_cache_hit=asr_cached, asr_data=asr_data)
    finally:
        temp.unlink(missing_ok=True)
    return PreparedAsset(signature, signature_path, False, segments, analysis, warnings,
                         analysis_path=source_analysis_path if analysis is not None else None,
                         asr_path=transcript_file, asr_cache_hit=asr_cached, asr_data=asr_data)


def prepare_short_observations(*, prepared: PreparedAsset, media_path: str | Path,
                               artifact_dir: str | Path) -> tuple[dict[str, Any], Path, bool]:
    """Reuse job analysis or cache model-free scene boundaries for a short."""
    if prepared.short_analysis is not None:
        assert prepared.analysis_path is not None
        return prepared.short_analysis, prepared.analysis_path, True
    identity = file_fingerprint(media_path)
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:20]
    artifact = Path(artifact_dir) / "reverse_edit" / f"short_{digest}.short_observations_v1.json"
    if artifact.exists():
        envelope = json.loads(artifact.read_text())
        if envelope.get("schema_version") != "short_observations_v1" or envelope.get("media_fingerprint") != identity:
            raise ValueError(f"Short observation cache mismatch: {artifact}")
        return envelope["analysis"], artifact, True
    analysis = cheap_short_analysis(media_path)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    temp = artifact.with_name(artifact.name + f".{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps({"schema_version": "short_observations_v1",
                                    "created_at": datetime.now(timezone.utc).isoformat(),
                                    "media_fingerprint": identity,
                                    "duration_ms": prepared.signature.duration_ms,
                                    "analysis": analysis}, ensure_ascii=False, indent=2) + "\n")
        try:
            os.link(temp, artifact)
        except FileExistsError:
            envelope = json.loads(artifact.read_text())
            if envelope.get("media_fingerprint") != identity:
                raise ValueError(f"Conflicting short observation cache: {artifact}")
            return envelope["analysis"], artifact, True
    finally:
        temp.unlink(missing_ok=True)
    return analysis, artifact, False
