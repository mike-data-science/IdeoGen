"""Synthetic-only Reverse Edit Analyzer tests; no models or real media."""

from __future__ import annotations

import json
import wave

import numpy as np
import pytest

from ideogen_pipeline.reverse_edit import (AssetSignature, analyze, analyze_media, load_analysis,
                                              load_job_artifacts, save_analysis, validate)


def _tone_frames(frequencies: list[int]) -> np.ndarray:
    t = np.arange(2000) / 8000
    return np.concatenate([(.5 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
                           for frequency in frequencies])


def _wav(path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes((samples * 32767).astype("<i2").tobytes())


@pytest.fixture
def assets(tmp_path):
    frequencies = [110, 170, 235, 310, 430, 560, 740, 950, 1250, 1650, 2150, 2850,
                   125, 185, 265, 350]
    frames = _tone_frames(frequencies).reshape(16, 2000)
    source_path = tmp_path / "source.wav"
    short_path = tmp_path / "short.wav"
    reordered_path = tmp_path / "reordered.wav"
    decoy_path = tmp_path / "decoy.wav"
    _wav(source_path, frames.reshape(-1))
    _wav(short_path, np.concatenate([frames[2:6].reshape(-1), frames[9:13].reshape(-1)]))
    _wav(reordered_path, np.concatenate([frames[9:13].reshape(-1), frames[2:6].reshape(-1)]))
    _wav(decoy_path, _tone_frames([3700] * 16))
    return {
        "source": AssetSignature.from_asset(asset_id="src-a", duration_ms=4000, audio_path=source_path),
        "short": AssetSignature.from_asset(asset_id="edit-a", duration_ms=2000, audio_path=short_path),
        "reordered": AssetSignature.from_asset(asset_id="edit-b", duration_ms=2000, audio_path=reordered_path),
        "decoy": AssetSignature.from_asset(asset_id="src-decoy", duration_ms=4000, audio_path=decoy_path),
    }


def test_exact_source_keep_cut_and_unknown_source_exterior(assets):
    doc = analyze(short=assets["short"], mode="exact_source", source=assets["source"])
    matched = [row for row in doc["alignment"] if row["decision"] != "UNKNOWN"]
    assert [(row["final_start_ms"], row["source_start_ms"], row["decision"]) for row in matched] == [
        (0, 500, "KEEP"), (1000, 2250, "KEEP")]
    assert [(row["source_start_ms"], row["source_end_ms"]) for row in doc["removed_ranges"]] == [(1500, 2250)]
    assert doc["removed_ranges"][0]["reason_hypothesis"] is None
    assert doc["source_resolution"]["confidence"] == 1


def test_reordered_source_segment_is_move(assets):
    doc = analyze(short=assets["reordered"], mode="exact_source", source=assets["source"])
    assert [(row["source_start_ms"], row["decision"]) for row in doc["alignment"]] == [
        (2250, "KEEP"), (500, "MOVE")]


def test_half_second_audio_only_reorder_abstains_and_cannot_create_cut(assets, monkeypatch):
    from ideogen_pipeline.reverse_edit import alignment

    source = assets["source"]
    short = AssetSignature(asset_id="short-brief-reorder", duration_ms=1500)
    matches = [
        {"final_start_ms": 0, "final_end_ms": 1000, "source_start_ms": 2250,
         "source_end_ms": 3250, "confidence": .9, "evidence": [{"kind": "audio_spectral_match"}]},
        {"final_start_ms": 1000, "final_end_ms": 1500, "source_start_ms": 500,
         "source_end_ms": 1000, "confidence": .9, "evidence": [{"kind": "audio_spectral_match"}]},
    ]
    monkeypatch.setattr(alignment, "_audio_matches", lambda *_, vocal=False: [] if vocal else matches)
    rows, removals, _ = alignment.align_with_details(short, source)
    assert [row["decision"] for row in rows] == ["KEEP", "UNKNOWN"]
    assert any(e["kind"] == "reorder_insufficient_independent_evidence"
               for e in rows[-1]["evidence"])
    assert removals == []


def test_probable_source_discovery_shortlists_and_fine_aligns(assets):
    doc = analyze(short=assets["short"], mode="probable_source",
                  candidate_sources=[assets["decoy"], assets["source"]])
    assert doc["candidate_rankings"][0]["source_id"] == "src-a"
    assert doc["source_resolution"]["status"] == "probable_source"
    assert doc["source_resolution"]["source_id"] == "src-a"
    assert len([row for row in doc["alignment"] if row["decision"] == "KEEP"]) == 2


def test_audio_only_probable_source(assets):
    audio_source = AssetSignature.from_dict({**assets["source"].to_dict(), "media_kind": "audio"})
    doc = analyze(short=assets["short"], mode="probable_source", candidate_sources=[audio_source])
    assert doc["source_resolution"]["status"] == "audio_only"
    assert doc["alignment_status"] == "available"
    assert doc["visual_edits"] == []


def test_ambiguous_probable_sources_abstain(assets):
    duplicate = AssetSignature.from_dict({**assets["source"].to_dict(), "asset_id": "src-copy"})
    doc = analyze(short=assets["short"], mode="probable_source",
                  candidate_sources=[assets["source"], duplicate])
    assert doc["source_resolution"]["status"] == "unavailable"
    assert doc["source_resolution"]["evidence"][0]["kind"] == "ambiguous_top_source_candidates"
    assert doc["removed_ranges"] == []


def test_silent_internal_source_gap_is_only_a_hypothesis(assets):
    source = AssetSignature.from_dict(assets["source"].to_dict())
    source.audio_frames[6:9] = [[0.0] * 12 for _ in range(3)]
    doc = analyze(short=assets["short"], mode="exact_source", source=source)
    events = [item for item in doc["audio_edits"] if item["type"] == "silence_removal_candidate"]
    assert len(events) == 1
    assert events[0]["source"] == "derived"
    assert events[0]["confidence"] < doc["removed_ranges"][0]["confidence"]


def test_frame_only_exact_source_and_visual_origin_evidence():
    values = [f"{int(value):016x}04" for value in np.random.default_rng(7).integers(0, 2**63, size=12)]
    source = AssetSignature(asset_id="silent-source", duration_ms=3000, visual_hashes=values)
    short = AssetSignature(asset_id="silent-short", duration_ms=1000, visual_hashes=values[4:8])
    doc = analyze(short=short, mode="exact_source", source=source,
                  short_analysis={"source_editing": {"cuts": [{"id": "boundary", "start_ms": 500,
                                                                "end_ms": 500, "confidence": .8}]}})
    assert doc["alignment"][0]["source_start_ms"] == 1000
    assert doc["alignment"][0]["evidence"][0]["kind"] == "frame_dhash_match"
    assert doc["visual_edits"][0]["source_vs_inserted"] == "source_frame_match"


def test_no_source_degrades_without_fabricating_cuts(assets):
    doc = analyze(short=assets["short"], mode="source_unavailable", short_analysis={
        "caption_system": {"caption_tracks": [{"id": "cap-1", "confidence": .7,
                        "style": {"dominant_text_color": "#ffee00", "placement": "bottom"}}],
                           "caption_metrics": {"most_common_caption_region": "bottom",
                                               "average_words_per_caption": 2.0}},
        "source_editing": {"cuts": [{"id": "cut-1", "start_ms": 1000, "end_ms": 1000, "confidence": .8}]},
    })
    assert doc["source_resolution"]["status"] == "unavailable"
    assert doc["alignment_status"] == "unavailable"
    assert doc["alignment"] == doc["removed_ranges"] == []
    assert doc["captions"]["approximate_style"]["dominant_text_color"] == "#ffee00"
    assert doc["visual_edits"][0]["type"] == "scene_change"
    assert doc["visual_edits"][0]["source_vs_inserted"] == "unknown"


def test_provenance_serialization_and_immutable_artifact(tmp_path, assets):
    doc = analyze(short=assets["short"], mode="exact_source", source=assets["source"],
                  creator_id="creator-1", dataset_example_id="example-1",
                  created_at="2026-01-01T00:00:00+00:00")
    path = save_analysis(doc, tmp_path)
    assert path.name == "reverse_edit_analysis_v1.json"
    assert load_analysis(path) == doc
    assert json.loads(path.read_text())["identities"]["dataset_example_id"] == "example-1"
    with pytest.raises(FileExistsError):
        save_analysis(doc, tmp_path)
    doc["alignment"][0]["evidence"] = None
    with pytest.raises(ValueError):
        validate(doc)


def test_existing_job_checkpoint_envelopes_are_read_without_stage_runs(tmp_path):
    (tmp_path / "asr.json").write_text(json.dumps({"stage": "asr", "schema_version": 1,
                                                    "data": {"segments": [{"text": "hello"}]}}))
    assert load_job_artifacts(tmp_path)["asr"]["segments"][0]["text"] == "hello"


def test_transcript_only_alignment_and_story_fallback():
    def segments(offset):
        tokens = ["why", "did", "this", "happen", "because", "it", "changed"]
        return [{"start": offset, "end": offset + 3.5, "text": "Why did this happen? Because it changed.",
                 "words": [{"word": token, "start": offset + index * .5,
                            "end": offset + (index + 1) * .5} for index, token in enumerate(tokens)]}]

    short_segments, source_segments = segments(0), segments(2)
    short = AssetSignature.from_asset(asset_id="edited", duration_ms=3500,
                                      transcript_segments=short_segments)
    source = AssetSignature.from_asset(asset_id="original", duration_ms=7000,
                                       transcript_segments=source_segments)
    doc = analyze(short=short, mode="exact_source", source=source,
                  short_transcript_segments=short_segments)
    assert doc["alignment"][0]["source_start_ms"] == 2000
    assert doc["alignment"][0]["confidence"] < .8
    assert doc["story"]["hook"]
    assert doc["story"]["hook"][0]["source"] == "derived"


def test_short_only_media_adapter_uses_existing_scene_detector(tmp_path):
    import cv2

    path = tmp_path / "tiny.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 12, (64, 64))
    assert writer.isOpened()
    for index in range(48):
        writer.write(np.full((64, 64, 3), 0 if index < 24 else 255, dtype=np.uint8))
    writer.release()
    doc = analyze_media(short_path=path, short_id="tiny", mode="source_unavailable")
    assert doc["source_resolution"]["status"] == "unavailable"
    assert doc["alignment"] == []
    assert doc["visual_edits"] and doc["visual_edits"][0]["type"] == "scene_change"
