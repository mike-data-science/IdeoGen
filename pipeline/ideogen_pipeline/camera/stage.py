"""Camera stage: run the director over the selected finalist clips only —
the single biggest GPU/CPU saving vs reference implementations that reframe
the whole hour (ARCHITECTURE-DRAFT stage 7)."""

from __future__ import annotations

import json
from ..artifact_paths import project_artifact, source_artifact
from ..candidates.selection import candidate_signature

from ..jobs.queue import Stage, StageContext, StageError
from ..models import registry, specs


class CameraStage(Stage):
    name = "camera"
    schema_version = 3

    def artifacts_ok(self, ctx: StageContext, data: dict) -> bool:
        if data.get('input_candidate_signature')!=candidate_signature(((ctx.prior or {}).get('score') or {}).get('clips') or []):
            return False
        if data.get("clipping_style") != (ctx.generation_config.get("layout") or {}).get("clipping_style"):
            return False
        if data.get("camera_settings") != ctx.settings.camera.__dict__:
            return False  # camera style changed → re-direct
        return all(project_artifact(ctx.job_dir, path) is not None
                   for path in data.get("trajectories", {}).values())

    def run(self, ctx: StageContext) -> dict:
        style = (ctx.generation_config.get("layout") or {}).get("clipping_style")
        prior = ctx.prior or {}
        ingest = prior.get("ingest")
        diarize = prior.get("diarize")
        events = prior.get("events")
        score = prior.get("score")
        media_path = source_artifact(ctx.job_dir, (ingest or {}).get("media_path"))
        curves_path = project_artifact(ctx.job_dir, (events or {}).get("curves_path"))
        has_live_inputs = bool(ingest and diarize and events and score and media_path and curves_path)
        if style and not has_live_inputs:
            from ..clipping_styles import cached_camera
            if not ingest or not score:
                raise StageError("Cached camera needs ingest + score outputs.")
            probe = ingest["probe"]
            trajectories = {}
            for i, clip in enumerate(score["clips"]):
                trajectory = cached_camera(prior.get("source_analysis") or {}, [(clip["start"], clip["end"])],
                                           int(probe["width"]), int(probe["height"]), style=style,
                                           speaker_change=ctx.settings.camera.speaker_change,
                                           pan_duration_s=ctx.settings.camera.pan_duration_s)
                path = ctx.job_dir / f"trajectory_{i:02d}.json"
                path.write_text(json.dumps(trajectory))
                trajectories[str(i)] = str(path)
            return {"trajectories": trajectories, "stats": [], "device": "cached evidence", "onnx_providers": [],
                    "input_candidate_signature": candidate_signature(score['clips']),
                    "camera_settings": ctx.settings.camera.__dict__.copy(), "clipping_style": style}

        if not (ingest and diarize and events and score):
            raise StageError("Camera needs ingest + diarize + events + score outputs.")
        if media_path is None or curves_path is None:
            raise StageError("Source media or event curves are missing; restore them before camera analysis.")

        import numpy as np

        from . import asd as asd_mod
        from . import director
        from .detect import FaceDetector

        media = str(media_path)
        probe = ingest["probe"]
        src_w, src_h = int(probe["width"]), int(probe["height"])

        ctx.emit(-1, "Loading vision models…")
        uf = registry.ensure(specs.ULTRAFACE, lambda f, m: ctx.emit(-1, m))
        fe = registry.ensure(specs.LR_ASD_FRONTEND, lambda f, m: ctx.emit(-1, m))
        be = registry.ensure(specs.LR_ASD_BACKEND, lambda f, m: ctx.emit(-1, m))
        detector = FaceDetector(str(uf))
        model = asd_mod.AsdModel(str(fe), str(be))
        device = "CUDA GPU" if "CUDAExecutionProvider" in model.frontend.get_providers() else "CPU"
        ctx.emit(-1, f"Camera analysis: {device}")

        curves = json.loads(curves_path.read_bytes())
        dynamics = np.asarray(curves["dynamics"], dtype=float)
        grid = float(curves["grid_sec"])
        turns = diarize["turns"]
        timeline = events["timeline"]

        clips = score["clips"]
        trajectories: dict[str, str] = {}
        stats = []
        for i, clip in enumerate(clips):
            start, end = clip["start"], clip["end"]
            ctx.emit(i / max(1, len(clips)), f"Directing clip {i + 1}/{len(clips)}…")
            analysis = asd_mod.analyze_clip(media, start, end, detector, model, src_w, src_h)
            clip_turns = [t for t in turns if t["end"] > start and t["start"] < end]
            traj = director.build_trajectory(
                analysis, clip_turns, timeline, dynamics, grid,
                start, end, src_w, src_h, ctx.settings,
            )
            out_path = ctx.job_dir / f"trajectory_{i:02d}.json"
            out_path.write_text(
                json.dumps(
                    {
                        "clip_start": start,
                        "clip_end": end,
                        "fps": traj.fps,
                        "frames": traj.frames,
                        "cuts": traj.cuts,
                        "punches": traj.punches,
                        "meta": traj.meta,
                    }
                )
            )
            trajectories[str(i)] = str(out_path)
            stats.append(
                {
                    "clip": i,
                    "tracks": traj.meta["tracks"],
                    "switch_cuts": traj.meta["switch_cuts"],
                    "shot_cuts": traj.meta["shot_cuts"],
                    "punches": len(traj.punches),
                }
            )

        return {
            "input_candidate_signature": candidate_signature(score["clips"]),
            "trajectories": trajectories,
            "stats": stats,
            "camera_settings": ctx.settings.camera.__dict__.copy(),
            "clipping_style": style,
            "device": device,
            "onnx_providers": model.frontend.get_providers(),
        }
