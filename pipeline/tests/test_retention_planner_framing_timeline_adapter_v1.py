"""Focused FramingPlan -> canonical camera-track mapping tests."""

import copy
import json

import pytest

from ideogen_pipeline.retention_planner.framing_timeline_adapter import (
    apply_framing_plan_to_timeline, map_segments_to_output,
)


def timeline(ranges=((0, 10),)):
    duration = round(sum(b - a for a, b in ranges) * 1000)
    return {"schema_version": "1.0", "candidate_id": "arbitrary_variant",
            "duration_ms": duration, "created_at": "frozen", "generation_run_id": "job:any",
            "experimental_provenance": {"source_hash": "abc", "decision_path": "decision.json"},
            "edit_decisions": {"retained_ranges_ms": [[round(a * 1000), round(b * 1000)] for a, b in ranges],
                               "removed_ranges": [{"start": 3, "end": 5}] if len(ranges) > 1 else []},
            "tracks": {"video": [{"id": "source-video", "source": {"in_ms": 0, "out_ms": 10000,
                                                          "width": 1920, "height": 1080},
                                  "camera": {"fps": 30, "frames": [[656, 0, 606, 1080]]},
                                  "viewport": {"fit_mode": "fill"}}],
                       "captions": [{"words": [{"text": "test"}]}],
                       "audio": [{"asset": "source.mp4"}], "headline": [{"text": "unchanged"}],
                       "overlay": [], "logo": [], "broll": [], "music": [], "sfx": []}}


def segment(start, end, x=.6, speaker="0", transition="hold"):
    return {"source_start_s": start, "source_end_s": end,
            "crop_box": [x, 0, .316406, 1], "presentation_mode": "crop",
            "target_center_x": x + .316406 / 2, "target_center_y": .5,
            "speaker_id": speaker, "subject_id": None, "confidence": "medium",
            "reason": "cached face", "transition_mode": transition}


def plan(segments):
    return {"schema_version": "framing_plan_v1", "source_id": "source_abc",
            "candidate_id": "candidate_any", "story_id": "story_any",
            "source_range_s": [0, 10], "source_dimensions": [1920, 1080],
            "output_aspect_ratio": "9:16", "review_reason": "source-only",
            "segments": segments, "provenance": {}}


def test_one_framing_segment():
    result = apply_framing_plan_to_timeline(timeline(), plan([segment(0, 10)]))
    camera = result["tracks"]["video"][0]["camera"]
    assert len(camera["frames"]) == 300
    assert camera["frames"][0][0] > 1100
    assert camera["frames"][-1] == camera["frames"][0]


def test_two_speaker_segments():
    result = apply_framing_plan_to_timeline(timeline(), plan([segment(0, 3, .6), segment(3, 10, .3, "1", "cut")]))
    camera = result["tracks"]["video"][0]["camera"]
    assert camera["frames"][0][0] > camera["frames"][-1][0]
    assert camera["cuts"] == [90]
    assert [x["speaker_id"] for x in camera["mapped_segments"]] == ["0", "1"]


def test_framing_across_removed_source_gap():
    t = timeline(((0, 3), (5, 10)))
    mapped = map_segments_to_output(plan([segment(0, 10)]), t)
    assert [(x["source_start_s"], x["source_end_s"], x["output_start_s"], x["output_end_s"])
            for x in mapped] == [(0, 3, 0, 3), (5, 10, 3, 8)]
    assert len(apply_framing_plan_to_timeline(t, plan([segment(0, 10)]))["tracks"]["video"][0]["camera"]["frames"]) == 240


def test_segment_trimming():
    mapped = map_segments_to_output(plan([segment(0, 4), segment(4, 10, .3, "1", "cut")]),
                                    timeline(((2, 6),)))
    assert [(x["source_start_s"], x["source_end_s"]) for x in mapped] == [(2, 4), (4, 6)]
    assert [(x["output_start_s"], x["output_end_s"]) for x in mapped] == [(0, 2), (2, 4)]


def test_invalid_crop_rejected():
    p = plan([segment(0, 10)])
    p["segments"][0]["crop_box"][0] = .9
    with pytest.raises(ValueError, match="outside source"):
        apply_framing_plan_to_timeline(timeline(), p)


def test_semantic_edit_unchanged():
    original = timeline(((0, 3), (5, 10)))
    frozen = copy.deepcopy(original)
    updated = apply_framing_plan_to_timeline(original, plan([segment(0, 10)]))
    assert original == frozen
    assert updated["edit_decisions"] == original["edit_decisions"]
    assert updated["experimental_provenance"] == original["experimental_provenance"]


def test_captions_unchanged():
    original = timeline()
    updated = apply_framing_plan_to_timeline(original, plan([segment(0, 10)]))
    assert updated["tracks"]["captions"] == original["tracks"]["captions"]
    assert updated["tracks"]["audio"] == original["tracks"]["audio"]


def test_duration_unchanged():
    original = timeline(((0, 3), (5, 10)))
    updated = apply_framing_plan_to_timeline(original, plan([segment(0, 10)]))
    assert updated["duration_ms"] == original["duration_ms"] == 8000


def test_unsupported_smooth_transition_falls_back_to_cut():
    updated = apply_framing_plan_to_timeline(timeline(), plan([
        segment(0, 3), segment(3, 10, .3, "1", "smooth_pan")]))
    mapped = updated["tracks"]["video"][0]["camera"]["mapped_segments"]
    assert mapped[1]["requested_transition"] == "smooth_pan"
    assert mapped[1]["effective_transition"] == "cut"


def test_no_fixed_clip_count_assumption():
    t = timeline();t["candidate_id"] = "job999:variant_47"
    assert apply_framing_plan_to_timeline(t, plan([segment(0, 10)]))["candidate_id"] == "job999:variant_47"


def test_no_evaluation_reference_leak():
    updated = apply_framing_plan_to_timeline(timeline(), plan([segment(0, 10)]))
    content = json.dumps(updated).lower()
    assert "/gold/" not in content and "manual_short" not in content


def test_uncovered_interval_uses_existing_camera_fallback():
    t = timeline(((0, 10),))
    p = plan([segment(0, 10)])
    p["source_range_s"] = [2, 8]
    p["segments"] = [segment(2, 8)]
    result = apply_framing_plan_to_timeline(t, p)
    frames = result["tracks"]["video"][0]["camera"]["frames"]
    assert frames[0] == [656, 0, 606, 1080]
    assert frames[90][0] > 1100
    assert frames[-1] == [656, 0, 606, 1080]


def test_unsupported_fit_abstains():
    p = plan([segment(0, 10)])
    p["segments"][0].update({"presentation_mode": "fit_with_padding", "crop_box": [0, 0, 1, 1]})
    with pytest.raises(ValueError, match="needs renderer support"):
        apply_framing_plan_to_timeline(timeline(), p)
