"""Test suite for Empirical Retention Bridge v1."""

import numpy as np
import pytest

from ideogen_pipeline.retention_bridge_v1 import (
    FIRST_BROLL_TRIGGER_S,
    MAX_PAUSE_MS,
    RISER_DURATION_S,
    TARGET_WPM_MAX,
    TARGET_WPM_MIN,
    analyze_pause_profile,
    apply_retention_pause_threshold,
    calculate_speech_wpm,
    detect_hook_tension_riser,
    detect_percussive_transients,
    find_hook_forward_candidates,
    inspect_retention_dna,
)
from ideogen_pipeline.micro_speech_cleanup import cleanup
from ideogen_pipeline.sound_design import (
    build_sound_design_plan,
    ensure_sfx_assets,
)


def test_speech_wpm_calculation():
    # 50 words across 15 seconds = (50 / 15) * 60 = 200 WPM
    words = [{"word": f"word_{i}", "start": i * 0.3, "end": i * 0.3 + 0.25} for i in range(50)]
    wpm = calculate_speech_wpm(words, 15.0)
    assert wpm == 200.0
    assert TARGET_WPM_MIN <= wpm <= TARGET_WPM_MAX


def test_pause_profile_detection():
    # Words with one 400ms pause and one 100ms pause
    words = [
        {"word": "He", "start_ms": 0, "end_ms": 300},
        {"word": "makes", "start_ms": 700, "end_ms": 1100},  # 400ms gap (>200ms)
        {"word": "money", "start_ms": 1200, "end_ms": 1600},  # 100ms gap
    ]
    profile = analyze_pause_profile(words)
    assert profile["count"] == 2
    assert profile["gaps_above_200ms"] == 1
    assert profile["max_pause_ms"] == 400.0


def test_retention_pause_cleanup():
    # Two words separated by 500ms dead air
    words = [
        {"word": "He", "start": 0.0, "end": 0.3, "speaker": 0, "score": 0.98},
        {"word": "makes", "start": 0.8, "end": 1.1, "speaker": 0, "score": 0.98},
    ]
    # Standard cleanup without retention pacing keeps pauses under 650ms
    std_result = cleanup([{"words": words, "speaker": 0}], [{"start_ms": 0, "end_ms": 1500}], retention_pacing=False)
    assert not std_result["cuts"]

    # Retention pacing trims pauses >= 200ms down to safe boundary padding
    retention_result = cleanup([{"words": words, "speaker": 0}], [{"start_ms": 0, "end_ms": 1500}], retention_pacing=True)
    assert len(retention_result["cuts"]) == 1
    cut = retention_result["cuts"][0]
    assert cut["reason"] == "dead_air"
    assert cut["source_start_ms"] >= 300
    assert cut["source_end_ms"] <= 800


def test_hook_tension_riser_synthesis_and_detection(tmp_path):
    catalog = ensure_sfx_assets(cache_dir=tmp_path / "sfx_cache", include_retention=True)
    assert "hook_tension_riser" in catalog
    riser_path = catalog["hook_tension_riser"]["asset"]

    # Read the synthesized WAV and test detection
    import wave
    with wave.open(riser_path, "rb") as wf:
        sr = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        pcm = np.frombuffer(frames, dtype=np.int16)[::2]  # left channel

    is_riser, slope = detect_hook_tension_riser(pcm, sr=sr, window_s=3.0)
    assert is_riser is True


def test_find_hook_forward_quantitative_candidates():
    segments = [
        {"start": 0.0, "end": 2.2, "text": "I was talking to my friend the other day."},
        {"start": 2.5, "end": 4.8, "text": "He launches this as a business,"},
        {"start": 5.0, "end": 7.5, "text": "and it's making $300,000 per month."},
        {"start": 7.8, "end": 10.0, "text": "I could not believe it at first."},
    ]
    candidates = find_hook_forward_candidates(segments, start_s=0.0, end_s=10.0)
    assert len(candidates) >= 1
    top = candidates[0]
    assert "$300,000" in top["metric_extracted"]
    assert top["source_s"] == [5.0, 7.5]
    assert top["classification"] == "hook_forward_inversion_candidate"


def test_sound_design_integration_with_retention_riser(tmp_path):
    tl = {
        "duration_ms": 8000,
        "tracks": {},
        "layout_plan": {"events": []},
        "editorial_decisions": {"retention_mode": True},
    }
    words = [{"start_ms": 100, "end_ms": 400, "text": "Hook", "emphasized": False}]

    res = build_sound_design_plan(
        timeline=tl,
        words=words,
        events=[],
        cache_dir=tmp_path / "sfx_cache",
        retention_riser=True,
    )
    scheduled = res["scheduled"]
    assert any(s["kind"] == "hook_tension_riser" for s in scheduled)
    riser = next(s for s in scheduled if s["kind"] == "hook_tension_riser")
    assert riser["start_ms"] == 0
    assert riser["trigger"] == "retention_hook_riser"
