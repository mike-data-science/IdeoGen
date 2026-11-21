"""Adapt one already-selected Clip Selection v2 candidate to PlannerInput v1.

ScoreStage's `data.clips[]` retains `candidate_id`, `story_id`, `start_ms`,
`end_ms`, `semantic_unit_ids`, `hook_unit_id`, setup/context and payoff unit
IDs, completeness, semantic closure confidence, evidence, and provenance.
It adds scoring/presentation fields that are deliberately not copied here.
The candidate has no media or transcript path: `ingest.json` and `diarize.json`
supply those, and `source_analysis.json` supplies existing unit IDs.

`diarize.json` is the word transcript consumed by ScoreStage; no ASR is rerun.
Ingest's source hash identifies file sources. URL jobs use their stable job ID
because ingest does not provide a content hash for them.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from ..file_hash import sha256_file as _hash
from typing import Any

from .contracts import PlannerInput


VERSION = "selected_candidate_input_adapter_v1"
_SEMANTIC_REF_FIELDS = ("semantic_unit_ids", "setup_context_unit_ids",
                        "optional_context_unit_ids", "payoff_reveal_unit_ids")


def _safe_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} is required")
    text = value.strip()
    normalized = text.replace("\\", "/").lower()
    if ("manual_short" in normalized or "/gold/" in f"/{normalized.strip('/')}/"
            or "gold_evaluation" in normalized or "human_correction" in normalized):
        raise ValueError(f"{label} contains Gold/manual edit information")
    return text


def _safe_path(value: str | Path, label: str) -> Path:
    path = Path(_safe_text(str(value), label)).resolve()
    # Path segments make this precise: a normal filename containing "golden"
    # remains valid, while any /gold/ dataset ancestor is rejected.
    if "gold" in (part.lower() for part in path.parts):
        raise ValueError(f"{label} points into a Gold dataset")
    if not path.is_file():
        raise FileNotFoundError(f"{label} does not exist: {path}")
    return path




def _checkpoint(path: Path, stage: str) -> dict[str, Any]:
    envelope = json.loads(path.read_text())
    if envelope.get("stage") != stage or not isinstance(envelope.get("data"), dict):
        raise ValueError(f"{path}: expected {stage} checkpoint with data object")
    return envelope["data"]


def _source_range(candidate: dict, duration_s: float | None) -> list[float]:
    if "start_ms" in candidate or "end_ms" in candidate:
        if "start_ms" not in candidate or "end_ms" not in candidate:
            raise ValueError("candidate needs both start_ms and end_ms")
        start_ms, end_ms = candidate["start_ms"], candidate["end_ms"]
        if (any(isinstance(v, bool) or not isinstance(v, int) for v in (start_ms, end_ms)) or
                start_ms < 0 or end_ms <= start_ms):
            raise ValueError("candidate has invalid source millisecond bounds")
        start, end = start_ms / 1000, end_ms / 1000
        for name, ms in (("start", start_ms), ("end", end_ms)):
            if name in candidate and (isinstance(candidate[name], bool) or
                                      not isinstance(candidate[name], (int, float)) or
                                      not math.isfinite(candidate[name]) or
                                      abs(candidate[name] * 1000 - ms) > 1):
                raise ValueError(f"candidate {name} disagrees with {name}_ms")
    else:
        try:
            start, end = candidate["start"], candidate["end"]
        except KeyError as exc:
            raise ValueError("candidate source start/end are missing") from exc
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in (start, end)) or start < 0 or end <= start):
            raise ValueError("candidate has invalid source second bounds")
    if duration_s is not None:
        if (isinstance(duration_s, bool) or not isinstance(duration_s, (int, float)) or
                not math.isfinite(duration_s) or duration_s <= 0):
            raise ValueError("source duration must be positive and finite")
        if end > duration_s + .001:
            raise ValueError("candidate source range exceeds source duration")
    return [start, end]


def _semantic_refs(candidate: dict) -> list[str]:
    refs = []
    for field in _SEMANTIC_REF_FIELDS:
        values = candidate.get(field) or []
        if not isinstance(values, list):
            raise ValueError(f"candidate {field} must be a list")
        refs.extend(_safe_text(value, field) for value in values)
    if candidate.get("hook_unit_id") is not None:
        refs.append(_safe_text(candidate["hook_unit_id"], "hook_unit_id"))
    return list(dict.fromkeys(refs))


def planner_input_from_candidate(
    candidate: dict[str, Any], *, source_id: str,
    source_media_path: str | Path, source_asr_path: str | Path,
    source_duration_s: float | None = None,
    source_analysis_path: str | Path | None = None,
    selection_stage_path: str | Path | None = None,
    selection_version: str | None = None,
) -> PlannerInput:
    """Convert one selected candidate; callers provide its missing source refs.

    This function does not select, score, expand, transcribe, or persist a plan.
    `source_asr_path` must name the saved source word transcript checkpoint,
    normally the job's `diarize.json` used by Clip Selection/ScoreStage.
    """
    if not isinstance(candidate, dict):
        raise ValueError("candidate must be an object")
    candidate_id = _safe_text(candidate.get("candidate_id"), "candidate_id")
    source_id = _safe_text(source_id, "source_id")
    media_path = _safe_path(source_media_path, "source_media_path")
    asr_path = _safe_path(source_asr_path, "source_asr_path")
    transcript = json.loads(asr_path.read_text())
    if (transcript.get("stage") not in {"asr", "diarize"} or
            not isinstance(transcript.get("data"), dict) or
            not isinstance(transcript["data"].get("segments"), list)):
        raise ValueError("source_asr_path must reference a saved source ASR/diarize checkpoint")
    story_range = _source_range(candidate, source_duration_s)
    story_id = candidate.get("story_id")
    if story_id is None:
        # Legacy selected clips lack a story ID; source+candidate identity is
        # deterministic and never derived from a score or Gold edit.
        key = f"{source_id}:{candidate_id}".encode("utf-8")
        story_id = f"story_{hashlib.sha256(key).hexdigest()[:16]}"
    story_id = _safe_text(story_id, "story_id")
    semantic_refs = _semantic_refs(candidate)
    provenance: dict[str, Any] = {
        "adapter_version": VERSION, "candidate_id": candidate_id,
        "source_asr_sha256": _hash(asr_path),
        "selection_version": selection_version or candidate.get("provenance", {}).get("method") or "unreported",
        "gold_artifacts_read": False,
    }
    # PlannerInput has one flat semantic reference list. Keep the existing
    # candidate's role-to-unit mapping as references, without copying speech.
    provenance["candidate_role_refs"] = {
        "hook_unit_id": candidate.get("hook_unit_id"),
        **{field: candidate.get(field) or [] for field in _SEMANTIC_REF_FIELDS},
    }
    if candidate.get("semantic_closure_confidence") is not None:
        provenance["semantic_closure_confidence"] = candidate["semantic_closure_confidence"]
    if source_analysis_path is not None:
        analysis_path = _safe_path(source_analysis_path, "source_analysis_path")
        stage=json.loads(analysis_path.read_text()).get("stage")
        if stage not in {"source_analysis","clipping_evidence"}:raise ValueError("source semantics checkpoint required")
        analysis = _checkpoint(analysis_path, stage)
        semantics = analysis.get("story_semantics") or {}
        known_ids = {unit.get("semantic_unit_id") for unit in semantics.get("semantic_units") or []}
        if any(ref not in known_ids for ref in semantic_refs):
            raise ValueError("candidate semantic references are absent from source analysis")
        if candidate.get("story_id") and not any(
                item.get("story_id") == story_id for item in semantics.get("story_segments") or []):
            raise ValueError("candidate story_id is absent from source analysis")
        provenance["source_analysis_ref"] = str(analysis_path)
    if selection_stage_path is not None:
        selection_path = _safe_path(selection_stage_path, "selection_stage_path")
        selection = _checkpoint(selection_path, "score")
        selected = next((item for item in selection.get("clips") or []
                         if item.get("candidate_id") == candidate_id), None)
        if selected is None:
            raise ValueError("candidate is absent from selected score clips")
        if _source_range(selected, source_duration_s) != story_range:
            raise ValueError("candidate range differs from selected score clip")
        for field in ("story_id", "hook_unit_id", *_SEMANTIC_REF_FIELDS):
            if candidate.get(field) != selected.get(field):
                raise ValueError(f"candidate {field} differs from selected score clip")
        provenance["selection_stage_ref"] = str(selection_path)
        provenance["selection_stage_sha256"] = _hash(selection_path)
        provenance["selection_version"] = selection.get("scoring_config_version") or provenance["selection_version"]
    result = PlannerInput(
        schema_version=PlannerInput.VERSION, source_id=source_id,
        source_media_path=str(media_path), source_asr_path=str(asr_path),
        story_id=story_id, story_source_range=story_range,
        semantic_unit_refs=semantic_refs, provenance=provenance,
    )
    # Guard the serialized boundary as well as individual inputs. The adapter
    # copies only source references and deliberately omits transcript, score,
    # manual-edit and render fields carried by some candidate dictionaries.
    serialized = json.dumps(result.to_dict(), ensure_ascii=False).lower().replace("\\", "/")
    if "/gold/" in serialized or "manual_short" in serialized or "gold_evaluation" in serialized or "human_correction" in serialized:
        raise ValueError("PlannerInput contains Gold/manual edit information")
    return result


def planner_input_from_job_candidate(candidate: dict[str, Any], job_dir: str | Path) -> PlannerInput:
    """Resolve the four existing job checkpoints for one selected candidate."""
    job_dir = Path(job_dir).resolve()
    ingest_path = job_dir / "ingest.json"
    ingest = _checkpoint(ingest_path, "ingest")
    media_value = ingest.get("media_path")
    if not isinstance(media_value, str) or not media_value:
        raise ValueError("ingest checkpoint has no source media path")
    media_path = Path(media_value)
    if not media_path.is_absolute():
        media_path = job_dir / media_path
    source_hash = ingest.get("source_hash")
    source_id = f"source_{_safe_text(source_hash, 'source_hash')}" if source_hash else f"job_{_safe_text(job_dir.name, 'job_id')}"
    return planner_input_from_candidate(
        candidate, source_id=source_id, source_media_path=media_path,
        source_asr_path=job_dir / "diarize.json",
        source_duration_s=(ingest.get("probe") or {}).get("duration_sec"),
        source_analysis_path=job_dir / ("source_analysis.json" if (job_dir / "source_analysis.json").is_file() else "clipping_evidence.json"),
        selection_stage_path=job_dir / "score.json",
    )
