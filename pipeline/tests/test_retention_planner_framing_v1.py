"""Focused, source-only Framing Plan checks."""

import json

import pytest

from ideogen_pipeline.retention_planner.framing import (
    choose_crop, segments_from_observations, segments_from_trajectory, validate_plan,
)


def face(x, speaker="0", width=.08):
    return {"box": [x, .2, width, .2], "speaker_id": speaker, "subject_id": speaker}


def plan(segments):
    return {"schema_version": "framing_plan_v1", "source_id": "source_1",
            "candidate_id": "candidate_1", "story_id": "story_1",
            "review_reason": "source-only", "source_range_s": [0, 4],
            "source_dimensions": [1920, 1080], "segments": segments}


def test_single_speaker_centered():
    crop = choose_crop([face(.7)], active_speaker_id="0")
    assert crop["speaker_id"] == "0" and crop["reason"] == "active_speaker_face"
    assert crop["crop_box"][0] > .5


@pytest.mark.parametrize("x,expected", [(.1, "left"), (.82, "right")])
def test_face_near_edge_stays_in_safe_crop(x, expected):
    crop = choose_crop([face(x)], active_speaker_id="0")
    assert crop["presentation_mode"] == "crop"
    left, _, width, _ = crop["crop_box"]
    assert left + .03 <= x and x + .08 <= left + width - .03
    assert (left < .1) if expected == "left" else (left > .6)


def test_two_person_uncertain_uses_wider_fit():
    crop = choose_crop([face(.1, "0"), face(.8, "1")])
    assert crop["presentation_mode"] == "fit_with_padding"
    assert crop["crop_box"] == [0, 0, 1, 1]


def test_active_speaker_switch_creates_stable_segments():
    obs = [{"source_s": 0, "faces": [face(.1, "0"), face(.75, "1")], "active_speaker_id": "0"},
           {"source_s": 1, "faces": [face(.1, "0"), face(.75, "1")], "active_speaker_id": "0"},
           {"source_s": 2, "faces": [face(.1, "0"), face(.75, "1")], "active_speaker_id": "1"},
           {"source_s": 3, "faces": [face(.1, "0"), face(.75, "1")], "active_speaker_id": "1"}]
    segments = segments_from_observations(0, 4, obs, 1920, 1080)
    assert len(segments) == 2
    assert [s["speaker_id"] for s in segments] == ["0", "1"]
    assert segments[1]["transition_mode"] == "cut"
    validate_plan(plan(segments))


def test_no_face_uses_stable_center():
    crop = choose_crop([])
    assert crop["reason"] == "stable_visual_center_fallback"
    assert crop["target_center_x"] if "target_center_x" in crop else crop["crop_box"][0] > .3


def test_small_motion_is_smoothed():
    obs = [{"source_s": i, "faces": [face(x)]} for i, x in enumerate([.42, .43, .44, .43])]
    segments = segments_from_observations(0, 4, obs, 1920, 1080)
    assert len(segments) == 1
    assert segments[0]["source_end_s"] == 4


def test_cached_trajectory_merges_shot_cuts_and_covers_range():
    traj = {"clip_start": 10, "clip_end": 14, "fps": 2,
            "frames": [[1200, 0, 607.5, 1080]] * 4 + [[650, 0, 607.5, 1080]] * 4,
            "cuts": [2, 4, 6], "meta": {"speakers_canonical": {"0": [.783, .35], "1": [.497, .35]}}}
    turns = [{"start": 10, "end": 12, "speaker": 0}, {"start": 12, "end": 14, "speaker": 1}]
    segments = segments_from_trajectory(traj, turns, 1920, 1080)
    assert len(segments) == 2
    assert segments[0]["source_start_s"] == 10 and segments[-1]["source_end_s"] == 14
    assert [s["speaker_id"] for s in segments] == ["0", "1"]
    p = plan(segments);p["source_range_s"] = [10, 14]
    validate_plan(p)


def test_invalid_crop_rejected():
    segments = segments_from_observations(0, 4, [{"source_s": 0, "faces": []}], 1920, 1080)
    segments[0]["crop_box"] = [.9, 0, .3, 1]
    with pytest.raises(ValueError, match="outside source"):
        validate_plan(plan(segments))


def test_gap_rejected():
    segments = segments_from_observations(0, 4, [{"source_s": 0, "faces": [face(.4)]},
                                                   {"source_s": 2, "faces": [face(.8)]}], 1920, 1080)
    segments[1]["source_start_s"] += .5
    with pytest.raises(ValueError, match="overlap or have a gap"):
        validate_plan(plan(segments))


def test_no_evaluation_reference_in_generic_plan():
    segments = segments_from_observations(0, 4, [{"source_s": 0, "faces": [face(.4)]}], 1920, 1080)
    p = plan(segments)
    validate_plan(p)
    content = json.dumps(p).lower()
    assert "/gold/" not in content and "manual_short" not in content
