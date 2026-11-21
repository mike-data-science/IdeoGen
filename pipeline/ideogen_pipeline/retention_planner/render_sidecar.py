"""Explicit PlannerDecision v1 -> EditTimeline v1 -> renderer sidecar.

Only a fully safe selected primary is rendered. Fallback is recorded, never
executed. This module is not imported by the normal ScoreStage/RenderStage.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from ..file_hash import sha256_file as _hash

from .. import edit_timeline, generation_config
from ..captions import ass as ass_mod
from ..edits.timeline import TimeRemap
from ..render import ffmpeg_bin, renderer
from .adapters import planner_plan_from_safety_plan
from .contracts import PlannerDecision, PlannerInput, RenderRoute
from .planner_safety_pass_v1 import inspect as safety_inspect

VERSION = "planner_decision_render_sidecar_v1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def _write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")




def _no_gold(path: Path, label: str) -> None:
    if "gold" in (part.lower() for part in path.parts) or "manual_short" in str(path).lower():
        raise ValueError(f"{label} must not reference Gold/manual edit data")


def _checkpoint(job_dir: Path, stage: str) -> dict:
    path = job_dir / f"{stage}.json"
    if not path.is_file():
        raise FileNotFoundError(f"required job artifact is missing: {path}")
    doc = _read(path)
    if doc.get("stage") != stage or not isinstance(doc.get("data"), dict):
        raise ValueError(f"invalid {stage} job checkpoint: {path}")
    return doc["data"]


def _source_inputs(decision_path: Path, job_dir: Path, decision: PlannerDecision) -> tuple[PlannerInput, Path, Path, dict]:
    input_path = decision_path.parent / "planner_input.json"
    if not input_path.is_file():
        raise FileNotFoundError(f"PlannerInput artifact is missing: {input_path}")
    planner_input = PlannerInput.from_dict(_read(input_path))
    if planner_input.story_id != decision.story_id:
        raise ValueError("PlannerInput story differs from PlannerDecision")
    media_path = Path(planner_input.source_media_path).resolve()
    asr_path = Path(planner_input.source_asr_path).resolve()
    _no_gold(media_path, "source media")
    _no_gold(asr_path, "source ASR")
    if not media_path.is_file():
        raise FileNotFoundError(f"source media is missing: {media_path}")
    if not asr_path.is_file():
        raise FileNotFoundError(f"source transcript is missing: {asr_path}")
    if asr_path != (job_dir / "diarize.json").resolve():
        raise ValueError("PlannerInput source ASR does not belong to the supplied job")
    expected_asr_hash = planner_input.provenance.get("source_asr_sha256")
    if expected_asr_hash and _hash(asr_path) != expected_asr_hash:
        raise ValueError("source transcript changed after planning")
    ingest = _checkpoint(job_dir, "ingest")
    saved_media = Path(ingest.get("media_path") or "")
    if not saved_media.is_absolute():
        saved_media = job_dir / saved_media
    if saved_media.resolve() != media_path:
        raise ValueError("PlannerInput source media differs from job ingest")
    probe = ingest.get("probe") or {}
    width, height = probe.get("width"), probe.get("height")
    if (not isinstance(width, int) or not isinstance(height, int) or
            isinstance(width, bool) or isinstance(height, bool) or width <= 0 or height <= 0):
        raise ValueError("job ingest has no valid source video dimensions")
    asr = _checkpoint(job_dir, "diarize")
    if not isinstance(asr.get("segments"), list) or not asr["segments"]:
        raise ValueError("job transcript has no source segments")
    return planner_input, media_path, asr_path, {"width": width, "height": height,
                                                 "segments": asr["segments"],
                                                 "source_hash": ingest.get("source_hash")}


def _decision_inputs(decision_path: Path) -> tuple[PlannerDecision, Path, Path, str]:
    if not decision_path.is_file():
        raise FileNotFoundError(f"PlannerDecision is missing: {decision_path}")
    decision = PlannerDecision.from_dict(_read(decision_path))
    if decision.review_status != "primary_review_candidate" or decision.selected_safety_status != "safe":
        raise ValueError("selected variant is not a fully safe primary review candidate")
    if not all((decision.fallback_variant_id, decision.fallback_plan_path, decision.fallback_plan_hash)):
        raise ValueError("safe fallback metadata is missing from PlannerDecision")
    plan_path, fallback_path = Path(decision.selected_plan_path).resolve(), Path(decision.fallback_plan_path).resolve()
    _no_gold(plan_path, "selected plan")
    _no_gold(fallback_path, "fallback plan")
    for label, path, expected in (("selected plan", plan_path, decision.selected_plan_hash),
                                  ("fallback plan", fallback_path, decision.fallback_plan_hash)):
        if not path.is_file():
            raise FileNotFoundError(f"{label} is missing: {path}")
        if _hash(path) != expected:
            raise ValueError(f"{label} hash differs from PlannerDecision")
    variant_name = decision.selected_variant_id.rsplit(":", 1)[-1]
    if decision.input_hashes.get(variant_name) != decision.selected_plan_hash:
        raise ValueError("selected plan hash disagrees with decision input provenance")
    return decision, plan_path, fallback_path, variant_name


def _safety(plan_path: Path, asr_path: Path, variant_name: str) -> dict:
    _, report = safety_inspect(plan_path, asr_path)
    summary = {"gate_decision": report["gate_decision"],
               "current_opening_decision": report["current_opening_decision"]["decision"],
               "cut_decisions": [item["decision"] for item in report["cut_decisions"]],
               "selected_alternate_decision": None}
    if variant_name == "alternate_opening":
        alternate = report.get("alternate_opening_decision")
        summary["selected_alternate_decision"] = alternate.get("decision") if alternate else None
        summary["selected_alternate_source_s"] = alternate.get("source_s") if alternate else None
    return summary


def _route(decision_path: Path, decision: PlannerDecision, safety: dict | None, *,
           status: str, timeline: Path | None = None, video: Path | None = None,
           validation: Path | None = None, started: str, error: str | None = None,
           source_job: Path) -> RenderRoute:
    return RenderRoute(
        schema_version=RenderRoute.VERSION,
        route_id=f"{decision.story_id}:{decision.selected_variant_id.rsplit(':', 1)[-1]}:route_v1",
        decision_path=str(decision_path), decision_hash=_hash(decision_path),
        selected_variant_id=decision.selected_variant_id,
        selected_plan_path=decision.selected_plan_path, selected_plan_hash=decision.selected_plan_hash,
        fallback_variant_id=decision.fallback_variant_id,
        fallback_plan_path=decision.fallback_plan_path, fallback_plan_hash=decision.fallback_plan_hash,
        pre_render_safety=safety, timeline_output_path=str(timeline) if timeline else None,
        render_output_path=str(video) if video else None,
        renderer_validation_path=str(validation) if validation else None,
        status=status,
        provenance={"sidecar_version": VERSION, "source_job_dir": str(source_job),
                    "timeline_sha256": _hash(timeline) if timeline and timeline.is_file() else None,
                    "started_at_utc": started, "finished_at_utc": _now(),
                    "fallback_executed": False, "error": error,
                    "gold_artifacts_read": False},
    )


def run_render_sidecar(*, decision_path: str | Path, job_dir: str | Path,
                       output_dir: str | Path) -> RenderRoute:
    """Render only the frozen, fully safe selected primary; never use fallback."""
    decision_path, job_dir, output_dir = (Path(decision_path).resolve(),
                                          Path(job_dir).resolve(), Path(output_dir).resolve())
    for label, path in (("decision", decision_path), ("job", job_dir), ("output", output_dir)):
        _no_gold(path, label)
    if output_dir.exists():
        raise FileExistsError(f"render sidecar output already exists: {output_dir}")
    decision, plan_path, _, variant_name = _decision_inputs(decision_path)
    planner_input, media_path, asr_path, source = _source_inputs(decision_path, job_dir, decision)
    plan_asr = Path(_read(plan_path).get("generation_inputs", {}).get("source_asr") or "").resolve()
    _no_gold(plan_asr, "selected plan ASR")
    if plan_asr != asr_path:
        raise ValueError("selected plan ASR differs from PlannerInput source transcript")
    canonical = planner_plan_from_safety_plan(plan_path)
    if (canonical.story_id != decision.story_id or canonical.source_id != planner_input.source_id or
            canonical.source_story_range != planner_input.story_source_range):
        raise ValueError("selected plan identity or source window differs from PlannerInput")
    if canonical.reorder_candidates:
        raise ValueError("executable reorders are not supported by this v1 render route")
    ranges = [tuple(span) for span in canonical.retained_source_spans]
    for cut in canonical.removal_candidates:
        left, right = cut["source_s"]
        if any(min(right, end) > max(left, start) + .001 for start, end in ranges):
            raise ValueError("selected removal candidate overlaps retained source material")
    remap = TimeRemap(ranges)
    if abs(remap.output_duration - canonical.planned_duration_s) > .002:
        raise ValueError("selected plan duration differs from retained source spans")
    started = _now()
    output_dir.mkdir(parents=True)
    route_path = output_dir / "render_route.json"
    try:
        safety = _safety(plan_path, asr_path, variant_name)
    except Exception as exc:
        aborted = _route(decision_path, decision, None, status="aborted_before_render",
                         started=started, error=str(exc), source_job=job_dir)
        _write(route_path, aborted.to_dict())
        raise
    if (safety["gate_decision"] != "safe" or safety["current_opening_decision"] != "safe" or
            any(item != "safe" for item in safety["cut_decisions"]) or
            (variant_name == "alternate_opening" and
             (safety["selected_alternate_decision"] != "safe" or
              not safety["selected_alternate_source_s"] or
              abs(safety["selected_alternate_source_s"][0] - ranges[0][0]) > .02))):
        aborted = _route(decision_path, decision, safety, status="aborted_before_render",
                         started=started, error="pre-render Safety Pass is not safe",
                         source_job=job_dir)
        _write(route_path, aborted.to_dict())
        raise ValueError("pre-render Safety Pass is not safe; fallback recorded but not rendered")

    words = [{"word": word["word"], "start": word["start"], "end": word["end"]}
             for segment in source["segments"] for word in segment.get("words", [])
             if isinstance(word.get("start"), (int, float)) and isinstance(word.get("end"), (int, float))
             and word["end"] > word["start"]]
    caption_words = [ass_mod.Word(text=item["word"], start=item["start"], end=item["end"])
                     for item in remap.remap_words(words)]
    width, height = source["width"], source["height"]
    crop_width = min(width, int(height * 9 / 16) // 2 * 2)
    crop_x = (width - crop_width) // 4 * 2
    trajectory = {"fps": 30, "frames": [[crop_x, 0, crop_width, height]],
                  "method": "static_center_9_16_no_tracking"}
    config = generation_config.system_default_config()
    config["camera"].update({"enabled": False, "speaker_tracking": False})
    config["camera"]["punch"]["enabled"] = False
    config["captions"].update({"enabled": True, "preset_id": "minimal", "words_per_phrase": 5})
    config["user_overrides"] = {"media_fit": "fill",
                                "caption_settings": {"mode": "single-line", "size": 16,
                                                     "text": "#ffffff", "active": "#ffffff",
                                                     "font": "Archivo Black", "align": "center"},
                                "positions": {"caption": {"x": 50, "y": 78}}}
    removed = [{"start": item["source_s"][0], "end": item["source_s"][1],
                "reason": item.get("category"), "plan_candidate_id": item.get("candidate_id"),
                "audio_crossfade_ms": 40, "provenance": VERSION}
               for item in canonical.removal_candidates]
    timeline = edit_timeline.resolve_timeline(
        config=config, media_path=str(media_path), clip_start=ranges[0][0],
        clip_end=ranges[-1][1], retained_ranges=ranges, words=caption_words,
        events=[], trajectory=trajectory, source_job_id=job_dir.name,
        generation_run_id=f"{decision.story_id}:experimental_render_v1",
        created_at=time.time(), candidate_id=decision.selected_variant_id,
        executed_removals=removed, source_width=width, source_height=height)
    timeline["experimental_provenance"] = {
        "decision_path": str(decision_path), "decision_sha256": _hash(decision_path),
        "selected_plan_path": str(plan_path), "selected_plan_sha256": decision.selected_plan_hash,
        "source_asr_path": str(asr_path), "planned_duration_s": canonical.planned_duration_s,
        "source_hash": source["source_hash"],
        "variant_id": decision.selected_variant_id, "gold_artifacts_read": False,
    }
    expected = [[round(a * 1000), round(b * 1000)] for a, b in ranges]
    if (timeline["edit_decisions"]["retained_ranges_ms"] != expected or
            timeline["duration_ms"] != round(canonical.planned_duration_s * 1000)):
        raise ValueError("canonical EditTimeline changed selected plan timing")
    if any(timeline["tracks"][track] for track in ("headline", "logo", "overlay", "broll", "music", "sfx")):
        raise ValueError("unexpected presentation track in experimental EditTimeline")
    timeline_path, video_path, validation_path = (output_dir / "edit_timeline.json",
                                                  output_dir / "render.mp4",
                                                  output_dir / "render_validation.json")
    edit_timeline.save_timeline(timeline, timeline_path)
    ass_path = None
    if ffmpeg_bin.supports_captions():
        ass_path = output_dir / "captions.ass"
        ass_path.write_text(ass_mod.build_ass(caption_words, [], preset_name="minimal", emoji_ok=False,
                                              style=timeline["tracks"]["captions"][0]["style"]))
    try:
        renderer.render_timeline(timeline, video_path, ass_path, ass_mod.FONTS_DIR, timeout=3600)
        check = renderer.verify_output(video_path, remap.output_duration)
    except Exception as exc:
        failed = _route(decision_path, decision, safety, status="render_verification_failed",
                        timeline=timeline_path, video=video_path if video_path.is_file() else None,
                        started=started, error=str(exc), source_job=job_dir)
        _write(route_path, failed.to_dict())
        raise
    validation = {"schema_version": "retention_planner_render_validation_v1",
                  "sidecar_version": VERSION, "planned_duration_s": canonical.planned_duration_s,
                  "retained_source_spans": [list(item) for item in ranges],
                  "executed_cut_count": len(removed), "executed_cuts": [item["source_s"] for item in canonical.removal_candidates],
                  "caption_word_count": len(caption_words),
                  "caption_status": "source_asr_remapped_and_burned" if ass_path else "renderer_libass_unavailable",
                  "renderer_fallback": None if ass_path else "captions_unavailable",
                  "renderer_output": check, "av_sync_issue": bool(check["av_sync_delta"] >= .12),
                  "timeline_sha256": _hash(timeline_path), "render_sha256": _hash(video_path),
                  "pre_render_safety": safety}
    _write(validation_path, validation)
    status = "rendered" if check["ok"] else "render_verification_failed"
    route = _route(decision_path, decision, safety, status=status, timeline=timeline_path,
                   video=video_path, validation=validation_path, started=started,
                   error=None if check["ok"] else "renderer output verification failed",
                   source_job=job_dir)
    _write(route_path, route.to_dict())
    if not check["ok"]:
        raise RuntimeError("renderer output verification failed")
    return route


def main() -> None:
    parser = argparse.ArgumentParser(description="Explicit experimental PlannerDecision render sidecar")
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        route = run_render_sidecar(decision_path=args.decision, job_dir=args.job_dir,
                                   output_dir=args.output_dir)
    except (FileNotFoundError, FileExistsError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(route.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
