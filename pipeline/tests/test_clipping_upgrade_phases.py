"""Regression suite for IDEOGEN Clipping Upgrade v3 (Phases 1-4)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend import server
from ideogen_pipeline import cli, clipping_styles, edit_timeline, generation_config
from ideogen_pipeline.ai_edit_plan import build_ai_edit_plan
from ideogen_pipeline.ai_edit_plan_stage import AiEditPlanStage
from ideogen_pipeline.captions.ass import Word
from ideogen_pipeline.edits.timeline import TimeRemap
from ideogen_pipeline.stages import build_clipping_stages, build_research_stages


def test_cli_and_backend_stage_parity():
    cli_names = [s.name for s in cli._stages()]
    backend_names = [s.name for s in server._stages()]
    shared_sync = [s.name for s in build_clipping_stages(include_post_render_analysis=False)]
    shared_full = [s.name for s in build_clipping_stages(include_post_render_analysis=True)]
    research_names = [s.name for s in build_research_stages()]

    assert cli_names == backend_names == shared_full
    assert len(shared_sync) == 14
    assert len(shared_full) == 15
    assert shared_sync == [
        "ingest",
        "asr",
        "diarize",
        "events",
        "clipping_evidence",
        "candidates",
        "score",
        "retention_edit_planner",
        "micro_speech_cleanup",
        "safe_edit_execution",
        "camera",
        "visual_join_treatment",
        "ai_edit_plan",
        "render",
    ]
    assert shared_full[-1] == "source_analysis"
    assert research_names == ["ingest", "asr", "diarize", "events", "source_analysis"]


def test_cold_job_vs_warm_job_evidence(tmp_path):
    clipping_evidence = {
        "story_semantics": {
            "semantic_units": [
                {
                    "semantic_unit_id": "unit_01",
                    "start_ms": 1000,
                    "end_ms": 6000,
                    "primary_story_role": "claim",
                    "confidence": 0.85,
                    "transcript": "We grew revenue to $10 million in twelve months because of this system.",
                    "references": {"segment_ids": ["seg_1"]},
                }
            ]
        },
        "source_editing": {"cuts": [], "status": "unavailable"},
    }
    safe_execution = {
        "execution_version": "safe-edit-execution-v1",
        "candidates": [
            {
                "candidate_id": "cand_01",
                "executed_removals": [],
            }
        ],
    }
    visual_join = {
        "candidates": [
            {
                "candidate_id": "cand_01",
                "joins": [
                    {
                        "cut_id": "cut_01",
                        "requires_visual_cover": True,
                        "output_join_ms": 2000,
                        "source_join_ms": 12000,
                        "suggested_cover_start_ms": 1750,
                        "suggested_cover_end_ms": 2750,
                        "suggested_source_cover_start_ms": 11750,
                        "suggested_source_cover_end_ms": 12950,
                        "selected_boundary_ms": {"left": 12000, "right": 13500},
                        "reason": "jump_cut_cover",
                    }
                ],
            }
        ]
    }
    clips = [{"candidate_id": "cand_01", "start": 0.0, "end": 15.0, "start_ms": 0, "end_ms": 15000}]
    cold_ctx = SimpleNamespace(
        prior={
            "score": {"clips": clips},
            "clipping_evidence": clipping_evidence,
            "safe_edit_execution": safe_execution,
            "visual_join_treatment": visual_join,
        },
        job_dir=tmp_path,
        generation_config={"broll": {"mode": "balanced", "presentation": "replace"}},
        generation_config_run_id="run_cold",
        emit=lambda *_: None,
    )
    cold_plan = AiEditPlanStage().run(cold_ctx)
    assert cold_plan["provenance"]["evidence_mode"] == "cold_clipping_evidence"
    clip_entry = cold_plan["clips"][0]
    assert clip_entry["opportunities"], "Cold job must still produce opportunities from clipping_evidence"
    cover_reqs = clip_entry["visual_cover_requirements"]
    assert len(cover_reqs) == 1
    assert cover_reqs[0]["start_ms"] == 11750
    assert cover_reqs[0]["end_ms"] == 12950


def test_multi_speaker_camera_preservation():
    # Two speakers alternating in a 1920x1080 source:
    # Speaker A at x=120 (0..2s) and Speaker B at x=1120 (2..4s), with a cut at frame 50.
    fps = 25
    frames_src = [[120, 0, 608, 1080] for _ in range(50)] + [[1120, 0, 608, 1080] for _ in range(50)]
    base_traj = {
        "clip_start": 10.0,
        "clip_end": 14.0,
        "fps": fps,
        "frames": frames_src,
        "cuts": [50],
        "punches": [],
        "meta": {"tracks": 2, "switch_cuts": 1, "shot_cuts": 0},
    }
    # Apply speech removal: keep [10.0, 11.5] and [12.5, 14.0] -> output duration 3.0s (75 frames)
    # Speaker switch at source t=12.0 is inside cut [11.5, 12.5], so output frame 0..37 is Speaker A, 38..74 is Speaker B!
    ranges = [(10.0, 11.5), (12.5, 14.0)]
    remap = TimeRemap(ranges)
    remapped_frames = remap.remap_trajectory(base_traj["frames"], fps, 10.0)
    remapped_cuts = remap.remap_cuts(base_traj["cuts"], fps, 10.0)
    remapped_traj = {**base_traj, "frames": remapped_frames, "cuts": remapped_cuts}

    joins = [
        {
            "cut_id": "join_1",
            "treatment": "subtle_punch_in",
            "output_join_ms": 1500,
            "scale_after": 1.05,
            "reframe_dx": 0.0,
            "reframe_dy": 0.0,
            "treatment_duration_ms": 800,
            "return_duration_ms": 200,
        }
    ]
    composed = clipping_styles.compose_camera_trajectory(
        remapped_traj,
        joins=joins,
        beats_output_s=[1.5, 2.5],
        style_zoom_cap=1.08,
        src_w=1920,
        src_h=1080,
        style="podcast_dynamic",
    )

    # Resolve timeline with a preset style ("ideogen_clean" uses 1:1 media_format)
    cfg = generation_config.system_default_config()
    cfg["layout"]["clip_style_preset_id"] = "ideogen_clean"
    tl = edit_timeline.resolve_timeline(
        config=cfg,
        media_path="source.mp4",
        clip_start=10.0,
        clip_end=14.0,
        retained_ranges=ranges,
        words=[Word("Hello", 0.1, 0.8), Word("World", 1.6, 2.4)],
        events=[],
        trajectory=composed,
        source_job_id="job_test",
        generation_run_id="run_test",
        source_width=1920,
        source_height=1080,
    )
    plan = clipping_styles.build_layout_plan(
        requested="podcast_dynamic",
        media="source.mp4",
        ranges=ranges,
        segments=[{"start": 10.0, "end": 11.5, "speaker": "A"}, {"start": 12.5, "end": 14.0, "speaker": "B"}],
        analysis={},
        words=[Word("Hello", 0.1, 0.8), Word("World", 1.6, 2.4)],
        events=[],
    )
    clipping_styles.apply_layout_plan(tl, plan, fast=True)

    final_cam = tl["tracks"]["video"][0]["camera"]
    final_frames = final_cam["frames"]
    assert len(final_frames) == 75, "Active-speaker frame count must not collapse to 1 static frame"
    assert len({tuple(f) for f in final_frames}) >= 2, "Speaker A and Speaker B distinct framing must survive"
    # Speaker A center X (~424) vs Speaker B center X (~1424)
    speaker_a_cx = final_frames[5][0] + final_frames[5][2] / 2
    speaker_b_cx = final_frames[60][0] + final_frames[60][2] / 2
    assert speaker_a_cx < 700
    assert speaker_b_cx > 1000
    # Verify non-compounding zoom bound (<= 1.12x -> height >= 1080 / 1.12 = 964)
    assert all(f[3] >= int(1080 / clipping_styles.MAX_TOTAL_ZOOM) // 2 * 2 - 2 for f in final_frames)
    assert all(0 <= f[0] and 0 <= f[1] and f[0] + f[2] <= 1920 and f[1] + f[3] <= 1080 for f in final_frames)


def test_timeline_timebase_validation():
    ranges = [(10.0, 14.0), (16.0, 20.0)]  # output duration = 8.0s (8000ms)
    remap = TimeRemap(ranges)
    assert remap.output_duration == 8.0
    # Source interval [11000, 13000] -> output [1000, 3000]
    assert remap.remap_interval_ms(11000, 13000) == (1000, 3000)
    # Source interval [14200, 15800] is inside the removed cut [14000, 16000] -> None
    assert remap.remap_interval_ms(14200, 15800) is None
    # Source interval [13000, 17000] spans across the cut -> output [3000, 5000]
    assert remap.remap_interval_ms(13000, 17000) == (3000, 5000)


def test_visual_callout_grounding_and_collision(tmp_path):
    from ideogen_pipeline.visual_callouts import build_visual_callouts

    ranges = [(0.0, 20.0)]
    words = [
        Word("We", 1.0, 1.2),
        Word("grew", 1.2, 1.5),
        Word("$10", 2.0, 2.3),
        Word("million", 2.3, 2.7),
        Word("revenue", 2.7, 3.1),
        Word("and", 4.0, 4.2),
        Word("45%", 9.0, 9.4),
        Word("margin", 9.4, 9.8),
        Word("plus", 12.0, 12.2),
        Word("99%", 16.0, 16.4),
    ]
    source_words = [
        {"word": "We", "start": 1.0, "end": 1.2, "score": 0.95},
        {"word": "grew", "start": 1.2, "end": 1.5, "score": 0.95},
        {"word": "$10", "start": 2.0, "end": 2.3, "score": 0.94},
        {"word": "million", "start": 2.3, "end": 2.7, "score": 0.92},
        {"word": "revenue", "start": 2.7, "end": 3.1, "score": 0.93},
        # Second unit at 4.5s should hit cooldown (< 6s after first callout ends)
        {"word": "50%", "start": 4.5, "end": 4.9, "score": 0.91},
        {"word": "faster", "start": 4.9, "end": 5.3, "score": 0.91},
        # Third unit at 9.0s has low ASR confidence (< 0.80) -> rejected!
        {"word": "45%", "start": 9.0, "end": 9.4, "score": 0.62},
        {"word": "margin", "start": 9.4, "end": 9.8, "score": 0.88},
        # Fourth unit at 16.0s has high confidence and is past cooldown -> scheduled!
        {"word": "99%", "start": 16.0, "end": 16.4, "score": 0.96},
        {"word": "uptime", "start": 16.4, "end": 16.8, "score": 0.95},
    ]
    story_semantics = {
        "semantic_units": [
            {
                "semantic_unit_id": "u_valid_1",
                "start_ms": 1000,
                "end_ms": 3500,
                "primary_story_role": "claim",
                "transcript": "We grew $10 million revenue in one year",
            },
            {
                "semantic_unit_id": "u_cooldown",
                "start_ms": 4400,
                "end_ms": 5500,
                "primary_story_role": "claim",
                "transcript": "It was 50% faster than before",
            },
            {
                "semantic_unit_id": "u_low_conf",
                "start_ms": 8800,
                "end_ms": 10000,
                "primary_story_role": "proof",
                "transcript": "With 45% margin across the board",
            },
            {
                "semantic_unit_id": "u_ungrounded",
                "start_ms": 11000,
                "end_ms": 13000,
                "primary_story_role": "explanation",
                "transcript": "A qualitative statement without numbers",
            },
            {
                "semantic_unit_id": "u_valid_2",
                "start_ms": 15800,
                "end_ms": 17500,
                "primary_story_role": "payoff",
                "transcript": "Reaching 99% uptime globally",
            },
        ]
    }
    tl = edit_timeline.resolve_timeline(
        config=generation_config.system_default_config(),
        media_path="source.mp4",
        clip_start=0.0,
        clip_end=20.0,
        retained_ranges=ranges,
        words=words,
        events=[],
        trajectory={"fps": 25, "frames": [[0, 0, 608, 1080]] * 500},
        source_job_id="job_callouts",
        generation_run_id="run_callouts",
        source_width=1920,
        source_height=1080,
        clip_plan={"hook_text": "HOW WE SCALED"},
    )
    res = build_visual_callouts(
        timeline=tl,
        story_semantics=story_semantics,
        source_words=source_words,
        retained_ranges=ranges,
        out_dir=tmp_path,
        clip_index=0,
    )
    scheduled = res["scheduled"]
    rejected = res["rejected"]
    assert len(scheduled) == 2
    assert scheduled[0]["callout_meta"]["stat_text"] == "$10 MILLION"
    assert scheduled[1]["callout_meta"]["stat_text"] == "99%"
    assert Path(scheduled[0]["asset"]).is_file()
    assert Path(scheduled[1]["asset"]).is_file()
    # Check rejection reasons for cooldown and low_asr_word_confidence
    reasons = {r["semantic_unit_id"]: r["reason"] for r in rejected}
    assert reasons.get("u_cooldown") == "cooldown_active"
    assert reasons.get("u_low_conf") == "low_asr_word_confidence"
    # Ensure safe Y placement did not collide with headline at y=0.16 or captions at y=0.78
    for item in scheduled:
        assert 0.20 <= item["position"]["y"] <= 0.72


def test_missing_broll_graceful_degradation(tmp_path):
    ranges = [(10.0, 22.0)]
    ai_edit_clip = {
        "candidate_id": "cand_broll",
        "opportunities": [],
        "visual_cover_requirements": [
            {
                "cut_id": "cut_jump_1",
                "start_ms": 13500,
                "end_ms": 15000,
                "reason": "visible speaker jump at cut_jump_1",
            }
        ],
    }
    plan = clipping_styles.build_layout_plan(
        requested="talking_head",
        media=tmp_path / "source.mp4",
        ranges=ranges,
        segments=[{"start": 10.0, "end": 22.0, "speaker": "A"}],
        analysis={},
        words=[Word("Hello", 1.0, 1.5), Word("world", 5.0, 5.5)],
        events=[],
        assets=[],  # Zero local B-roll assets!
        ai_edit_clip=ai_edit_clip,
    )
    clipping_styles.validate_layout_plan(plan, 12.0)
    assert any(e["layout_id"] == "tight_subject" for e in plan["events"]), "Missing B-roll cover must degrade to tight_subject"
    assert any("no matching B-roll asset" in r for r in plan["fallback_reasons"])


def test_audio_mixing_sync_and_peak_safety(tmp_path, monkeypatch):
    import subprocess
    from ideogen_pipeline.render import renderer
    from ideogen_pipeline.render.ffmpeg_bin import ffmpeg
    from ideogen_pipeline.sound_design import build_sound_design_plan, ensure_sfx_assets

    monkeypatch.setattr(renderer, "OUT_W", 360)
    monkeypatch.setattr(renderer, "OUT_H", 640)
    monkeypatch.setattr(renderer, "cuda_scale_available", lambda: False)
    monkeypatch.setattr(renderer, "nvenc_available", lambda: False)
    monkeypatch.setattr(renderer, "videotoolbox_available", lambda: False)

    source = tmp_path / "source_speech.mp4"
    music = tmp_path / "music_bed.wav"
    subprocess.run(
        [
            ffmpeg(), "-v", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=25:duration=10",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=10",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-shortest", str(source),
        ],
        check=True,
    )
    subprocess.run(
        [
            ffmpeg(), "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=110:duration=12",
            "-ar", "48000", "-ac", "2", str(music),
        ],
        check=True,
    )

    catalog = ensure_sfx_assets(cache_dir=tmp_path / "sfx_cache")
    assert set(catalog.keys()) == {"soft_impact", "clean_whoosh", "subtle_riser", "callout_pop"}
    for item in catalog.values():
        assert Path(item["asset"]).is_file() and len(item["sha256"]) == 64

    words = [
        Word("Opening", 0.5, 0.9, False),
        Word("EMPHASIZED", 3.5, 3.9, True),  # Beat at 3.6s overlaps emphasized word -> must be suppressed or shifted!
        Word("Normal", 7.0, 7.5, False),
    ]
    events = [
        {"type": "laugh", "start": 5.8, "end": 6.6},  # Beat at 6.0s overlaps laugh -> must be suppressed!
    ]
    cfg = generation_config.system_default_config()
    cfg["title_hook"] = {"enabled": True, "mode": "manual", "manual_text": "SOUND DESIGN TEST"}
    tl = edit_timeline.resolve_timeline(
        config=cfg,
        media_path=str(source),
        clip_start=0.0,
        clip_end=10.0,
        retained_ranges=[(0.0, 10.0)],
        words=words,
        events=events,
        trajectory={"fps": 25, "frames": [[0, 0, 360, 640]] * 250},
        source_job_id="job_audio",
        generation_run_id="run_audio",
        source_width=360,
        source_height=640,
    )
    plan_res = build_sound_design_plan(
        timeline=tl,
        words=words,
        events=events,
        beats_output_s=[3.6, 6.0, 8.2],
        cache_dir=tmp_path / "sfx_cache",
        max_sfx_per_10s=3.0,
        music_asset=str(music),
    )
    scheduled = plan_res["scheduled"]
    suppressed = plan_res["suppressed"]
    # Beat at 6.0s must be suppressed due to laugh reaction
    assert any(s.get("reason") == "protected_vocal_reaction" for s in suppressed)
    # Beat at 3.6s must be suppressed due to emphasized word protection
    assert any(s.get("reason") == "speech_protection_emphasized_word" for s in suppressed)
    # Hook entry (80ms) and beat at 8.2s both use soft_impact.wav -> test input deduplication!
    assert len(scheduled) == 2
    assert scheduled[0]["kind"] == scheduled[1]["kind"] == "soft_impact"
    assert len(tl["tracks"]["music"]) == 1

    out_mp4 = tmp_path / "rendered_audio_mix.mp4"
    renderer.render_timeline(tl, out_mp4, None, None, timeout=120)
    verify = renderer.verify_output(out_mp4, 10.0)
    assert verify["ok"], f"Rendered audio mix failed verification: {verify}"


def test_style_dna_preference_preservation():
    from ideogen_pipeline.video_intelligence.calibration import predictions
    from ideogen_pipeline.video_intelligence.style_learning import (
        apply_style_timeline,
        build_profiles,
        learned_template,
    )
    from test_reference_style_blueprint_v1 import inputs

    b, r = inputs()
    b["artifacts"]["result"]["uri"] = "artifact:sha256:" + "a" * 64
    reviews = [
        {
            "baseline_id": b["baseline_id"],
            "observation_id": o["observation_id"],
            "prediction_sha256": o["prediction_sha256"],
            "human_verdict": "CORRECT",
            "review_id": f"rev_{i}",
        }
        for i, o in enumerate(predictions(r))
    ]
    prof = build_profiles([(b, r)], reviews)[0]
    tmpl = learned_template(prof)

    # Create a timeline with authoritative 2-speaker camera tracking (100 frames, Speaker A -> Speaker B)
    frames_src = [[120, 0, 608, 1080] for _ in range(50)] + [[1120, 0, 608, 1080] for _ in range(50)]
    tl = {
        "duration_ms": 4000,
        "canvas": {"width": 1080, "height": 1920, "background": "#000000"},
        "generation_config_snapshot": {"user_overrides": {}},
        "edit_decisions": {"retained_ranges_ms": [[0, 4000]]},
        "layout_plan": {"meaningful_beats_s": [2.0]},
        "tracks": {
            "video": [
                {
                    "viewport": {},
                    "source": {"width": 1920, "height": 1080},
                    "camera": {
                        "fps": 25,
                        "frames": frames_src,
                        "cuts": [50],
                        "meta": {"tracks": 2, "switch_cuts": 1},
                    },
                }
            ],
            "captions": [{"style": {}}],
            "headline": [{"style": {}, "text": "Creator Style Hook"}],
            "logo": [],
            "broll": [],
            "music": [],
            "sfx": [],
        },
    }
    apply_style_timeline(tl, tmpl)
    cam = tl["tracks"]["video"][0]["camera"]
    assert cam["meta"].get("authoritative_speaker_tracking_preserved") is True
    assert len(cam["frames"]) == 100, "Learned style must not overwrite active-speaker trajectory with 1 static frame"
    assert cam["frames"][10][0] < 700 and cam["frames"][80][0] > 900, "Both speakers must remain framed"

    # Also verify unreviewed style with allow_preview_style=True works without bypassing safety gates
    unreviewed_prof = build_profiles([(b, r)], [])[0]
    unreviewed_tmpl = learned_template(unreviewed_prof)
    assert not unreviewed_tmpl["execution_enabled"]
    with pytest.raises(ValueError, match="review"):
        apply_style_timeline(tl, unreviewed_tmpl)
    tl["generation_config_snapshot"]["user_overrides"]["allow_preview_style"] = True
    apply_style_timeline(tl, unreviewed_tmpl)
    assert tl["learned_style_plan"]["preview_only"] is True


def test_dylan_page_broll_and_push_transition(tmp_path, monkeypatch):
    """Verify 1:1 Dylan Page split (42.2% top B-roll + 200ms push_down/pull_up) and full 9:16 B-roll render."""
    import subprocess
    from ideogen_pipeline.render import renderer
    from ideogen_pipeline.render.ffmpeg_bin import ffmpeg
    from ideogen_pipeline.sound_design import build_sound_design_plan

    monkeypatch.setattr(renderer, "OUT_W", 360)
    monkeypatch.setattr(renderer, "OUT_H", 640)
    monkeypatch.setattr(renderer, "cuda_scale_available", lambda: False)
    monkeypatch.setattr(renderer, "nvenc_available", lambda: False)
    monkeypatch.setattr(renderer, "videotoolbox_available", lambda: False)

    source = tmp_path / "source.mp4"
    broll_split = tmp_path / "broll_landscape.mp4"
    broll_full = tmp_path / "broll_portrait.mp4"
    for p, size, freq in [
        (source, "640x360", 220),
        (broll_split, "640x360", 330),
        (broll_full, "360x640", 440),
    ]:
        subprocess.run(
            [
                ffmpeg(), "-v", "error", "-y",
                "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=25:duration=16",
                "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=16",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-shortest", str(p),
            ],
            check=True,
        )

    assets = [
        {
            "asset_id": "pexels_1_split_top_broll",
            "asset": str(broll_split),
            "kind": "video",
            "source_start_s": 0.0,
            "layout": "split_top_broll",
            "target_start_s": 2.0,
            "target_end_s": 5.5,
            "transition_in": "push_down",
            "transition_out": "pull_up",
            "transition_duration_s": 0.20,
            "split_ratio": 0.422,
            "full_bleed": False,
            "tags": ["purgatoriu", "zile"],
            "provenance": {"origin": "pexels_video_v1", "pexels_id": 1, "query": "fire flames"},
        },
        {
            "asset_id": "pexels_2_full_broll",
            "asset": str(broll_full),
            "kind": "video",
            "source_start_s": 0.0,
            "layout": "full_broll",
            "target_start_s": 8.5,
            "target_end_s": 12.0,
            "transition_in": "fade",
            "transition_out": "fade",
            "transition_duration_s": 0.14,
            "split_ratio": None,
            "full_bleed": True,
            "tags": ["lumina", "cer"],
            "provenance": {"origin": "pexels_video_v1", "pexels_id": 2, "query": "dramatic clouds"},
        },
    ]
    words = [Word("După", 0.5, 0.9), Word("40", 2.2, 2.6, True), Word("zile", 2.6, 3.1), Word("lumină", 9.0, 9.6)]
    plan = clipping_styles.build_layout_plan(
        requested="talking_head",
        media=source,
        ranges=[(0.0, 15.0)],
        segments=[{"start": 0.0, "end": 15.0, "speaker": "A"}],
        analysis={},
        words=words,
        events=[],
        assets=assets,
        allow_broll=True,
    )
    layouts = [e["layout_id"] for e in plan["events"]]
    assert layouts == ["full_subject", "split_top_broll", "full_subject", "full_broll", "full_subject"]
    assert plan["events"][1]["split_ratio"] == 0.422
    assert plan["events"][1]["transition_in"] == "push_down"
    assert plan["events"][3]["full_bleed"] is True

    tl = edit_timeline.resolve_timeline(
        config=generation_config.system_default_config(),
        media_path=str(source),
        clip_start=0.0,
        clip_end=15.0,
        retained_ranges=[(0.0, 15.0)],
        words=words,
        events=[],
        trajectory={"fps": 25, "frames": [[140, 0, 360, 360]] * 375},
        source_job_id="job_dylan",
        generation_run_id="run_dylan",
        source_width=640,
        source_height=360,
    )
    clipping_styles.apply_layout_plan(tl, plan)
    tl["render_profile"] = {"id": "test_360", "width": 360, "height": 640}
    tl["canvas"].update(width=360, height=640)
    sfx_res = build_sound_design_plan(
        timeline=tl,
        words=words,
        events=[],
        cache_dir=tmp_path / "sfx_cache",
        max_sfx_per_10s=2.5,
    )
    assert any(s["kind"] == "clean_whoosh" for s in sfx_res["scheduled"])

    out_mp4 = tmp_path / "dylan_page_out.mp4"
    renderer.render_timeline(tl, out_mp4, None, None, timeout=120)
    assert renderer.verify_output(out_mp4, 15.0)["ok"]




