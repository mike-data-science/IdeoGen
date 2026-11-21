"""Camera stage: run the director over the selected finalist clips only —
the single biggest GPU/CPU saving vs reference implementations that reframe
the whole hour (ARCHITECTURE-DRAFT stage 7)."""

from __future__ import annotations

import json
from pathlib import Path
from ..candidates.selection import candidate_signature

from ..jobs.queue import Stage, StageContext, StageError
from ..models import registry, specs


class CameraStage(Stage):
    name = "camera"
    schema_version = 2

    def artifacts_ok(self, ctx: StageContext, data: dict) -> bool:
        if data.get('input_candidate_signature')!=candidate_signature(((ctx.prior or {}).get('score') or {}).get('clips') or []):
            return False
        if data.get("clipping_style") != (ctx.generation_config.get("layout") or {}).get("clipping_style"):
            return False
        if data.get("camera_settings") != ctx.settings.camera.__dict__:
            return False  # camera style changed → re-direct
        return all(Path(p).exists() for p in data.get("trajectories", {}).values())

    def run(self, ctx: StageContext) -> dict:
        style = (ctx.generation_config.get("layout") or {}).get("clipping_style")
        prior = ctx.prior or {}
        ingest = prior.get("ingest")
        diarize = prior.get("diarize")
        events = prior.get("events")
        score = prior.get("score")
        media_str = str((ingest or {}).get("media_path", "")).replace("\\", "/")
        media_candidate = Path(media_str) if media_str else None
        if media_candidate and not media_candidate.exists():
            media_candidate = ctx.job_dir / media_candidate.name
        has_live_inputs = bool(
            ingest
            and diarize
            and events
            and score
            and media_candidate
            and media_candidate.is_file()
            and events.get("curves_path")
            and Path(events["curves_path"]).is_file()
        )
        if style and not has_live_inputs:
            from ..clipping_styles import cached_camera
            if not ingest or not score:
                raise StageError("Cached camera needs ingest + score outputs.")
            probe = ingest["probe"]
            trajectories = {}
            for i, clip in enumerate(score["clips"]):
                trajectory = cached_camera(prior.get("source_analysis") or {}, [(clip["start"], clip["end"])],
                                           int(probe["width"]), int(probe["height"]), style=style)
                path = ctx.job_dir / f"trajectory_{i:02d}.json"
                path.write_text(json.dumps(trajectory))
                trajectories[str(i)] = str(path)
            return {"trajectories": trajectories, "stats": [], "device": "cached evidence", "onnx_providers": [],
                    "input_candidate_signature": candidate_signature(score['clips']),
                    "camera_settings": ctx.settings.camera.__dict__.copy(), "clipping_style": style}

        import numpy as np

        from . import asd as asd_mod
        from . import director
        from .detect import FaceDetector

        prior = ctx.prior or {}
        ingest = prior.get("ingest")
        diarize = prior.get("diarize")
        events = prior.get("events")
        score = prior.get("score")
        if not (ingest and diarize and events and score):
            raise StageError("Camera needs ingest + diarize + events + score outputs.")

        media_str = ingest.get("media_path", "").replace("\\", "/")
        media = Path(media_str)
        if not media.exists():
            media = ctx.job_dir / Path(media_str).name
        media = str(media)
        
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

        curves = json.loads(Path(events["curves_path"]).read_text())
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
