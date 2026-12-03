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
from ..artifact_paths import local_broll_artifacts, overlay_artifact, project_artifact, source_artifact
from ..render import ffmpeg_bin, renderer
from . import store
from .timeline import (
    ClipEdit, TimeRemap, detect_dead_space, migrate_pause_choices, removed_ranges,
    resolve_edit_ranges, same_source_ranges,
)
from .caption_corrections import apply_corrections
from .render_publication import new_render_paths, publish_render_entry


def _load_stage(job_dir: Path, stage: str) -> dict:
    data = json.loads((job_dir / f"{stage}.json").read_bytes())["data"]
    if stage == "ingest":
        for key in ("media_path", "audio_path"):
            resolved = source_artifact(job_dir, data.get(key))
            if resolved is not None:
                data[key] = str(resolved)
    return data


def _artifact_path(job_dir: Path, saved_path: str) -> Path:
    """Use a saved artifact path, or its project-local counterpart after relocation."""
    resolved=project_artifact(job_dir,saved_path)
    if resolved is None:
        raise FileNotFoundError('Saved project artifact is unavailable locally')
    return resolved


def _read_saved_timeline(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except UnicodeDecodeError:
        # Older Windows builds wrote timelines using the local code page.
        document = json.loads(path.read_text())
    if not isinstance(document, dict):
        raise ValueError('Saved clip timeline must be an object')
    if document.get('edit_decisions') is not None and not isinstance(document['edit_decisions'], dict):
        raise ValueError('Saved clip cut mapping must be an object')
    return document


from ..creative_templates import source_index_for_output


def _source_words(diarize: dict) -> list[dict]:
    return [word for segment in diarize['segments'] for word in segment.get('words', [])]


def _previous_edit_timeline(job_dir: Path, clip_idx: int, edit: ClipEdit) -> dict:
    try:
        rendered = _load_stage(job_dir, 'render') or {}
    except FileNotFoundError:
        rendered = {}
    output = next((row for row in rendered.get('outputs', []) if row.get('clip') == clip_idx), {})
    saved_path = output.get('edit_timeline')
    path = project_artifact(job_dir, saved_path or f'clip_{clip_idx:02d}.edit_timeline_v1.json',
                            preferred_directory='clips')
    if saved_path and path is None and edit.cut_policy == 'inherit' and edit.retained_ranges is None:
        raise ValueError('Saved cut mapping is missing. Restore the edit timeline or explicitly choose manual cuts.')
    return _read_saved_timeline(path) if path is not None else {}


def suggest_visuals_for_clip(job_dir: Path, clip_idx: int, llm_mode: str, prefer: str = 'pexels') -> ClipEdit:
    from . import visuals

    moment = source_index_for_output(job_dir, clip_idx)
    clip = _load_stage(job_dir, 'score')['clips'][moment]
    edit = store.edit_for_clip(job_dir, clip_idx, clip)
    words = _source_words(_load_stage(job_dir, 'diarize'))
    events = _load_stage(job_dir, 'events')['timeline'] if edit.remove_dead_space else []
    previous = _previous_edit_timeline(job_dir, clip_idx, edit)
    saved_ranges = (previous.get('edit_decisions') or {}).get('retained_ranges_ms')
    ranges, _ = resolve_edit_ranges(edit, words, events, saved_ranges)
    remap = TimeRemap(ranges)
    selected = [word for word in words if edit.start <= word['start'] < edit.end]
    corrected, _ = apply_corrections(selected, edit.caption_corrections)
    suggestions = visuals.suggest(job_dir, remap.remap_words(corrected), llm_mode, prefer,
                                  duration=remap.output_duration)
    return store.add_overlays(job_dir, clip_idx, edit, suggestions, verify_timing=True)


def _pause_preview(edit: ClipEdit, words: list[dict], events: list[dict], *, cuts=None) -> dict:
    ranges, proposals = resolve_edit_ranges(edit, words, events, cuts=cuts)
    if edit.cut_policy == 'inherit' and edit.retained_ranges is not None:
        proposals = [
            {'start': gap['start'], 'end': gap['end'], 'kept': False, 'active': True,
             'reason': 'Saved generated cut', 'kept_pause_indexes': []}
            for gap in removed_ranges(edit.start, edit.end, ranges)
        ]
    return {'ranges': ranges, 'cuts': proposals}


def preview_pause_cuts(job_dir: Path, draft: dict) -> dict:
    """Resolve a source trim from checkpoints without saving or opening media."""
    edit = ClipEdit.from_json(draft)
    duration = float(_load_stage(job_dir, 'ingest')['probe']['duration_sec'])
    if edit.end > duration:
        raise ValueError('Clip selection exceeds the source duration')
    words = _source_words(_load_stage(job_dir, 'diarize'))
    events = _load_stage(job_dir, 'events')['timeline']
    return _pause_preview(edit, words, events)


def context_for_clip(job_dir: Path, clip_idx: int, pad: float = 45.0) -> dict:
    """Everything the timeline UI needs, in one JSON blob."""
    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    score = _load_stage(job_dir, "score")
    moment_index=source_index_for_output(job_dir,clip_idx)
    clip = score["clips"][moment_index]
    edit, edit_revision = store.edit_snapshot(job_dir, clip_idx, clip)

    duration = float(ingest["probe"]["duration_sec"])
    win_a = max(0.0, edit.start - pad)
    win_b = min(duration, edit.end + pad)

    all_words = _source_words(diarize)
    words = [
        {"word": w["word"], "start": w["start"], "end": w["end"], "speaker": w.get("speaker", 0)}
        for w in all_words
        if win_a <= w["start"] <= win_b
    ]
    curves = json.loads(_artifact_path(job_dir, events["curves_path"]).read_bytes())
    grid = float(curves["grid_sec"])
    rms = curves["rms"][int(win_a / grid) : int(win_b / grid)]
    clip_events = [
        e for e in events["timeline"]
        if e["type"] != "pause" and e["end"] > win_a and e["start"] < win_b
    ]
    cuts = detect_dead_space(all_words, events["timeline"], edit.start, edit.end)
    migrate_pause_choices(edit, cuts)

    trajectory = None
    run_camera_mode = "cut"
    camera_path = job_dir / "camera.json"
    if camera_path.exists():
        cam = json.loads(camera_path.read_text())["data"]
        run_camera_mode = (cam.get("camera_settings") or {}).get("speaker_change") or run_camera_mode
        traj_file = cam.get("trajectories", {}).get(str(moment_index))
        if traj_file:
            trajectory_path = project_artifact(job_dir,traj_file)
            if trajectory_path is not None:
                t = json.loads(trajectory_path.read_text())
                trajectory = {
                    "fps": t.get("fps", 25),
                    "frames": t.get("frames", []),
                    "source_start": t.get("clip_start", clip["start"]),
                    "source_end": t.get("clip_end", clip["end"]),
                }

    ai_edit_plan = None
    plan_path = job_dir / "ai_edit_plan_v1.json"
    if plan_path.exists():
        plan = json.loads(plan_path.read_text())
        ai_edit_plan = next(
            (item for item in plan.get("clips") or [] if int(item.get("clip_index", -1)) == moment_index),
            None,
        )

    edit_timeline_data = None
    tl_doc = {}
    caption_style = None
    rendered = _load_stage(job_dir, "render") or {}
    output_meta = next((item for item in rendered.get("outputs", []) if item.get("clip") == clip_idx), None)
    if output_meta and output_meta.get("edit_timeline"):
        tl_file = project_artifact(job_dir,output_meta['edit_timeline'],preferred_directory='clips')
        if tl_file is not None:
            try:
                document = _read_saved_timeline(tl_file)
                tracks = document.get('tracks') or {}
                if not isinstance(tracks, dict):
                    raise ValueError('Saved clip tracks must be an object')
                captions = tracks.get('captions') or []
                caption_style = captions[0].get("style") if captions else None
                edit_timeline_data = {
                    "duration_ms": document.get("duration_ms"),
                    "edit_decisions": document.get("edit_decisions"),
                    "editorial_decisions": document.get("editorial_decisions"),
                    "overlay_track": tracks.get("overlay", []),
                    "sfx_track": tracks.get("sfx", []),
                    "music_track": tracks.get("music", []),
                    "layout_plan": document.get("layout_plan"),
                    "caption_corrections": document.get("caption_corrections"),
                    "tracks": {key: tracks.get(key, []) for key in ('captions','broll','sfx')},
                    "retention_edit": document.get("retention_edit"),
                    "final_audio_loudness": document.get("final_audio_loudness"),
                }
                tl_doc = document
            except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
                pass

    if edit.cut_policy=='inherit' and (tl_doc.get('edit_decisions') or {}).get('retained_ranges_ms'):
        inherited,_=resolve_edit_ranges(edit,all_words,events['timeline'],tl_doc['edit_decisions']['retained_ranges_ms'],cuts=cuts)
        edit.retained_ranges=[list(row) for row in inherited]
    _,correction_audit=apply_corrections(words,edit.caption_corrections)
    # Review describes the published MP4, independently of newer editor drafts.
    # A draft can move far outside the rendered source window without changing it.
    review_start, review_end = float(clip['start']), float(clip['end'])
    saved_ranges = (tl_doc.get('edit_decisions') or {}).get('retained_ranges_ms')
    if isinstance(saved_ranges,list) and saved_ranges and all(
        isinstance(row,list) and len(row)==2 and all(type(v) in (int,float) for v in row)
        and 0 <= row[0] < row[1] <= duration*1000 for row in saved_ranges
    ):
        review_start = min(row[0] for row in saved_ranges)/1000
        review_end = max(row[1] for row in saved_ranges)/1000
    review_words = [dict(word) for word in all_words if word['end'] > review_start and word['start'] < review_end]
    pause_preview = _pause_preview(edit, all_words, events['timeline'], cuts=cuts)
    published_camera = _published_camera(tl_doc, pause_preview['ranges'], edit.camera_mode)
    return {
        "clip_index": clip_idx,
        "window": {"start": win_a, "end": win_b},
        "media_path": ingest["media_path"],
        "probe": {"width": ingest["probe"]["width"], "height": ingest["probe"]["height"]},
        "trajectory": trajectory,
        "published_framing": ({"fps": published_camera.get("fps", 25), "frames": published_camera["frames"],
                               "source_start": edit.start, "source_end": edit.end, "clock": "output"}
                              if published_camera is not None else None),
        "run_camera_mode": run_camera_mode,
        "source_duration": duration,
        "edit": edit.to_json(),
        "edit_revision": edit_revision,
        "words": words,
        "rms": rms,
        "rms_grid": grid,
        "events": clip_events,
        "auto_cuts": cuts,
        "pause_preview": pause_preview,
        "ai_edit_plan": ai_edit_plan,
        "edit_timeline": edit_timeline_data,
        "caption_style": caption_style,
        "caption_correction_audit": correction_audit,
        "rendered_review": {"start":review_start, "end":review_end, "words":review_words},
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


def _cached_framing(job_dir: Path, edit: ClipEdit, settings: config.Settings, style: str, probe: dict,
                    *, camera_settings: dict | None = None, fps: float = 25) -> dict:
    from ..clipping_styles import cached_camera

    analysis = _load_stage(job_dir, "source_analysis") if (job_dir / "source_analysis.json").is_file() else {}
    camera_settings = camera_settings or {}
    return cached_camera(
        analysis, [(edit.start, edit.end)], probe['width'], probe['height'],
        style=style, speaker_change=edit.camera_mode or camera_settings.get("speaker_change") or settings.camera.speaker_change,
        pan_duration_s=camera_settings.get("pan_duration_s", settings.camera.pan_duration_s), fps=fps,
    )


def preview_framing(job_dir: Path, draft: dict) -> dict:
    """Preview a camera choice using checkpoints only, even for a legacy job."""
    edit = ClipEdit.from_json(draft)
    probe = _load_stage(job_dir, "ingest")["probe"]
    if edit.end > float(probe["duration_sec"]):
        raise ValueError("Clip selection exceeds the source duration")
    settings_path = job_dir / "settings.json"
    settings = config.Settings.from_json(json.loads(settings_path.read_bytes())) if settings_path.is_file() else config.Settings()
    camera = _load_stage(job_dir, "camera") if (job_dir / "camera.json").is_file() else {}
    fps = min(25, 6000 / (edit.end - edit.start))
    camera = _cached_framing(job_dir, edit, settings, camera.get("clipping_style") or "talking_head", probe,
                             camera_settings=camera.get("camera_settings"), fps=fps)
    return {"trajectory": {
        "fps": camera["fps"], "frames": camera["frames"],
        "source_start": edit.start, "source_end": edit.end, "clock": "source",
    }}


def _trajectory_for(job_dir: Path, clip_idx: int, edit: ClipEdit, score_clip: dict, settings: config.Settings, emit) -> dict:
    camera_path = job_dir / "camera.json"
    camera = _load_stage(job_dir, "camera") if camera_path.is_file() else {}
    if style := camera.get("clipping_style"):
        ingest = _load_stage(job_dir, "ingest")
        return _cached_framing(job_dir, edit, settings, style, ingest["probe"],
                               camera_settings=camera.get("camera_settings"))
    if not _camera_needs_redirect(job_dir, clip_idx, edit, score_clip):
        traj_path = camera["trajectories"][str(source_index_for_output(job_dir,clip_idx))]
        saved = json.loads(_artifact_path(job_dir, traj_path).read_bytes())
        if (edit.camera_mode or settings.camera.speaker_change) != "locked" or (saved.get("meta") or {}).get("speaker_change") == "locked":
            return saved

    emit(-1, "Re-directing camera for new bounds…")
    import numpy as np

    from ..camera import asd as asd_mod
    from ..camera import director
    from ..camera.detect import FaceDetector
    from ..models import registry, specs

    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    curves = json.loads(_artifact_path(job_dir, events["curves_path"]).read_bytes())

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
    return {"fps": traj.fps, "frames": traj.frames, "cuts": traj.cuts, "punches": traj.punches, "meta": traj.meta}


def _published_camera(previous: dict, ranges: list[tuple[float, float]], mode: str | None) -> dict | None:
    if not same_source_ranges(previous, ranges) or previous.get("camera_edit_mode") != mode:
        return None
    # Older manual exports recorded neither the selected camera mode nor its default.
    if "camera_edit_mode" not in previous and "caption_corrections" in previous:
        return None
    videos = (previous.get("tracks") or {}).get("video") or []
    camera = videos[0].get("camera") if videos and isinstance(videos[0], dict) else None
    if isinstance(camera, dict) and isinstance(camera.get("frames"), list) and camera["frames"]:
        if mode is not None and (camera.get("meta") or {}).get("speaker_change") != mode:
            return None
        return copy.deepcopy(camera)
    return None


def _edited_caption_words(diarize: dict, edit: ClipEdit, remap: TimeRemap, curves: dict, clip: dict):
    source_words = [
        {**word, "speaker": word.get("speaker", segment.get("speaker"))}
        for segment in diarize["segments"]
        for word in segment.get("words", [])
        if edit.start <= word["start"] < edit.end
    ]
    corrected, audit = apply_corrections(source_words, edit.caption_corrections)
    # Measure emphasis on the original source clock before removing pauses.
    source = [ass_mod.Word(text=w["word"], start=w["start"] - edit.start,
                           end=w["end"] - edit.start, speaker=w.get("speaker")) for w in source_words]
    ass_mod.mark_emphasis(source, curves["rms"], float(curves["grid_sec"]), clip_start=edit.start,
                         hook_terms=str((clip.get("clip_plan") or {}).get("hook_text") or "").split())
    for word, weighted in zip(corrected, source):
        word["emphasized"] = weighted.emphasized
    output = [ass_mod.Word(text=w["word"], start=w["start"], end=w["end"], speaker=w.get("speaker"),
                           emphasized=w["emphasized"]) for w in remap.remap_words(corrected)]
    return output, audit


def _edit_run_config(job_dir: Path, previous: dict) -> dict:
    snapshot = previous.get("generation_config_snapshot")
    if snapshot:
        return snapshot
    saved = generation_config.get_project_config(job_dir.name)
    return saved.get("saved_resolved_config") or saved["resolved_config"]


def preview_caption_cues(job_dir: Path, draft: dict) -> dict:
    edit = ClipEdit.from_json(draft)
    clip_idx = draft.get("clip", 0)
    if type(clip_idx) is not int or clip_idx < 0:
        raise ValueError("Clip index must be nonnegative")
    if edit.end > float(_load_stage(job_dir, "ingest")["probe"]["duration_sec"]):
        raise ValueError("Clip selection exceeds the source duration")
    previous = _previous_edit_timeline(job_dir, clip_idx, edit)
    tracks = previous.get("tracks") or {}
    run_config = previous.get("generation_config_snapshot") or {}
    if "captions" in tracks and not tracks["captions"]:
        return {"style": None, "cues": []}
    saved_style = (tracks.get("captions") or [{}])[0].get("style")
    if not saved_style and not run_config:
        run_config = _edit_run_config(job_dir, previous)
    if (run_config.get("captions") or {}).get("enabled") is False:
        return {"style": None, "cues": []}
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    saved_ranges = (previous.get("edit_decisions") or {}).get("retained_ranges_ms")
    ranges, _ = resolve_edit_ranges(edit, _source_words(diarize), events["timeline"], saved_ranges)
    remap = TimeRemap(ranges)
    style = copy.deepcopy(saved_style or edit_timeline.resolve_caption_style(run_config))
    if not same_source_ranges(previous, ranges):
        style.pop("layout_positions", None)
    if edit.caption_preset:
        preview = {"duration_ms": round(remap.output_duration * 1000), "tracks": {"captions": [{"style": style}]}}
        edit_timeline.apply_caption_preset_override(preview, edit.caption_preset)
        style = preview["tracks"]["captions"][0]["style"]
    style["duration_s"] = remap.output_duration
    score = _load_stage(job_dir, "score")["clips"]
    moment = source_index_for_output(job_dir, clip_idx)
    if not 0 <= moment < len(score):
        raise ValueError("Clip selection does not exist")
    curves = json.loads(_artifact_path(job_dir, events["curves_path"]).read_bytes())
    words, _ = _edited_caption_words(diarize, edit, remap, curves, score[moment])
    mode = style.get("display_mode", "one-word")
    cues = []
    for chunk in ass_mod.caption_chunks(words, style, mode):
        text = [word.text for word in chunk.words]
        for _, start, end, active in ass_mod.caption_intervals(chunk, mode, style):
            for first, last, position in ass_mod.caption_position_intervals(start, end, style):
                cue = {"start": first, "end": last, "words": text, "active": active}
                if position is not None:
                    cue["position"] = position
                cues.append(cue)
    return {"style": style, "cues": cues}


def _manual_overlay_track(job_dir: Path, edit: ClipEdit, duration_ms: int) -> list[dict]:
    track = []
    for overlay in edit.overlays:
        start_ms = round(overlay.start * 1000)
        end_ms = min(round(overlay.end * 1000), duration_ms)
        if start_ms >= end_ms:
            continue
        asset = overlay_artifact(job_dir, overlay.image_path, imported=overlay.source == 'upload')
        if asset is None:
            raise FileNotFoundError(f"Overlay image missing for {overlay.query or overlay.id!r}. Restore it to the project or remove the overlay.")
        track.append({
            "id": overlay.id, "start_ms": start_ms, "end_ms": end_ms, "asset": str(asset),
            "position": {"x": overlay.x, "y": overlay.y},
            "placement_mode": "leftover", "width_fraction": overlay.scale,
            "opacity": 1, "animation": overlay.animation,
            "provenance": {"source": "user"},
        })
    return track


def snapshot_edit_for_render(job_dir: Path, clip_idx: int, expected_revision: str) -> ClipEdit:
    clips = _load_stage(job_dir, "score")["clips"]
    moment_index = source_index_for_output(job_dir, clip_idx)
    if not 0 <= moment_index < len(clips):
        raise ValueError("Clip selection does not exist")
    edit, revision = store.edit_snapshot(job_dir, clip_idx, clips[moment_index])
    if revision != expected_revision:
        raise store.EditConflict("This clip changed in another editor. Reload before exporting.")
    return edit


def render_clip_edit(job_dir: Path, clip_idx: int, emit, *, edit_snapshot: ClipEdit | None = None) -> dict:
    """The per-clip render path. Returns the updated output entry."""
    ingest = _load_stage(job_dir, "ingest")
    diarize = _load_stage(job_dir, "diarize")
    events = _load_stage(job_dir, "events")
    score = _load_stage(job_dir, "score")
    settings = config.Settings.from_json(json.loads((job_dir / "settings.json").read_text()))
    moment_index=source_index_for_output(job_dir,clip_idx)
    clip = score["clips"][moment_index]
    edit = edit_snapshot if edit_snapshot is not None else store.edit_for_clip(job_dir, clip_idx, clip)

    # --- keep ranges + remap ------------------------------------------------
    previous = _previous_edit_timeline(job_dir, clip_idx, edit)
    previous_decisions = previous.get('edit_decisions') or {}
    saved_ranges = previous_decisions.get('retained_ranges_ms')
    all_words = _source_words(diarize)
    ranges, _ = resolve_edit_ranges(edit,all_words,events['timeline'],saved_ranges)
    # Join settings belong to the same executed gap, even if an older timeline
    # lists proposals that were disabled or a gap at the edge of the clip.
    saved_removals = previous_decisions.get('removed_ranges') if edit.cut_policy == 'inherit' else None
    executed_removals = removed_ranges(edit.start, edit.end, ranges, saved_removals)
    remap = TimeRemap(ranges)
    manual_overlays = _manual_overlay_track(job_dir, edit, round(sum(b - a for a, b in ranges) * 1000))

    # --- camera -------------------------------------------------------------
    published_camera = _published_camera(previous, ranges, edit.camera_mode)
    if published_camera is not None:
        trajectory = copy.deepcopy(published_camera)
    else:
        trajectory = _trajectory_for(job_dir, clip_idx, edit, clip, settings, emit)
        fps = float(trajectory.get("fps", 25))
        trajectory = {
            **trajectory,
            "frames": remap.remap_trajectory(trajectory["frames"], fps, edit.start),
            "cuts": remap.remap_cuts(trajectory.get("cuts") or [], fps, edit.start),
        }

    src_w, src_h = int(ingest["probe"]["width"]), int(ingest["probe"]["height"])

    # --- captions (remapped) ------------------------------------------------
    curves = json.loads(_artifact_path(job_dir, events["curves_path"]).read_bytes())
    cap_words, correction_audit = _edited_caption_words(diarize, edit, remap, curves, clip)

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
    render_paths = new_render_paths(job_dir,clip_idx)
    ass_path = render_paths['ass_path']

    # Existing manual edit controls are adapted into the same resolved edit
    # document as generation. The original run configuration remains immutable.
    emit(-1, "Rendering clip…")
    timeline_path = render_paths['timeline_path']
    run_config = _edit_run_config(job_dir, previous)
    edited_config = copy.deepcopy(run_config)
    if edit.camera_mode:
        edited_config.setdefault("user_overrides", {}).setdefault("manual_choices", {})["camera"] = True
    preset = edit.caption_preset or (edited_config.get("captions") or {}).get("preset_id") or preset
    analysis = _load_stage(job_dir, "source_analysis") if (job_dir / "source_analysis.json").is_file() else {}
    timeline_document = edit_timeline.resolve_timeline(
        config=edited_config, media_path=ingest["media_path"], clip_start=edit.start, clip_end=edit.end,
        retained_ranges=ranges, words=cap_words, events=clip_events_out,
        trajectory=trajectory, source_job_id=job_dir.name,
        generation_run_id=previous.get("generation_run_id"),
        candidate_id=clip.get("candidate_id"), clip_plan=clip.get("clip_plan") or {"hook_text": clip.get("headline"), "provenance": {"source": "legacy_deep_pass"}},
        executed_removals=executed_removals,
        face_observations=analysis.get("raw_visual_observations"),
        source_width=src_w, source_height=src_h,
        lufs_target=settings.lufs_target, true_peak_db=settings.true_peak_db,
        project_dir=job_dir,
    )
    timeline_document['caption_corrections']=correction_audit
    clipping_style = (edited_config.get("layout") or {}).get("clipping_style")
    layout = None
    if clipping_style:
        from ..clipping_styles import apply_layout_plan, build_layout_plan, compose_camera_trajectory, restore_published_layout
        layout = restore_published_layout(previous, ranges, job_dir=job_dir, media=ingest["media_path"])
        if layout is None:
            broll = edited_config.get("broll") or {}
            layout = build_layout_plan(requested=clipping_style, media=ingest["media_path"], ranges=ranges,
                segments=diarize["segments"], analysis=analysis, words=cap_words, events=clip_events_out,
                assets=local_broll_artifacts(job_dir, broll.get("local_assets") or []),
                clip_plan=clip.get("clip_plan"), behavior=(edited_config.get('layout') or {}).get('layout_behavior','automatic'), allow_broll=broll.get('mode')!='off')
        if published_camera is None:
            timeline_document['tracks']['video'][0]['camera'] = compose_camera_trajectory(
                timeline_document['tracks']['video'][0].get('camera'),
                beats_output_s=layout.get('meaningful_beats_s') or (),
                src_w=src_w, src_h=src_h, fallback_ranges=ranges, fallback_analysis=analysis, style=layout['style_id'],
            )
        apply_layout_plan(timeline_document,layout,fast=(edited_config.get("layout") or {}).get("render_profile")=="fast")
    timeline_document["generation_config_snapshot"] = run_config
    timeline_document["created_at"] = previous.get("created_at") or datetime.now(timezone.utc).isoformat()
    if manual_overlays:
        timeline_document["tracks"]["overlay"].extend(manual_overlays)
    previous_audio = previous.get("editorial_decisions") or {}
    tracks = previous.get("tracks") or {}
    overrides = edited_config.get("user_overrides") or {}
    gaming = (edited_config.get('layout') or {}).get('gaming_split')
    if gaming is not None:
        from ..gaming_split import attach
        attach(timeline_document, gaming, project_dir=job_dir)
    if published_camera is not None:
        timeline_document["tracks"]["video"][0]["camera"] = published_camera
    timeline_document["camera_edit_mode"] = edit.camera_mode
    if edit.caption_preset:
        edit_timeline.apply_caption_preset_override(timeline_document, edit.caption_preset)
    if "callouts_scheduled" in previous_audio or overrides.get("enable_visual_callouts") is True:
        from ..visual_callouts import build_visual_callouts

        evidence = analysis
        if not evidence and (job_dir / "clipping_evidence.json").is_file():
            evidence = _load_stage(job_dir, "clipping_evidence")
        build_visual_callouts(
            timeline=timeline_document, story_semantics=evidence.get("story_semantics"),
            source_words=all_words, retained_ranges=ranges, out_dir=timeline_path.parent,
            enabled=overrides.get("enable_visual_callouts", True) is not False,
            asset_stem=render_paths["out_path"].stem,
        )
        if previous_audio.get("callouts_scheduled") and not evidence.get("story_semantics"):
            timeline_document["editorial_decisions"]["callouts_rejected"].append(
                {"reason": "source_evidence_unavailable"},
            )
    has_sound_plan = (
        "sfx_scheduled" in previous_audio or "sfx_suppressed" in previous_audio
        or bool(tracks.get("music") or tracks.get("sfx") or overrides.get("music_asset"))
        or overrides.get("enable_sound_design") is True
    )
    if has_sound_plan:
        from ..sound_design import apply_timeline_sound_design
        apply_timeline_sound_design(
            timeline_document, cap_words, clip_events_out, project_dir=job_dir,
            beats_output_s=(layout or {}).get("meaningful_beats_s") or (),
        )
    caption_items = timeline_document["tracks"]["captions"]
    headline_items = timeline_document["tracks"]["headline"]
    ass_path.write_text(ass_mod.build_ass(
        cap_words if caption_items else [], clip_events_out if caption_items else [],
        preset_name=preset, emoji_ok=emoji_ok,
        style=caption_items[0]["style"] if caption_items else None,
        headline=headline_items[0] if headline_items else None,
    ))
    out_path = render_paths['out_path']
    renderer.render_timeline(
        timeline_document, out_path,
        ass_path if captions_ok and (caption_items or headline_items) else None,
        ass_mod.FONTS_DIR, progress=lambda fraction: emit(fraction, "Rendering clip..."),
    )
    if gaming is not None or has_sound_plan or previous.get("final_audio_loudness"):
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
    if "final_audio_loudness" in timeline_document:
        entry["final_audio_loudness"] = timeline_document["final_audio_loudness"]

    return publish_render_entry(job_dir,entry)
