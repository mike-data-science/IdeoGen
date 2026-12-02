"""Candidate discovery stage.

Clip Selection v2 constructs and ranks candidates from the persisted story
timeline. Older jobs without that evidence retain the interest-curve/window
fallback, so existing artifacts remain resumable.
"""

from __future__ import annotations

import json
import os

from ..artifact_paths import project_artifact, source_artifact
from ..jobs.queue import Stage, StageContext, StageError


def detect_scenes(media_path: str, progress=None) -> list[float]:
    """Scene-change timestamps via PySceneDetect ContentDetector (BSD-3) on
    a downscaled decode. On a static podcast this returns camera cuts; on
    gaming/vlog footage it captures visual pacing."""
    from scenedetect import ContentDetector, open_video
    from scenedetect.scene_manager import SceneManager

    video = open_video(media_path)
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=27.0))
    manager.auto_downscale = True
    manager.detect_scenes(video, show_progress=False)
    return [start.get_seconds() for start, _ in manager.get_scene_list()]


class CandidatesStage(Stage):
    name = "candidates"
    schema_version = 12

    def artifacts_ok(self,ctx,data):
        from .cache_identity import candidate_input_identity
        from .selection import resolve_target_clip_count
        from .clip_plan import selection_policy
        duration=((ctx.prior or {}).get('ingest') or {}).get('probe',{}).get('duration_sec')
        identity=candidate_input_identity(ctx)
        return identity is not None and data.get('input_evidence_identity')==identity and data.get('discovery_windows_enabled',False)==(os.environ.get('IDEOGEN_DISCOVERY_WINDOWS')=='1') and data.get('selection_policy') == selection_policy() and data.get('target_clip_count')==resolve_target_clip_count((ctx.generation_config or {}).get('target_clip_count'),duration)

    def run(self, ctx: StageContext) -> dict:
        import numpy as np
        from .clip_plan import selection_policy

        from . import curve as curve_mod
        from . import windows as windows_mod

        prior = ctx.prior or {}
        from .cache_identity import candidate_input_identity
        input_identity=candidate_input_identity(ctx)
        ingest = prior.get("ingest")
        diarize = prior.get("diarize")
        events = prior.get("events")
        source_analysis = prior.get("source_analysis") or prior.get("clipping_evidence") or {}
        if not (ingest and diarize and events):
            raise StageError("Candidates need ingest + diarize + events outputs.")

        segments = diarize["segments"]
        duration = float(ingest["probe"]["duration_sec"])
        n = int(np.ceil(duration))

        curves_path = project_artifact(ctx.job_dir, events.get("curves_path"))
        if curves_path is None:
            raise StageError("curves.json missing — re-run events.")
        curves = json.loads(curves_path.read_bytes())

        ctx.emit(-1, "Resolving existing scene boundaries…")
        
        scene_times = []
        scene_detector_outcome = "success_no_detections"
        scene_detector_error = None
        scenes_path = ctx.job_dir / "scenes.json"
        if 'clipping_evidence' in prior and not scenes_path.exists():
            scene_detector_outcome = 'unavailable'
        elif scenes_path.exists():
            try:
                scene_times = [float(item) for item in json.loads(scenes_path.read_text())]
                scene_detector_outcome = "success_with_detections" if scene_times else "success_no_detections"
            except (OSError, TypeError, ValueError):
                scene_times = []
        elif (ctx.job_dir / 'cached_source_v1.json').is_file():
            scene_times = [float(c.get('timestamp_ms',c.get('start_ms',0)))/1000 for c in (source_analysis.get('source_editing') or {}).get('cuts',[])]
            scene_detector_outcome = 'cached_source_editing'
        else:
            try:
                media = source_artifact(ctx.job_dir, ingest.get("media_path"))
                if media is None:
                    raise FileNotFoundError("Source media is unavailable")
                scene_times = detect_scenes(str(media))
                if scene_times:
                    scene_detector_outcome = "success_with_detections"
            except Exception as err:  # noqa: BLE001 — scenes are a minor channel; degrade
                scene_times = []
                scene_detector_outcome = "unavailable"
                scene_detector_error = f"{type(err).__name__}: {err}"
            scenes_path.write_text(json.dumps(scene_times))

        ctx.emit(0.6, "Building interest curve…")
        channels = {
            "heatmap": curve_mod.heatmap_channel(ingest.get("heatmap"), n),
            "dynamics": curve_mod.dynamics_channel(curves["dynamics"], curves["grid_sec"], n),
            "events": curve_mod.events_channel(events["timeline"], n),
            "turns": curve_mod.turns_channel(diarize["turns"], n),
            "arousal": curve_mod.arousal_channel(
                curves.get("arousal", []), curves.get("arousal_grid_sec", 0.5), n
            ),
            "scenes": curve_mod.scenes_channel(scene_times, n),
            "lexical": curve_mod.lexical_channel(segments, n),
        }
        curve, effective_weights = curve_mod.interest_curve(channels)

        story_semantics = source_analysis.get("story_semantics") if isinstance(source_analysis, dict) else None
        source_editing = source_analysis.get("source_editing") if isinstance(source_analysis, dict) else None
        if isinstance(story_semantics, dict) and isinstance(source_editing, dict):
            from .selection import build_selection, debug_artifact, resolve_target_clip_count

            ctx.emit(0.8, "Constructing story-aware candidate portfolio…")
            map_data=source_analysis.get('chapter_map') or (prior.get('clipping_evidence') or {}).get('chapter_map') or {}
            discovery_enabled=os.environ.get('IDEOGEN_DISCOVERY_WINDOWS')=='1'
            discovery_windows=([
                *[{**item,'discovery_origin':'event_spike'} for item in map_data.get('event_windows',[])[:40]],
                *[{**item,'discovery_origin':'control_window'} for item in map_data.get('control_windows',[])[:12]],
            ] if discovery_enabled else [])
            selection = build_selection(
                story_semantics=story_semantics, source_editing=source_editing,
                rms=[float(item) for item in curves.get("rms") or []],
                grid_sec=float(curves.get("grid_sec") or .1),
                clip_length=(ctx.generation_config or {}).get("clip_length"),
                maximum=resolve_target_clip_count((ctx.generation_config or {}).get("target_clip_count"),duration),
                discovery_windows=discovery_windows,
            )
            if selection is not None:
                selection['target_clip_count']=resolve_target_clip_count((ctx.generation_config or {}).get('target_clip_count'),duration)
                if ctx.settings.llm_mode != "manual":
                    from .clip_plan import evaluate_selection
                    from ..scoring.llm import make_client
                    client = None
                    try:
                        client = make_client(ctx.settings.llm_mode, gemini_model=ctx.settings.gemini_model,
                                             ollama_model=ctx.settings.ollama_model,
                                             ollama_base_url=ctx.settings.ollama_base_url,
                                             ollama_num_predict=max(4096, ctx.settings.ollama_num_predict), ollama_num_ctx=16384)
                        ctx.emit(.85, "Evaluating source stories and grounded headlines in batches…")
                        evaluate_selection(selection, story_semantics, client)
                        from .moment_refinement import refine_portfolio
                        from .clip_plan import thesis_enabled
                        ctx.emit(.9, "Checking complete endings and source-grounded theses…")
                        refine_portfolio(selection,story_semantics,client,include_thesis=thesis_enabled())
                    except Exception as exc:  # Preserve the deterministic portfolio on provider failure.
                        selection["provenance"]["clip_plan_error"] = f"{type(exc).__name__}: {exc}"
                    finally:
                        if client is not None:
                            client.unload()
                from .clip_plan import ensure_headlines, apply_plans
                if not selection.get('count_outcome'):
                    apply_plans(selection,story_semantics,{'plans':[]},{},[])
                ensure_headlines(selection, story_semantics)
                compact_debug = debug_artifact(selection)
                (ctx.job_dir / "clip_selection_v2.json").write_text(json.dumps(compact_debug, ensure_ascii=False, indent=1))
                (ctx.job_dir / "interest_curve.json").write_text(
                    json.dumps({"per_sec": np.round(curve, 4).tolist()})
                )
                return {
                    "selection_policy": selection_policy(),
                    "discovery_windows_enabled": discovery_enabled,
                    "input_evidence_identity": input_identity,
                    "selection_version": "clip-selection-v2", "candidates": selection["portfolio"],
                    "portfolio": selection["portfolio"], "selection_debug": compact_debug, "clip_plan_provenance": selection["provenance"],
                    "count": selection["post_dedupe_count"],
                    "broad_candidate_count": selection["broad_candidate_count"],
                    "post_dedupe_count": selection["post_dedupe_count"],
                    "final_count": selection["final_count"],
                    "target_clip_count": selection['target_clip_count'],
                    "selection_counts":selection.get('selection_counts'),
                    "duration_valid_count":selection.get('duration_valid_count'),
                    "duration_rejected_count":selection.get('duration_rejected_count'),
                    "quality_passed_count":selection.get('quality_passed_count'),
                    "portfolio_before_edit_count":selection.get('portfolio_before_edit_count'),
                    "count_outcome": selection.get('count_outcome'),
                    "clip_plan_validation": selection.get('clip_plan_validation'),
                    "ranking_diagnostics": selection.get('ranking_diagnostics'),
                    "moment_refinement": selection.get('moment_refinement'),
                    "duration_contract": selection["duration_contract"],
                    "quality_bucket_counts": selection["quality_bucket_counts"],
                    "timing": selection.get('timing', {}),
                    "effective_weights": effective_weights, "scene_count": len(scene_times),
                    "scene_detector_outcome": scene_detector_outcome,
                    "scene_detector_error": scene_detector_error,
                    "heatmap_present": bool(ingest.get("heatmap")),
                }

        ctx.emit(0.8, "Extracting candidate windows…")
        candidates = windows_mod.extract(curve, channels, segments, duration)
        if not candidates:
            raise StageError(
                "No candidate moments found — the video may be too short or too quiet."
            )

        # Persist the curve for the review UI's timeline visualization.
        (ctx.job_dir / "interest_curve.json").write_text(
            json.dumps({"per_sec": np.round(curve, 4).tolist()})
        )

        from .selection import resolve_target_clip_count
        from .clip_plan import selection_policy
        return {
            "selection_policy": selection_policy(),
            "input_evidence_identity": input_identity,
            "discovery_windows_enabled": os.environ.get('IDEOGEN_DISCOVERY_WINDOWS')=='1',
            "discovery_windows_applied": False,
            "target_clip_count":resolve_target_clip_count((ctx.generation_config or {}).get("target_clip_count"),duration),
            "candidates": [c.to_json() for c in candidates],
            "count": len(candidates),
            "effective_weights": effective_weights,
            "scene_count": len(scene_times),
            "scene_detector_outcome": scene_detector_outcome,
            "scene_detector_error": scene_detector_error,
            "heatmap_present": bool(ingest.get("heatmap")),
        }
