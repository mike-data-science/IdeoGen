"""Single-clip render with edits applied: free bounds, dead-space keep-
ranges, per-clip caption preset + camera mode, and visual overlays.

One ffmpeg graph: split → per-range trim/atrim → concat → sendcmd crop
(remapped trajectory) → scale → overlays (enable windows, opt-in fade
animations) → caption burn (remapped words) → loudnorm. Camera re-directs
only when bounds or camera mode differ from what the run produced.
"""

from __future__ import annotations

import json
import copy
from datetime import datetime, timezone
from pathlib import Path

from .. import config, edit_timeline, generation_config
from ..captions import ass as ass_mod
from ..captions.styles import DEFAULT_CAPTION_PRESET
from ..render import ffmpeg_bin, renderer
from . import store
from .timeline import ClipEdit, TimeRemap, detect_dead_space, keep_ranges


def _load_stage(job_dir: Path, stage: str) -> dict:
    data = json.loads((job_dir / f"{stage}.json").read_text())["data"]
    if stage == "ingest":
        for key in ["media_path", "audio_path"]:
            if key in data and data[key]:
                val = data[key].replace("\\", "/")
                p = Path(val)
                if not p.exists():
                    p = job_dir / Path(val).name
                data[key] = str(p)
    return data


def _artifact_path(job_dir: Path, saved_path: str) -> Path:
    """Use a saved artifact path, or its project-local counterpart after relocation."""
    path = Path(saved_path.replace("\\", "/"))
    return path if path.exists() else job_dir / path.name


from ..creative_templates import source_index_for_output


def context_for_clip(job_dir: Path, clip_idx: int, pad: float = 45.0) -> dict:
    """Everything the timeline UI needs, in one JSON blob."""
    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    score = _load_stage(job_dir, "score")
    moment_index=source_index_for_output(job_dir,clip_idx)
    clip = score["clips"][moment_index]
    edit = store.edit_for_clip(job_dir, clip_idx, clip)

    duration = float(ingest["probe"]["duration_sec"])
    win_a = max(0.0, edit.start - pad)
    win_b = min(duration, edit.end + pad)

    words = [
        {"word": w["word"], "start": w["start"], "end": w["end"], "speaker": w.get("speaker", 0)}
        for seg in diarize["segments"]
        for w in seg.get("words", [])
        if win_a <= w["start"] <= win_b
    ]
    curves = json.loads(_artifact_path(job_dir, events["curves_path"]).read_text())
    grid = float(curves["grid_sec"])
    rms = curves["rms"][int(win_a / grid) : int(win_b / grid)]
    clip_events = [
        e for e in events["timeline"]
        if e["type"] != "pause" and e["end"] > win_a and e["start"] < win_b
    ]
    all_words = [
        w for seg in diarize["segments"] for w in seg.get("words", [])
    ]
    cuts = detect_dead_space(all_words, events["timeline"], edit.start, edit.end)

    trajectory = None
    camera_path = job_dir / "camera.json"
    if camera_path.exists():
        cam = json.loads(camera_path.read_text())["data"]
        traj_file = cam.get("trajectories", {}).get(str(moment_index))
        if traj_file:
            trajectory_path = _artifact_path(job_dir, traj_file)
            if trajectory_path.exists():
                t = json.loads(trajectory_path.read_text())
                trajectory = {"fps": t.get("fps", 25), "frames": t.get("frames", [])}

    ai_edit_plan = None
    plan_path = job_dir / "ai_edit_plan_v1.json"
    if plan_path.exists():
        plan = json.loads(plan_path.read_text())
        ai_edit_plan = next(
            (item for item in plan.get("clips") or [] if int(item.get("clip_index", -1)) == moment_index),
            None,
        )

    edit_timeline_data = None
    caption_style = None
    rendered = _load_stage(job_dir, "render") or {}
    output_meta = next((item for item in rendered.get("outputs", []) if item.get("clip") == clip_idx), None)
    if output_meta and output_meta.get("edit_timeline"):
        tl_file = Path(output_meta["edit_timeline"])
        if tl_file.is_file():
            try:
                tl_doc = json.loads(tl_file.read_text())
                captions = tl_doc.get("tracks", {}).get("captions", [])
                caption_style = captions[0].get("style") if captions else None
                edit_timeline_data = {
                    "duration_ms": tl_doc.get("duration_ms"),
                    "editorial_decisions": tl_doc.get("editorial_decisions"),
                    "overlay_track": tl_doc.get("tracks", {}).get("overlay", []),
                    "sfx_track": tl_doc.get("tracks", {}).get("sfx", []),
                    "music_track": tl_doc.get("tracks", {}).get("music", []),
                    "layout_plan": tl_doc.get("layout_plan"),
                }
            except Exception:
                pass

    return {
        "clip_index": clip_idx,
        "window": {"start": win_a, "end": win_b},
        "media_path": ingest["media_path"],
        "probe": {"width": ingest["probe"]["width"], "height": ingest["probe"]["height"]},
        "trajectory": trajectory,
        "source_duration": duration,
        "edit": edit.to_json(),
        "words": words,
        "rms": rms,
        "rms_grid": grid,
        "events": clip_events,
        "auto_cuts": cuts,
        "ai_edit_plan": ai_edit_plan,
        "edit_timeline": edit_timeline_data,
        "caption_style": caption_style,
        "run_caption_preset": (caption_style or {}).get("preset_id") or rendered.get("caption_preset") or DEFAULT_CAPTION_PRESET,
    }


def _camera_needs_redirect(job_dir: Path, clip_idx: int, edit: ClipEdit, score_clip: dict) -> bool:
    if abs(edit.start - score_clip["start"]) > 0.05 or abs(edit.end - score_clip["end"]) > 0.05:
        return True
    if edit.camera_mode:
        camera = _load_stage(job_dir, "camera")
        run_mode = (camera.get("camera_settings") or {}).get("speaker_change", "cut")
        return edit.camera_mode != run_mode
    return False


def _trajectory_for(job_dir: Path, clip_idx: int, edit: ClipEdit, score_clip: dict, settings: config.Settings, emit) -> dict:
    camera_path = job_dir / "camera.json"
    if camera_path.is_file() and _load_stage(job_dir, "camera").get("clipping_style"):
        from ..clipping_styles import cached_camera
        ingest = _load_stage(job_dir, "ingest")
        analysis = _load_stage(job_dir, "source_analysis") if (job_dir / "source_analysis.json").is_file() else {}
        return cached_camera(analysis, [(edit.start,edit.end)], ingest['probe']['width'], ingest['probe']['height'])
    if not _camera_needs_redirect(job_dir, clip_idx, edit, score_clip):
        traj_path = _load_stage(job_dir, "camera")["trajectories"][str(source_index_for_output(job_dir,clip_idx))]
        return json.loads(Path(traj_path).read_text())

    emit(-1, "Re-directing camera for new bounds…")
    import numpy as np

    from ..camera import asd as asd_mod
    from ..camera import director
    from ..camera.detect import FaceDetector
    from ..models import registry, specs

    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    curves = json.loads(Path(events["curves_path"]).read_text())

    detector = FaceDetector(str(registry.ensure(specs.ULTRAFACE, lambda f, m: None)))
    model = asd_mod.AsdModel(
        str(registry.ensure(specs.LR_ASD_FRONTEND, lambda f, m: None)),
        str(registry.ensure(specs.LR_ASD_BACKEND, lambda f, m: None)),
    )
    cam_settings = config.CameraSettings(**{**settings.camera.__dict__})
    if edit.camera_mode:
        cam_settings.speaker_change = edit.camera_mode

    src_w, src_h = int(ingest["probe"]["width"]), int(ingest["probe"]["height"])
    analysis = asd_mod.analyze_clip(
        ingest["media_path"], edit.start, edit.end, detector, model, src_w, src_h
    )
    clip_turns = [t for t in diarize["turns"] if t["end"] > edit.start and t["start"] < edit.end]
    traj = director.build_trajectory(
        analysis, clip_turns, events["timeline"],
        np.asarray(curves["dynamics"], dtype=float), float(curves["grid_sec"]),
        edit.start, edit.end, src_w, src_h, cam_settings,
    )
    return {"fps": traj.fps, "frames": traj.frames, "cuts": traj.cuts, "punches": traj.punches}


def render_clip_edit(job_dir: Path, clip_idx: int, emit) -> dict:
    """The per-clip render path. Returns the updated output entry."""
    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    score = _load_stage(job_dir, "score")
    settings = config.Settings.from_json(json.loads((job_dir / "settings.json").read_text()))
    moment_index=source_index_for_output(job_dir,clip_idx)
    clip = score["clips"][moment_index]
    edit = store.edit_for_clip(job_dir, clip_idx, clip)

    # --- keep ranges + remap ------------------------------------------------
    if edit.remove_dead_space:
        all_words = [w for seg in diarize["segments"] for w in seg.get("words", [])]
        cuts = detect_dead_space(all_words, events["timeline"], edit.start, edit.end)
        ranges = keep_ranges(edit.start, edit.end, cuts, edit.disabled_cuts)
    else:
        ranges = [(edit.start, edit.end)]
    remap = TimeRemap(ranges)

    # --- camera -------------------------------------------------------------
    trajectory = _trajectory_for(job_dir, clip_idx, edit, clip, settings, emit)
    fps = float(trajectory.get("fps", 25))
    # Trajectory frames start at edit.start whether reused (bounds unchanged
    # → edit.start == run start) or freshly re-directed for new bounds.
    frames = remap.remap_trajectory(trajectory["frames"], fps, edit.start)

    src_w, src_h = int(ingest["probe"]["width"]), int(ingest["probe"]["height"])

    # --- captions (remapped) ------------------------------------------------
    words_src = [
        {"word": w["word"], "start": w["start"], "end": w["end"], "speaker":w.get("speaker",seg.get("speaker"))}
        for seg in diarize["segments"]
        for w in seg.get("words", [])
        if edit.start <= w["start"] < edit.end
    ]
    words_out = remap.remap_words(words_src)
    curves = json.loads(Path(events["curves_path"]).read_text())
    cap_words = [ass_mod.Word(text=w["word"], start=w["start"], end=w["end"], speaker=w.get("speaker")) for w in words_out]
    # Emphasis is a SOURCE-time property (per-word RMS in the original
    # audio): mark it on source-timed copies, then carry each surviving
    # word's flag across in order.
    src_cap = [
        ass_mod.Word(text=w["word"], start=w["start"] - edit.start, end=w["end"] - edit.start, speaker=w.get("speaker"))
        for w in words_src
    ]
    ass_mod.mark_emphasis(src_cap, curves["rms"], float(curves["grid_sec"]), clip_start=edit.start, hook_terms=str((clip.get("clip_plan") or {}).get("hook_text") or "").split())
    out_idx = 0
    for w_src, w_flagged in zip(words_src, src_cap):
        survives = remap.to_output((w_src["start"] + w_src["end"]) / 2) is not None
        if survives and out_idx < len(cap_words):
            cap_words[out_idx].emphasized = w_flagged.emphasized
            cap_words[out_idx].speaker = w_src.get("speaker")
            out_idx += 1

    clip_events_out = []
    for e in events["timeline"]:
        if e["type"] == "pause" or e["end"] <= edit.start or e["start"] >= edit.end:
            continue
        mid = (e["start"] + e["end"]) / 2
        if remap.to_output(mid) is None:
            continue
        clip_events_out.append(
            {
                "type": e["type"],
                "start": remap.to_output_clamped(e["start"]),
                "end": remap.to_output_clamped(e["end"]),
            }
        )

    preset = edit.caption_preset or settings.caption_preset
    captions_ok = ffmpeg_bin.supports_captions()
    emoji_ok = ass_mod.emoji_probe() if captions_ok else False
    out_dir = job_dir / "clips"
    out_dir.mkdir(exist_ok=True)
    ass_path = out_dir / f"clip_{clip_idx:02d}.ass"

    # Existing manual edit controls are adapted into the same resolved edit
    # document as generation. The original run configuration remains immutable.
    emit(-1, "Rendering clip…")
    timeline_path = out_dir / f"clip_{clip_idx:02d}.edit_timeline_v1.json"
    rendered_outputs = (_load_stage(job_dir, "render") or {}).get("outputs", []) if (job_dir / "render.json").is_file() else []
    previous_output = next((output for output in rendered_outputs if output.get("clip") == clip_idx), {})
    previous_path = Path(previous_output.get("edit_timeline") or timeline_path)
    previous = json.loads(previous_path.read_text()) if previous_path.is_file() else {}
    saved = generation_config.get_project_config(job_dir.name)
    run_config = copy.deepcopy(previous.get("generation_config_snapshot") or
                               saved.get("saved_resolved_config") or saved["resolved_config"])
    edited_config = copy.deepcopy(run_config)
    if edit.caption_preset:
        edited_config.setdefault("captions", {})["preset_id"] = edit.caption_preset
    preset = (edited_config.get("captions") or {}).get("preset_id") or preset
    timeline_document = edit_timeline.resolve_timeline(
        config=edited_config, media_path=ingest["media_path"], clip_start=edit.start, clip_end=edit.end,
        retained_ranges=ranges, words=cap_words, events=clip_events_out,
        trajectory={**trajectory, "frames": frames}, source_job_id=job_dir.name,
        generation_run_id=previous.get("generation_run_id"),
        candidate_id=clip.get("candidate_id"), clip_plan=clip.get("clip_plan") or {"hook_text": clip.get("headline"), "provenance": {"source": "legacy_deep_pass"}},
        executed_removals=[cut for cut in (cuts if edit.remove_dead_space else []) if not cut.get("kept")],
        face_observations=(_load_stage(job_dir, "source_analysis").get("raw_visual_observations") if (job_dir / "source_analysis.json").is_file() else None),
        source_width=src_w, source_height=src_h,
        lufs_target=settings.lufs_target, true_peak_db=settings.true_peak_db,
    )
    clipping_style = (edited_config.get("layout") or {}).get("clipping_style")
    if clipping_style:
        from ..clipping_styles import apply_layout_plan, build_layout_plan, compose_camera_trajectory
        analysis = _load_stage(job_dir, "source_analysis") if (job_dir / "source_analysis.json").is_file() else {}
        layout = build_layout_plan(requested=clipping_style, media=ingest["media_path"], ranges=ranges,
            segments=diarize["segments"], analysis=analysis, words=cap_words, events=clip_events_out,
            assets=(edited_config.get("broll") or {}).get("local_assets") or [], clip_plan=clip.get("clip_plan"), behavior=(edited_config.get('layout') or {}).get('layout_behavior','automatic'), allow_broll=(edited_config.get('broll') or {}).get('mode')!='off')
        timeline_document['tracks']['video'][0]['camera'] = compose_camera_trajectory(
            timeline_document['tracks']['video'][0].get('camera'),
            beats_output_s=layout.get('meaningful_beats_s') or (),
            src_w=src_w, src_h=src_h, fallback_ranges=ranges, fallback_analysis=analysis, style=layout['style_id'],
        )
        apply_layout_plan(timeline_document,layout,fast=(edited_config.get("layout") or {}).get("render_profile")=="fast")
    timeline_document["generation_config_snapshot"] = run_config
    timeline_document["created_at"] = previous.get("created_at") or datetime.now(timezone.utc).isoformat()
    if edit.caption_preset and timeline_document["tracks"]["captions"]:
        timeline_document["tracks"]["captions"][0]["provenance"] = {"source": "user"}
    for overlay in edit.overlays:
        if not overlay.image_path or not Path(overlay.image_path).is_file():
            raise FileNotFoundError(f"manual overlay asset missing: {overlay.image_path}")
        timeline_document["tracks"]["overlay"].append({
            "id": overlay.id, "start_ms": round(overlay.start * 1000),
            "end_ms": round(overlay.end * 1000), "asset": overlay.image_path,
            "position": {"x": overlay.x, "y": overlay.y},
            "placement_mode": "leftover", "width_fraction": overlay.scale,
            "opacity": 1, "animation": overlay.animation,
            "provenance": {"source": "user"},
        })
    gaming = (edited_config.get('layout') or {}).get('gaming_split')
    if gaming is not None:
        from ..gaming_split import attach
        attach(timeline_document, gaming)
    caption_items = timeline_document["tracks"]["captions"]
    headline_items = timeline_document["tracks"]["headline"]
    ass_path.write_text(ass_mod.build_ass(
        cap_words if caption_items else [], clip_events_out if caption_items else [],
        preset_name=preset, emoji_ok=emoji_ok,
        style=caption_items[0]["style"] if caption_items else None,
        headline=headline_items[0] if headline_items else None,
    ))
    out_path = out_dir / f"clip_{clip_idx:02d}.mp4"
    renderer.render_timeline(
        timeline_document, out_path,
        ass_path if captions_ok and (caption_items or headline_items) else None,
        ass_mod.FONTS_DIR, progress=lambda fraction: emit(fraction, "Rendering clip..."),
    )
    if gaming is not None:
        from ..render.loudness import normalize_final_mix
        timeline_document['final_audio_loudness'] = normalize_final_mix(out_path, settings.lufs_target, settings.true_peak_db)
    check = renderer.verify_output(out_path, remap.output_duration)
    if not check["ok"]:
        raise RuntimeError("Edited clip failed render verification")
    thumbnail_headline = timeline_document.get('thumbnail_headline')
    thumbnail = renderer.write_headline_thumbnail(out_path, thumbnail_headline, emoji_ok=emoji_ok) if thumbnail_headline and captions_ok else None
    edit_timeline.save_timeline(timeline_document, timeline_path)
    entry = {
        "clip": clip_idx,
        "source_clip_index":moment_index,
        "template_id":(run_config.get("layout") or {}).get("template_id"),
        "path": str(out_path),
        "ass": str(ass_path),
        "score": clip["score"],
        "best_platform": clip["best_platform"],
        "duration": round(check["duration"], 2),
        "words": len(cap_words),
        "event_tags": len(clip_events_out),
        "edited": True,
    }
    if timeline_path:
        entry["edit_timeline"] = str(timeline_path)
    if thumbnail:
        entry["thumbnail_path"] = str(thumbnail)

    # keep render.json in sync so the review UI reflects the new file
    render_ckpt_path = job_dir / "render.json"
    if render_ckpt_path.exists():
        ckpt = json.loads(render_ckpt_path.read_text())
        outputs = ckpt["data"].get("outputs", [])
        for i, o in enumerate(outputs):
            if o["clip"] == clip_idx:
                outputs[i] = entry
                break
        else:
            outputs.append(entry)
        tmp = render_ckpt_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(ckpt))
        tmp.replace(render_ckpt_path)
    return entry
