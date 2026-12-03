"""Focused contract checks; media validation uses a tiny generated fixture."""

import base64
import json
import subprocess
from pathlib import Path

import pytest

from ideogen_pipeline import config, edit_timeline, generation_config
from ideogen_pipeline.captions.ass import Word, build_ass
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.edits import render_clip as manual_render
from ideogen_pipeline.edits.timeline import ClipEdit, Overlay
from ideogen_pipeline.render import renderer


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEOGEN_HOME", str(tmp_path / "home"))


def test_snapshot_resolves_visual_tracks_and_asset(tmp_path):
    job = queue.create_job("file", "/tmp/input.mp4", json.dumps(config.Settings().to_json()))
    # One pixel image is enough to prove that a browser data URL is replaced by
    # a stable server-side file reference before the run snapshot is taken.
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9vORMAAAAASUVORK5CYII=")
    payload = {"captions": {"preset_id": "classic", "enabled": True},
               "title_hook": {"enabled": True, "mode": "manual", "manual_text": "Big news", "preset_id": "boxed"},
               "layout": {"target_aspect_ratio": "1:1"},
               "clip_length": {"max_seconds": 30}, "broll": {"mode": "balanced"},
               "user_overrides": {"remove_silences": False, "find_clip_moment": "the reveal",
                   "media_fit": "fit", "side_inset": 10, "background": "#123456",
                   "caption_settings": {"text": "#ff0000", "active": "#00ff00", "size": 24,
                                        "font": "Anton", "mode": "karaoke", "align": "right"},
                   "positions": {"caption": {"x": 40, "y": 66}, "headline": {"x": 50, "y": 15},
                                 "logo": {"x": 80, "y": 8}},
                   "scales": {"caption": 1.5, "headline": 1.4, "logo": 2},
                   "logo": {"enabled": True, "data_url": "data:image/png;base64," + base64.b64encode(png).decode()}}}
    generation_config.save_project_config(job.id, payload)
    snapshot = generation_config.snapshot_run(job.id)
    assert snapshot["resolved_config"]["user_overrides"]["find_clip_moment"] == "the reveal"
    assert snapshot["resolved_config"]["broll"]["mode"] == "balanced"
    reference = Path(snapshot["resolved_config"]["user_overrides"]["logo"]["asset"])
    assert not reference.is_absolute()
    asset = job.dir / reference
    assert asset.is_file() and asset.read_bytes() == png
    assert "data_url" not in snapshot["resolved_config"]["user_overrides"]["logo"]
    generation_config.save_project_config(job.id, {"captions": {"enabled": False}})
    assert generation_config.get_run_snapshot(snapshot["run_id"]) == snapshot
    kwargs = dict(config=snapshot["resolved_config"], media_path="/tmp/input.mp4", clip_start=1,
                  clip_end=4, retained_ranges=[(1, 4)], words=[Word("hello", 0, 1)], events=[],
                  trajectory={"fps": 25, "frames": [[0, 0, 360, 640]]}, source_job_id=job.id,
                  generation_run_id=snapshot["run_id"], created_at=snapshot["created_at"], project_dir=job.dir)
    timeline = edit_timeline.resolve_timeline(**kwargs)
    assert timeline == edit_timeline.resolve_timeline(**kwargs)
    assert timeline["schema_version"] == "1.0"
    assert timeline["tracks"]["headline"][0]["text"] == "Big news"
    assert timeline["tracks"]["logo"][0]["scale"] == 2
    assert timeline["tracks"]["logo"][0]["asset"] == str(asset.resolve())
    assert timeline["tracks"]["video"][0]["viewport"]["aspect_ratio"] == "1:1"
    assert timeline["tracks"]["captions"][0]["style"]["base_color"] == "#ff0000"
    assert timeline["tracks"]["captions"][0]["style"]["position"] == {"x": .4, "y": .66}
    ass = build_ass([Word("hello", 0, 1)], [], style=timeline["tracks"]["captions"][0]["style"],
                    headline=timeline["tracks"]["headline"][0])
    assert "&H000000FF&" in ass and "&H0000FF00&" in ass  # red base, green active
    assert "Big news" in ass and "\\pos(432,1267)" in ass
    path = tmp_path / "edit_timeline_v1.json"
    edit_timeline.save_timeline(timeline, path)
    assert json.loads(path.read_text()) == timeline


def test_legacy_defaults_and_viewport_fit_geometry():
    legacy = generation_config.system_default_config()
    legacy["captions"]["preset_id"] = "hormozi"
    legacy_timeline = edit_timeline.resolve_timeline(
        config=legacy, media_path="source.mp4", clip_start=0, clip_end=2,
        retained_ranges=[(0, 2)], words=[], events=[], trajectory={},
        source_job_id="old", generation_run_id=None)
    assert legacy_timeline["tracks"]["video"][0]["viewport"]["aspect_ratio"] == "9:16"
    assert legacy_timeline["tracks"]["headline"] == []
    assert legacy_timeline["tracks"]["logo"] == []
    assert legacy_timeline["tracks"]["captions"][0]["style"]["preset_id"] == "hormozi"
    yellow_style = edit_timeline.resolve_caption_style({"captions": {"fill": "yellow"}})
    assert yellow_style["active_color"] == "#ffe500"
    a = edit_timeline.viewport_geometry({"layout": {"target_aspect_ratio": "1:1"},
                                         "user_overrides": {"media_fit": "fit"}})
    b = edit_timeline.viewport_geometry({"layout": {"target_aspect_ratio": "1:1"},
                                         "user_overrides": {"media_fit": "fill"}})
    assert (a["width"], a["height"]) == (b["width"], b["height"])


def test_profile_change_before_processing_does_not_change_saved_run():
    job = queue.create_job("file", "/tmp/source.mp4", json.dumps(config.Settings().to_json()))
    profile = generation_config.save_profile({"name": "Original", "config": {"captions": {"fill": "yellow"}}})
    generation_config.save_project_config(job.id, {"style_profile_id": profile["id"]})
    generation_config.save_profile({"name": "Changed", "config": {"captions": {"fill": "cyan"}}},
                                   profile_id=profile["id"])
    snapshot = generation_config.snapshot_run(job.id)
    assert snapshot["resolved_config"]["captions"]["fill"] == "yellow"


def test_caption_disable_keeps_headline_independent():
    timeline = edit_timeline.resolve_timeline(
        config={"captions": {"enabled": False}, "title_hook": {"enabled": True, "manual_text": "Title"}},
        media_path="source.mp4", clip_start=0, clip_end=2, retained_ranges=[(0, 2)],
        words=[Word("spoken", 0, 1)], events=[], trajectory={}, source_job_id="old",
        generation_run_id=None)
    assert timeline["tracks"]["captions"] == []
    assert timeline["tracks"]["headline"][0]["text"] == "Title"


def test_ass_display_modes_are_rendered_semantically():
    words = [Word("one", 0, .3), Word("two", .3, .6), Word("three", .6, .9), Word("four", .9, 1.2)]
    base = edit_timeline.resolve_caption_style({"captions": {"preset_id": "classic"}})
    one = build_ass(words, [], style={**base, "display_mode": "one-word"})
    line = build_ass(words, [], style={**base, "display_mode": "single-line", "words_per_phrase": 5})
    multi = build_ass(words, [], style={**base, "display_mode": "multi-line", "words_per_phrase": 5})
    karaoke = build_ass(words, [], style={**base, "display_mode": "karaoke", "words_per_phrase": 5})
    assert one.count("Dialogue: 0,") == 4
    assert line.count("Dialogue: 0,") == 1
    assert r"\N" in multi
    assert karaoke.count("Dialogue: 0,") == 4


def test_short_render_uses_timeline(tmp_path, monkeypatch):
    monkeypatch.setattr(renderer, "OUT_W", 360)
    monkeypatch.setattr(renderer, "OUT_H", 640)
    monkeypatch.setattr(renderer, "cuda_scale_available", lambda: False)
    monkeypatch.setattr(renderer, "nvenc_available", lambda: False)
    monkeypatch.setattr(renderer, "videotoolbox_available", lambda: False)
    source = tmp_path / "source.mp4"
    logo = tmp_path / "logo.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:r=25:d=5",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=5", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(source)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:d=0.1",
                    "-frames:v", "1", str(logo)], check=True)
    trajectory = {"fps": 25, "frames": [[0, 0, 360, 640]] * 125}
    words = [Word("DIFFERENT", .2, 1.8), Word("STYLE", 2, 3.8)]
    for label, overrides in (
        ("default", {}),
        ("styled", {"background": "#123456", "side_inset": 12, "media_fit": "fit",
                    "corner_radius": "soft", "caption_settings": {"text": "#ff0000", "active": "#00ff00", "size": 30,
                    "mode": "karaoke", "font": "Anton", "align": "center", "background": "#000000"},
                    "positions": {"caption": {"x": 50, "y": 60}, "headline": {"x": 50, "y": 14},
                                  "logo": {"x": 80, "y": 8}}, "scales": {"logo": 2},
                    "logo": {"asset": str(logo), "enabled": True}}),
    ):
        cfg = {"captions": {"enabled": True, "preset_id": "hormozi"}, "user_overrides": overrides}
        if label == "styled":
            cfg["layout"] = {"target_aspect_ratio": "1:1"}
            cfg["title_hook"] = {"enabled": True, "manual_text": "BIG HEADLINE", "preset_id": "boxed"}
        tl = edit_timeline.resolve_timeline(config=cfg, media_path=str(source), clip_start=0, clip_end=5,
            retained_ranges=[(0, 5)], words=words, events=[], trajectory=trajectory,
            source_job_id="fixture", generation_run_id="fixture", source_width=360, source_height=640)
        if label == "styled":
            tl["tracks"]["overlay"].append({"id": "existing-manual-overlay", "start_ms": 1000,
                "end_ms": 4000, "asset": str(logo), "position": {"x": .1, "y": .1},
                "placement_mode": "leftover", "width_fraction": .18,
                "opacity": 1, "animation": "pop", "provenance": {"source": "user"}})
        ass_path = tmp_path / f"{label}.ass"
        ass_path.write_text(build_ass(words, [], style=tl["tracks"]["captions"][0]["style"],
                                      headline=(tl["tracks"]["headline"] or [None])[0]))
        output = tmp_path / f"{label}.mp4"
        renderer.render_timeline(tl, output, ass_path, None, timeout=120)
        assert renderer.verify_output(output, 5)["ok"]
    assert (tmp_path / "default.mp4").read_bytes() != (tmp_path / "styled.mp4").read_bytes()


def test_manual_edit_uses_same_timeline_and_renderer(tmp_path, monkeypatch):
    job = queue.create_job("file", "/tmp/source.mp4", json.dumps(config.Settings().to_json()))
    media = job.dir / "source.mp4"
    media.write_bytes(b"fixture")
    logo = job.dir / "overlay.png"
    logo.write_bytes(b"fixture")
    assets = job.dir / "creative_assets"
    assets.mkdir()
    music = assets / "bed.wav"
    music.write_bytes(b"audio metadata fixture")
    saved_ref = r"C:\old\jobs\previous-id\creative_assets\bed.wav"
    config_record = generation_config.save_project_config(job.id, {
        "layout": {"clipping_style": "split_broll", "template_id": "dylan_dna"},
        "user_overrides": {"music_asset": saved_ref},
    })
    clips = job.dir / "clips"
    clips.mkdir()
    previous_timeline = clips / "clip_00.edit_timeline_v1.json"
    previous_timeline.write_text(json.dumps({
        "generation_config_snapshot": config_record["resolved_config"],
        "edit_decisions": {"retained_ranges_ms": [[0, 2000]]},
        "tracks": {"video": [{"camera": {
            "fps": 25, "frames": [[12, 8, 320, 576]], "cuts": [],
            "meta": {"test_join_treatment": True},
        }}]},
        "editorial_decisions": {"callouts_scheduled": [{"id": "stat-callout-1"}]},
        "layout_plan": {
            "style_id": "split_broll", "caption_preset_id": "creator", "fallback_reasons": [], "events": [{
                "layout_id": "split_top_broll", "start_s": 0, "end_s": 2,
                "secondary_media": {"asset": "overlay.png", "kind": "image", "provenance": {"source": "fixture"}},
            }],
        },
    }), encoding="utf-8")
    def plan_callouts(*, timeline, retained_ranges, asset_stem, **_):
        assert retained_ranges == [(0, 2)] and "_edit_" in asset_stem
        timeline["tracks"]["overlay"].append({
            "id": "stat-callout-1", "start_ms": 900, "end_ms": 1800,
            "provenance": {"source": "verified_transcript_callout_v1"},
        })
        timeline.setdefault("editorial_decisions", {}).update(callouts_rejected=[])

    monkeypatch.setattr("ideogen_pipeline.visual_callouts.build_visual_callouts", plan_callouts)
    monkeypatch.setattr("ideogen_pipeline.sound_design.ensure_sfx_assets", lambda **_: {
        "callout_pop": {"duration_ms": 200, "default_gain_db": -16, "asset": str(music), "sha256": "fixture"},
    })
    monkeypatch.setattr("ideogen_pipeline.render.loudness.normalize_final_mix", lambda *_: {"status": "fixture"})
    curves = job.dir / "curves.json"
    curves.write_text(json.dumps({"rms": [0.2] * 30, "grid_sec": .1}))
    stages = {
        "ingest": {"media_path": str(media), "probe": {"width": 360, "height": 640}},
        "diarize": {"segments": [{"words": [{"word": "hello", "start": .2, "end": .7}]}]},
        "events": {"timeline": [], "curves_path": str(curves)},
        "score": {"clips": [{"start": 0, "end": 2, "score": .8, "best_platform": "reels"}]},
        "render": {"outputs": [{"clip": 0, "edit_timeline": str(previous_timeline)}]},
    }
    for name, data in stages.items():
        (job.dir / f"{name}.json").write_text(json.dumps({"data": data}))
    edit = ClipEdit(start=0, end=2, caption_preset="documentary", overlays=[Overlay(id="ov", query="", image_path=str(logo),
                                                       start=.2, end=1.8, x=.1, y=.2, scale=.3)])
    manual_render.store.save(job.dir, {"0": edit})
    _, revision = manual_render.store.edit_snapshot(job.dir, 0, stages["score"]["clips"][0])
    edit_snapshot = manual_render.snapshot_edit_for_render(job.dir, 0, revision)
    manual_render.store.merge_patch(job.dir, {"0": {"caption_preset": "dylan", "overlays": []}})
    monkeypatch.setattr(manual_render, "_trajectory_for", lambda *_: pytest.fail("Published camera should be reused"))
    monkeypatch.setattr(manual_render.ffmpeg_bin, "supports_captions", lambda: True)
    monkeypatch.setattr(manual_render.ass_mod, "emoji_probe", lambda: False)
    calls = []
    def render(timeline, path, *_args, **_kwargs):
        calls.append(timeline)
        path.write_bytes(b"render output fixture")

    monkeypatch.setattr(renderer, "render_timeline", render)
    monkeypatch.setattr(renderer, "verify_output", lambda *_: {"ok": True, "duration": 2})
    result = manual_render.render_clip_edit(job.dir, 0, lambda *_: None, edit_snapshot=edit_snapshot)
    assert result["edit_timeline"]
    assert calls[0]["tracks"]["overlay"][0]["id"] == "ov"
    assert calls[0]["layout_plan"]["events"][0]["layout_id"] == "split_top_broll"
    assert calls[0]["layout_plan"]["events"][0]["secondary_media"]["asset"] == str(logo.resolve())
    camera = calls[0]["tracks"]["video"][0]["camera"]
    assert camera["frames"] == [[12, 8, 320, 576]]
    assert camera["meta"]["test_join_treatment"] is True
    assert calls[0]["camera_edit_mode"] is None
    expected = edit_timeline.resolve_caption_style({"captions": {"preset_id": "documentary"}})
    caption_style = calls[0]["tracks"]["captions"][0]["style"]
    for field in ("preset_id", "font", "uppercase", "display_mode"):
        assert caption_style[field] == expected[field]
    assert calls[0]["layout_plan"]["caption_preset_id"] == "documentary"
    assert calls[0]["generation_config_snapshot"]["captions"]["preset_id"] != "documentary"
    assert calls[0]["tracks"]["music"][0]["asset"] == str(music.resolve())
    assert calls[0]["tracks"]["sfx"][0]["trigger"] == "callout:stat-callout-1"
    assert calls[0]["generation_config_snapshot"]["user_overrides"]["music_asset"] == saved_ref
    assert calls[0]["final_audio_loudness"] == {"status": "fixture"}
    assert result["final_audio_loudness"] == {"status": "fixture"}
    assert json.loads(Path(result["edit_timeline"]).read_text()) == calls[0]

    from ideogen_pipeline.clipping_styles import conservative_fallback
    conservative_fallback(calls[0], "fixture fallback")
    assert calls[0]["tracks"]["captions"][0]["style"]["font"] == expected["font"]
    assert calls[0]["layout_plan"]["caption_preset_id"] == "documentary"


def test_audio_track_gain_and_fades_reach_filter_graph(tmp_path, monkeypatch):
    timeline = edit_timeline.resolve_timeline(
        config={}, media_path="source.mp4", clip_start=0, clip_end=2,
        retained_ranges=[(0, 2)], words=[], events=[],
        trajectory={"fps": 25, "frames": [[0, 0, 360, 640]]},
        source_job_id="fixture", generation_run_id=None)
    timeline["tracks"]["audio"][0].update(gain=.5, fade_in_ms=200, fade_out_ms=300)
    monkeypatch.setattr(renderer, "OUT_W", 360)
    monkeypatch.setattr(renderer, "OUT_H", 640)
    monkeypatch.setattr(renderer, "cuda_scale_available", lambda: False)
    monkeypatch.setattr(renderer, "nvenc_available", lambda: False)
    monkeypatch.setattr(renderer, "videotoolbox_available", lambda: False)
    calls = []
    monkeypatch.setattr(renderer, "_run_ffmpeg", lambda args, *_: calls.append(args))
    renderer.render_clip("source.mp4", tmp_path / "output.mp4", 0, 2,
                         timeline["tracks"]["video"][0]["camera"], None, None,
                         src_w=360, src_h=640, edit_timeline=timeline)
    graph = calls[0][calls[0].index("-filter_complex") + 1]
    assert "volume=0.50000" in graph
    assert "afade=t=in:st=0:d=0.200" in graph
    assert "afade=t=out:st=1.700:d=0.300" in graph


def test_production_entry_point_reads_source_cuts_camera_and_audio_from_timeline(tmp_path, monkeypatch):
    timeline = edit_timeline.resolve_timeline(
        config={}, media_path="saved-source.mp4", clip_start=1, clip_end=5,
        retained_ranges=[(1, 2), (3, 5)], words=[], events=[],
        trajectory={"fps": 25, "frames": [[0, 0, 360, 640]]},
        source_job_id="fixture", generation_run_id="run", source_width=360, source_height=640,
        lufs_target=-16, true_peak_db=-2)
    calls = []
    monkeypatch.setattr(renderer, "render_clip", lambda *args, **kwargs: calls.append((args, kwargs)))
    renderer.render_timeline(timeline, tmp_path / "result.mp4", None, None)
    args, options = calls[0]
    assert args[0] == "saved-source.mp4" and args[2:4] == (1, 5)
    assert options["retained_ranges"] == [(1, 2), (3, 5)]
    assert options["src_w"] == 360 and options["lufs"] == -16
    assert options["edit_timeline"] is timeline
