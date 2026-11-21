"""Synthetic crop/scale/overlay images only; no Gold media or models."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from ideogen_pipeline.reverse_edit import AssetSignature, analyze
from ideogen_pipeline.reverse_edit.visual_alignment import (FrameFeatures, describe_frame,
                                                              local_visual_candidates, match_features)


@pytest.fixture
def textured_frame():
    rng = np.random.default_rng(61)
    image = rng.integers(0, 256, size=(320, 480), dtype=np.uint8)
    for index in range(35):
        x, y = int(rng.integers(20, 440)), int(rng.integers(20, 290))
        cv2.circle(image, (x, y), int(rng.integers(4, 15)), int(rng.integers(20, 240)), 2)
    return image


@pytest.mark.parametrize("transform", ["scaled", "crop", "zoom", "overlay"])
def test_orb_matches_cropped_scaled_zoomed_or_covered_frame(textured_frame, transform):
    image = textured_frame.copy()
    if transform == "scaled":
        image = cv2.resize(image, (960, 640))
    elif transform == "crop":
        image = cv2.resize(image[45:280, 70:420], (700, 470))
    elif transform == "zoom":
        image = cv2.resize(image[15:305, 20:460], (500, 330))
    else:
        cv2.rectangle(image, (0, 0), (480, 55), 0, -1)
        cv2.putText(image, "NEWS HEADLINE", (50, 38), cv2.FONT_HERSHEY_SIMPLEX, 1, 255, 3)
    result = match_features(describe_frame(image), describe_frame(textured_frame))
    assert result is not None
    assert result["inliers"] >= 8
    assert result["inlier_fraction"] >= .5


def test_unrelated_frame_abstains(textured_frame):
    unrelated = np.random.default_rng(210).integers(0, 256, size=textured_frame.shape, dtype=np.uint8)
    assert match_features(describe_frame(unrelated), describe_frame(textured_frame)) is None


def test_static_frame_repeated_across_time_does_not_form_temporal_run(monkeypatch):
    from ideogen_pipeline.reverse_edit import visual_alignment

    def fake_frames(path, *_):
        times = [2000] if str(path).endswith("source.mp4") else [0, 500, 1000]
        return [FrameFeatures(ms, np.empty((0, 2), dtype=np.float32), None) for ms in times]

    monkeypatch.setattr(visual_alignment, "_frame_stream", fake_frames)
    monkeypatch.setattr(visual_alignment, "match_features", lambda *_: {
        "matches": 40, "inliers": 30, "inlier_fraction": .75, "scale": 1.0})
    rows = [{"decision": "KEEP", "final_start_ms": 0, "final_end_ms": 1500,
             "source_start_ms": 1500, "source_end_ms": 3000}]
    candidates, details = local_visual_candidates(source_path="source.mp4", short_path="short.mp4",
                                                   alignment=rows, source_duration_ms=5000,
                                                   short_duration_ms=1500)
    assert candidates == []
    assert details["weak_matches"] == 3


def _frames(seed: int, count: int) -> list[list[float]]:
    values = np.random.default_rng(seed).normal(size=(count, 12))
    values /= np.linalg.norm(values, axis=1)[:, None]
    return values.tolist()


def _visual_candidate(final_start: int, source_start: int, length_ms: int, count: int) -> dict:
    return {"final_start_ms": final_start, "final_end_ms": final_start + length_ms,
            "source_start_ms": source_start, "source_end_ms": source_start + length_ms,
            "confidence": .79,
            "evidence": [{"kind": "visual_local_feature_match", "sampled_frames": count,
                          "mean_matches": 18, "mean_inliers": 12,
                          "mean_inlier_fraction": .67}]}


def test_visual_evidence_strengthens_existing_audio_span():
    source_audio = _frames(22, 20)
    source = AssetSignature(asset_id="src", duration_ms=5000, audio_frames=source_audio)
    short = AssetSignature(asset_id="short", duration_ms=2000, audio_frames=source_audio[4:12])
    baseline = analyze(short=short, source=source, mode="exact_source")
    revised = analyze(short=short, source=source, mode="exact_source",
                      visual_candidates=[_visual_candidate(0, 1000, 2000, 4)])
    assert revised["alignment"][0]["confidence"] > baseline["alignment"][0]["confidence"]
    assert any(e["kind"] == "visual_local_feature_match" for e in revised["alignment"][0]["evidence"])
    assert revised["diagnostics"]["visual_supported_coverage_percent"] == 100
    assert revised["diagnostics"]["per_evidence_similarity"]


def test_visual_coverage_counts_matched_frame_interval_not_entire_fused_row():
    source_audio = _frames(45, 20)
    source = AssetSignature(asset_id="src", duration_ms=5000, audio_frames=source_audio)
    short = AssetSignature(asset_id="short", duration_ms=2000, audio_frames=source_audio[4:12])
    visual = _visual_candidate(0, 1000, 1000, 2)
    visual["evidence"][0].update({"final_start_ms": 0, "final_end_ms": 1000})
    doc = analyze(short=short, source=source, mode="exact_source", visual_candidates=[visual])
    assert doc["alignment"][0]["final_end_ms"] == 2000
    assert doc["diagnostics"]["visual_supported_coverage_percent"] == 50


def test_visual_only_reorder_does_not_create_move_or_cut():
    source_audio = _frames(71, 24)
    source = AssetSignature(asset_id="src", duration_ms=6000, audio_frames=source_audio)
    short = AssetSignature(asset_id="short", duration_ms=2500,
                           audio_frames=source_audio[12:16] + [[0.0] * 12 for _ in range(6)])
    doc = analyze(short=short, source=source, mode="exact_source",
                  visual_candidates=[_visual_candidate(1000, 500, 1500, 3)])
    assert "MOVE" not in [row["decision"] for row in doc["alignment"]]
    assert doc["removed_ranges"] == []
