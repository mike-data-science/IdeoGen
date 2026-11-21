"""Render stage: finalist clips + trajectories + captions → finished 9:16
MP4s, each verified (streams present, duration sane) before being reported."""

from __future__ import annotations

import json
import hashlib
import time
from pathlib import Path
from ..candidates.selection import candidate_signature

from ..jobs.queue import Stage, StageContext, StageError


class RenderStage(Stage):
    name = "render"
    schema_version = 11

    def artifacts_ok(self, ctx: StageContext, data: dict) -> bool:
        if data.get('input_candidate_signature')!=candidate_signature(((ctx.prior or {}).get('score') or {}).get('clips') or []):
            return False
        if data.get('input_execution_signature')!=candidate_signature(((ctx.prior or {}).get('safe_edit_execution') or {}).get('candidates') or []):
            return False
        digest = hashlib.sha256(json.dumps(ctx.generation_config, sort_keys=True).encode()).hexdigest()
        if data.get("generation_config_hash") != digest:
            return False
        if data.get("caption_preset") != ctx.settings.caption_preset:
            return False  # restyle requested → re-render
        if data.get("caption_color") != ctx.settings.caption_color:
            return False  # color changed → re-render
        if (ctx.generation_config.get('layout') or {}).get('gaming_split') and data.get('gaming_presentation_version') != 7:
            return False
        return bool(data.get("outputs")) and all(Path(c["path"]).exists() and Path(c.get("edit_timeline", "")).is_file() for c in data.get("outputs", []))

    def run(self, ctx: StageContext) -> dict:
        timeline_build_ms=0.0
        render_ms=0.0
        import numpy as np

        from ..captions import ass as ass_mod
        from .. import edit_timeline
        from .. import generation_config
        from ..edits.timeline import TimeRemap
        from ..visual_join_treatment import apply_treatments
        from . import ffmpeg_bin, renderer

        if not ffmpeg_bin.supports_captions():
            ctx.emit(-1, "No caption-capable ffmpeg found — fetching one…")
            if not ffmpeg_bin.ensure_capable(progress=lambda f, m: ctx.emit(f, m)):
                ctx.emit(-1, "Caption burning unavailable — rendering without captions.")

        prior = ctx.prior or {}
        ingest = prior.get("ingest")
        diarize = prior.get("diarize")
        events = prior.get("events")
        score = prior.get("score")
        camera = prior.get("camera")
        if not (ingest and diarize and events and score and camera):
            raise StageError("Render needs every prior stage output.")

        media_str = ingest.get("media_path", "").replace("\\", "/")
        media = Path(media_str)
        if not media.exists():
            media = ctx.job_dir / Path(media_str).name
        media = str(media)
        
        probe = ingest["probe"]
        src_w, src_h = int(probe["width"]), int(probe["height"])
        segments = diarize["segments"]
        timeline = events["timeline"]
        curves = json.loads(Path(events["curves_path"]).read_text())
        rms = curves["rms"]
        grid = float(curves["grid_sec"])

        captions_ok = ffmpeg_bin.supports_captions()
        emoji_ok = ass_mod.emoji_probe() if captions_ok else False
        ctx.emit(-1, f"Emoji support: {'yes' if emoji_ok else 'no (dropping emoji)'}")

        out_dir = ctx.job_dir / "clips"
        out_dir.mkdir(exist_ok=True)
        preset = ctx.settings.caption_preset
        caption_color = ctx.settings.caption_color
        run_snapshot = generation_config.get_run_snapshot(ctx.generation_config_run_id) if ctx.generation_config_run_id else None
        outputs = []
        clips = score["clips"]
        execution_by_candidate = {
            item.get("candidate_id"): item
            for item in (prior.get("safe_edit_execution") or {}).get("candidates") or []
            if item.get("candidate_id")
        }
        retention_by_candidate={item['candidate_id']:item for item in (prior.get('safe_edit_execution') or {}).get('retention_edit_plans',[])}
        visual_join_by_candidate = {
            item.get("candidate_id"): item
            for item in (prior.get("visual_join_treatment") or {}).get("candidates") or []
            if item.get("candidate_id")
        }
        ai_edit_by_candidate = {
            item.get("candidate_id"): item
            for item in (prior.get("ai_edit_plan") or {}).get("clips") or []
            if item.get("candidate_id")
        }
        evidence_source = prior.get("source_analysis") or prior.get("clipping_evidence") or {}
        scaling = "CUDA" if renderer.cuda_scale_available() else "CPU"
        encoding = "NVENC" if renderer.nvenc_available() else "VideoToolbox" if renderer.videotoolbox_available() else "CPU"
        ctx.emit(-1, f"Render acceleration: {scaling} scaling, {encoding} encoding")
        from ..selection_trace import update as trace_selection
        from ..creative_templates import render_variants
        variants = render_variants(ctx.generation_config,clips)
        trace_selection(ctx.job_dir,"render_start",{"clips":clips,"output_variant_count":len(variants)})
        for i, (moment_index, clip, template_id) in enumerate(variants):
            traj_path = camera["trajectories"].get(str(moment_index))
            if not traj_path or not Path(traj_path).exists():
                raise StageError(f"Missing camera trajectory for selected clip {i}; refusing silent output loss")
            trajectory = json.loads(Path(traj_path).read_text())
            start, end = clip["start"], clip["end"]
            execution = execution_by_candidate.get(clip.get("candidate_id"))
            if not clip.get('candidate_id'):
                execution=next((item for item in execution_by_candidate.values() if item.get('source_range')=={'start_ms':round(start*1000),'end_ms':round(end*1000)}),None)
            if (execution or {}).get("duration_contract", {}).get("status") == "violation":
                raise StageError("Configured minimum clip duration could not be preserved safely.")
            visual_join = visual_join_by_candidate.get(clip.get("candidate_id"))
            ranges = [
                (float(item["start_ms"]) / 1000, float(item["end_ms"]) / 1000)
                for item in ((visual_join or {}).get("render_retained_ranges") or (execution or {}).get("final_retained_ranges") or [])
            ] or [(start, end)]
            retention=retention_by_candidate.get((execution or {}).get('candidate_id'))
            # The legacy silence toggle controls speech cleanup, not story construction.
            removals_enabled = bool(retention) or (ctx.generation_config.get("user_overrides") or {}).get("remove_silences") is not False
            if not removals_enabled:
                ranges = [(start, end)]
            remap = TimeRemap(ranges)
            contract = clip.get("duration_contract") or {}
            minimum = contract.get("min_duration_ms")
            maximum = contract.get("max_duration_ms")
            if minimum is not None and remap.output_duration * 1000 < float(minimum):
                raise StageError("Configured minimum clip duration would be violated by edit compression.")
            if maximum is not None and remap.output_duration * 1000 > float(maximum):
                raise StageError("Configured maximum clip duration would be violated by rendering.")
            if len(ranges) > 1 or ranges != [(start, end)]:
                trajectory = {
                    **trajectory,
                    "frames": remap.remap_trajectory(
                        trajectory.get("frames") or [], float(trajectory.get("fps", 25)), start,
                    ),
                    "cuts": remap.remap_cuts(
                        trajectory.get("cuts") or [], float(trajectory.get("fps", 25)), start,
                    ),
                }
            trajectory, visual_join_conflicts = apply_treatments(
                trajectory, (visual_join or {}).get("joins") or [], src_w, src_h,
            )
            ctx.emit(i / max(1, len(variants)), f"Rendering clip {i + 1}/{len(variants)}…")

            # Words within the clip, clip-relative times.
            source_words = []
            for seg in segments:
                for w in seg.get("words", []):
                    if start <= w["start"] < end:
                        source_words.append({**w,"speaker":w.get("speaker",seg.get("speaker"))})
            source_caption_words = [
                ass_mod.Word(text=w["word"], start=round(w["start"] - start, 3), end=round(min(w["end"], end) - start, 3), speaker=w.get("speaker"))
                for w in source_words
            ]
            ass_mod.mark_emphasis(source_caption_words, rms, grid, clip_start=start, hook_terms=str((clip.get("clip_plan") or {}).get("hook_text") or "").split())
            remapped_words = remap.remap_words([
                {"word": w["word"], "start": w["start"], "end": min(w["end"], end)} for w in source_words
            ])
            words = []
            source_index = 0
            for w in source_words:
                survives = remap.to_output((w["start"] + min(w["end"], end)) / 2) is not None
                if survives:
                    mapped = remapped_words[len(words)]
                    rendered = ass_mod.Word(text=mapped["word"], start=mapped["start"], end=mapped["end"], speaker=w.get("speaker"))
                    rendered.emphasized = source_caption_words[source_index].emphasized
                    words.append(rendered)
                source_index += 1
            clip_events = []
            for event in timeline:
                if event["end"] <= start or event["start"] >= end or event["type"] == "pause":
                    continue
                midpoint = (event["start"] + event["end"]) / 2
                if remap.to_output(midpoint) is None:
                    continue
                clip_events.append({
                    "type": event["type"],
                    "start": remap.to_output_clamped(max(start, event["start"])),
                    "end": remap.to_output_clamped(min(end, event["end"])),
                })
            from ..creative_variants import apply_variant
            import copy
            variant_config = copy.deepcopy(ctx.generation_config)
            if template_id:
                variant_config.setdefault("layout",{})["template_id"] = template_id
            clip_config, variant = apply_variant(variant_config,clip,src_w,src_h,
                segments=segments, analysis=prior.get('source_analysis') or prior.get('clipping_evidence') or {},
                assets=(ctx.generation_config.get('broll') or {}).get('local_assets') or [])
            clipping_style = (clip_config.get("layout") or {}).get("clipping_style")
            plan = None
            if clipping_style:
                import copy
                from ..clipping_styles import apply_layout_plan, build_layout_plan
                ai_clip_plan = ai_edit_by_candidate.get(clip.get("candidate_id"))
                allow_broll = (clip_config.get('broll') or {}).get('mode') != 'off'
                broll_assets = list((ctx.generation_config.get("broll") or {}).get("local_assets") or [])
                if allow_broll and not broll_assets and words and Path(media).is_file():
                    from ..broll_pexels import plan_and_fetch_clip_broll
                    broll_assets = plan_and_fetch_clip_broll(
                        ranges=ranges,
                        words=words,
                        analysis=evidence_source,
                        ai_edit_clip=ai_clip_plan,
                        clip_plan=clip.get("clip_plan"),
                    )
                plan = build_layout_plan(requested=clipping_style, media=media, ranges=ranges, segments=segments,
                    analysis=evidence_source, words=words, events=clip_events,
                    assets=broll_assets, clip_plan=clip.get("clip_plan"), behavior=(clip_config.get('layout') or {}).get('layout_behavior','automatic'), allow_broll=allow_broll, ai_edit_clip=ai_clip_plan)
                plan['caption_preset_id'] = (clip_config.get('captions') or {}).get('preset_id') or plan['caption_preset_id']
            built_at=time.perf_counter()
            resolved = edit_timeline.resolve_timeline(
                config=clip_config, media_path=media, clip_start=start, clip_end=end,
                retained_ranges=ranges, words=words, events=clip_events, trajectory=trajectory,
                source_job_id=ctx.job.id, generation_run_id=ctx.generation_config_run_id,
                created_at=(run_snapshot or {}).get("created_at"), candidate_id=clip.get("candidate_id"), clip_plan=clip.get("clip_plan") or {"hook_text": clip.get("headline"), "provenance": {"source": "legacy_deep_pass"}},
                executed_removals=((execution or {}).get("executed_removals") or []) if removals_enabled else [],
                face_observations=(ctx.prior.get("source_analysis") or {}).get("raw_visual_observations"),
                source_width=src_w, source_height=src_h,
                lufs_target=ctx.settings.lufs_target, true_peak_db=ctx.settings.true_peak_db,
            )
            if plan:
                from ..clipping_styles import compose_camera_trajectory
                resolved["tracks"]["video"][0]["camera"] = compose_camera_trajectory(
                    resolved["tracks"]["video"][0].get("camera") or trajectory,
                    beats_output_s=plan.get("meaningful_beats_s") or (),
                    src_w=src_w,
                    src_h=src_h,
                    fallback_ranges=ranges,
                    fallback_analysis=prior.get("source_analysis") or {},
                    style=plan["style_id"],
                )
                apply_layout_plan(resolved, plan, fast=(ctx.generation_config.get("layout") or {}).get("render_profile") == "fast")
            if retention:
                resolved['retention_edit']={'artifact_path':retention['artifact_path'],'audit':retention['audit'],'removals_applied':removals_enabled,'raw_selected_candidate_preserved':True}
            from ..visual_callouts import build_visual_callouts
            callouts_enabled = (clip_config.get("user_overrides") or {}).get("enable_visual_callouts", True) is not False
            build_visual_callouts(
                timeline=resolved,
                story_semantics=evidence_source.get("story_semantics") or {},
                source_words=source_words,
                retained_ranges=ranges,
                out_dir=out_dir,
                clip_index=i,
                enabled=callouts_enabled,
            )
            from ..sound_design import build_sound_design_plan
            sfx_enabled = (clip_config.get("user_overrides") or {}).get("enable_sound_design", True) is not False
            learned_audio_prefs = ((resolved.get("learned_style_plan") or {}).get("preferences") or {}).get("audio_preferences") or {}
            learned_sfx_rate = ((learned_audio_prefs.get("sfx_events_per_10s") or {}).get("value")
                                if (learned_audio_prefs.get("sfx_events_per_10s") or {}).get("state") in {"CONFIRMED", "SUPPORTED"} else None)
            build_sound_design_plan(
                timeline=resolved,
                words=words,
                events=clip_events,
                beats_output_s=(plan or {}).get("meaningful_beats_s") or (),
                enabled=sfx_enabled,
                max_sfx_per_10s=float(learned_sfx_rate) if isinstance(learned_sfx_rate, (int, float)) else 1.5,
                music_asset=(clip_config.get("user_overrides") or {}).get("music_asset"),
                retention_riser=(clip_config.get("user_overrides") or {}).get("enable_retention_riser", "auto"),
            )
            gaming=(clip_config.get('layout') or {}).get('gaming_split')
            if gaming is not None:
                from ..gaming_split import attach
                attach(resolved,gaming)
            timeline_path = out_dir / f"clip_{i:02d}.edit_timeline_v1.json"
            edit_timeline.save_timeline(resolved, timeline_path)
            caption_items = resolved["tracks"]["captions"]
            headline_items = resolved["tracks"]["headline"]
            ass_path = out_dir / f"clip_{i:02d}.ass"
            ass_path.write_text(ass_mod.build_ass(
                words if caption_items else [], clip_events if caption_items else [],
                preset_name=preset, emoji_ok=emoji_ok, primary_color=caption_color,
                style=caption_items[0]["style"] if caption_items else None,
                headline=headline_items[0] if headline_items else None,
            ))

            out_path = out_dir / f"clip_{i:02d}.mp4"
            timeline_build_ms+=(time.perf_counter()-built_at)*1000
            rendered_at=time.perf_counter()
            try:
                renderer.render_timeline(
                    resolved, out_path,
                    ass_path if captions_ok and (caption_items or headline_items) else None, ass_mod.FONTS_DIR,
                    progress=lambda fraction: ctx.emit(
                        (i + fraction) / max(1, len(variants)),
                        f"Rendering clip {i + 1}/{len(variants)}…",
                    ),
                )
                from .loudness import normalize_final_mix
                loudness = normalize_final_mix(out_path, ctx.settings.lufs_target, ctx.settings.true_peak_db)
                resolved['final_audio_loudness'] = loudness
            except RuntimeError as err:
                raise StageError(str(err)) from err
            edit_timeline.save_timeline(resolved, timeline_path)
            render_ms+=(time.perf_counter()-rendered_at)*1000
            check = renderer.verify_output(out_path, remap.output_duration)
            if not check["ok"]:
                raise StageError(
                    f"Clip {i} failed verification (duration {check['duration']:.1f}s, "
                    f"{check['width']}x{check['height']})."
                )
            thumbnail_headline = resolved.get('thumbnail_headline')
            thumbnail = renderer.write_headline_thumbnail(out_path, thumbnail_headline, emoji_ok=emoji_ok) if thumbnail_headline and captions_ok else None
            outputs.append(
                {
                    "clip": i,
                    "candidate_id":clip.get("candidate_id"),
                    "source_clip_index":moment_index,"template_id":template_id,
                    "output_variant_id":f"{clip.get('candidate_id') or moment_index}:{template_id or 'legacy'}",
                    "completed_at":time.time(),
                    "render_wall_sec":round(time.perf_counter()-rendered_at,4),
                    "path": str(out_path),
                    **({"thumbnail_path": str(thumbnail)} if thumbnail else {}),
                    "ass": str(ass_path),
                    "edit_timeline": str(timeline_path),
                    "generation_config_id": ctx.job.id,
                    "score": clip["score"],
                    "best_platform": clip["best_platform"],
                    "duration": round(check["duration"], 2),
                    'final_audio_loudness': loudness,
                    "words": len(words),
                    "event_tags": len(clip_events),
                    "safe_edit_execution": {
                        "status": (execution or {}).get("execution_status", "legacy_continuous"),
                        "internal_cut_count": len((execution or {}).get("executed_removals") or []),
                    },
                    "visual_join_treatment": {
                        "join_count": len((visual_join or {}).get("joins") or []),
                        "camera_trajectory_conflicts": visual_join_conflicts,
                    },
                }
            )

            from ..jobs.queue import _atomic_write_json
            _atomic_write_json(ctx.job_dir/'render.json',{'stage':'render','schema_version':self.schema_version,'created_at':time.time(),'data':{'outputs':outputs,'complete':False}})
            trace_selection(ctx.job_dir,'render_progress',{'outputs':outputs})
        if not outputs:
            raise StageError("No clips were rendered.")
        return {
            "input_candidate_signature": candidate_signature(score['clips']),
            "input_execution_signature":candidate_signature((prior.get('safe_edit_execution') or {}).get('candidates') or []),
            "timing": {"timeline_build_ms":round(timeline_build_ms,3),"render_ms":round(render_ms,3)},
            "outputs": outputs,
            "emoji_ok": emoji_ok,
            "captions_burned": captions_ok,
            "caption_preset": preset,
            "caption_color": caption_color,
            "generation_config_hash": hashlib.sha256(json.dumps(ctx.generation_config, sort_keys=True).encode()).hexdigest(),
            "generation_config_run_id": ctx.generation_config_run_id,
            "timeline_schema_version": edit_timeline.SCHEMA_VERSION,
            "renderer_version": edit_timeline.RENDERER_VERSION,
            "gaming_presentation_version": 7 if (ctx.generation_config.get('layout') or {}).get('gaming_split') else None,
            "acceleration": {"scaling": scaling, "encoding": encoding},
        }
