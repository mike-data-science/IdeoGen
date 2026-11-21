"""Empirical Retention Bridge v1.

Connects hand-crafted retention intelligence (speech pacing 190-280 WPM,
compressed pauses <=200ms, hook audio tension risers, 1.35s first B-roll trigger,
and hook-forward metric promotions) from the Analyzer directly into the
Planner and Production Generator.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np

VERSION = "retention_bridge_v1.0"

# Calibrated empirical thresholds from @Conquertheai gold shorts analysis
TARGET_WPM_MIN = 190.0
TARGET_WPM_MAX = 280.0
MAX_PAUSE_MS = 200
MICRO_CLEANUP_PADDING_MS = 40
FIRST_BROLL_TRIGGER_S = 1.35
BROLL_CADENCE_S = 3.0
RISER_DURATION_S = 3.0
RISER_GAIN_DB = -20.0

QUANTITATIVE_METRIC_PATTERN = re.compile(
    r'(\b\d+[\d,.]*\s*(?:k|m|million|thousand|billion|dollars|percent|%|for\s+\d+)\b|[$€£]\s*\d+[\d,.]*)',
    re.IGNORECASE,
)


@dataclasses.dataclass
class RetentionDNAProfile:
    wpm: float
    pause_count: int
    mean_pause_ms: float
    max_pause_ms: float
    riser_detected: bool
    riser_centroid_slope: float
    percussive_ratio: float
    transients_per_second: float
    first_visual_transition_s: float | None
    visual_cadence_s: float | None
    hook_inverted: bool
    provenance: dict[str, Any] = dataclasses.field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def calculate_speech_wpm(words: list[dict[str, Any]], duration_s: float) -> float:
    """Calculate effective spoken Words Per Minute."""
    if duration_s <= 0 or not words:
        return 0.0
    text_words = [w for w in words if str(w.get("word") or w.get("text") or "").strip()]
    return round((len(text_words) / duration_s) * 60.0, 1)


def analyze_pause_profile(words: list[dict[str, Any]]) -> dict[str, Any]:
    """Measure inter-word pause distribution."""
    if len(words) < 2:
        return {"count": 0, "mean_pause_ms": 0.0, "max_pause_ms": 0.0, "gaps_above_200ms": 0}
    pauses: list[float] = []
    for prev_w, next_w in zip(words, words[1:]):
        prev_end = float(prev_w.get("end_ms", (prev_w.get("end") or 0) * 1000))
        next_start = float(next_w.get("start_ms", (next_w.get("start") or 0) * 1000))
        gap = next_start - prev_end
        if gap > 30:  # ignore micro-coarticulation
            pauses.append(gap)
    if not pauses:
        return {"count": 0, "mean_pause_ms": 0.0, "max_pause_ms": 0.0, "gaps_above_200ms": 0}
    return {
        "count": len(pauses),
        "mean_pause_ms": round(float(np.mean(pauses)), 1),
        "max_pause_ms": round(float(np.max(pauses)), 1),
        "gaps_above_200ms": sum(1 for g in pauses if g > 200.0),
    }


def detect_hook_tension_riser(
    audio_pcm: np.ndarray,
    sr: int = 16000,
    window_s: float = 3.5,
) -> tuple[bool, float]:
    """Compute spectral centroid slope and energy swell across opening 0.0 to 3.5s.
    
    A tension riser exhibits sustained upward frequency sweep (+0.2 to +6.0 kHz/s)
    and/or significant energy swelling into the payoff hit.
    """
    if len(audio_pcm) < sr * 1.0:
        return False, 0.0
    clip_samples = int(min(len(audio_pcm), round(window_s * sr)))
    sub = audio_pcm[:clip_samples].astype(np.float32)
    frame_len = 512
    hop = int(max(1, round(160 * (sr / 16000))))
    if len(sub) < frame_len:
        return False, 0.0
    frames = np.lib.stride_tricks.sliding_window_view(sub, frame_len)[::hop]
    window = np.hanning(frame_len)
    spec = np.abs(np.fft.rfft(frames * window, axis=1))
    freq = np.fft.rfftfreq(frame_len, 1.0 / sr)
    sums = spec.sum(axis=1)

    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    active = rms > (np.max(rms) * 0.02)
    if not np.any(active) or np.sum(active) < 5:
        return False, 0.0

    centroids = (spec[active] * freq).sum(axis=1) / np.maximum(sums[active], 1e-8)
    t = np.arange(len(centroids)) * (hop / sr)
    slope, _ = np.polyfit(t, centroids / 1000.0, 1)

    # Riser is detected if slope is positive or strong energy swelling is present
    quarter = max(1, len(rms) // 4)
    energy_ratio = float(np.mean(rms[-quarter:]) / max(1e-6, np.mean(rms[:quarter])))
    is_riser = bool((slope >= 0.20 or energy_ratio >= 2.0) and (centroids[-1] - centroids[0] >= 80.0 or energy_ratio >= 2.5))
    return is_riser, round(float(slope), 3)


def detect_percussive_transients(audio_pcm: np.ndarray, sr: int = 16000) -> tuple[float, float]:
    """Measure percussive energy ratio and onset transient density."""
    if len(audio_pcm) < sr * 0.5:
        return 0.0, 0.0
    y = audio_pcm.astype(np.float32)
    frame_len = 512
    hop = 160
    frames = np.lib.stride_tricks.sliding_window_view(y, frame_len)[::hop]
    spec = np.abs(np.fft.rfft(frames * np.hanning(frame_len), axis=1))
    sums = np.maximum(spec.sum(axis=1), 1e-8)
    norm = spec / sums[:, None]
    flux = np.r_[0, np.maximum(np.diff(norm, axis=0), 0).sum(axis=1)]
    # High flux moments = onsets
    thresh = float(np.median(flux) + 2.5 * np.std(flux))
    onsets = np.where(flux > thresh)[0]
    duration_s = len(y) / sr
    transients_per_sec = round(len(onsets) / max(0.5, duration_s), 2)

    # Simple harmonic-percussive separation proxy via median filtering
    med_time = np.zeros_like(spec)
    for k in range(spec.shape[1]):
        med_time[:, k] = np.convolve(spec[:, k], np.ones(9) / 9, mode="same")
    perc = np.maximum(spec - med_time, 0)
    perc_ratio = round(float(np.sum(perc) / max(1e-8, np.sum(spec))), 3)
    return perc_ratio, transients_per_sec


def inspect_retention_dna(
    *,
    audio_pcm: np.ndarray | None = None,
    sr: int = 16000,
    words: list[dict[str, Any]] | None = None,
    duration_s: float = 0.0,
    layout_events: list[dict[str, Any]] | None = None,
) -> RetentionDNAProfile:
    """Analyze empirical retention DNA of a short video."""
    words = words or []
    wpm = calculate_speech_wpm(words, duration_s)
    pause_info = analyze_pause_profile(words)
    riser_detected = False
    slope = 0.0
    perc_ratio = 0.0
    trans_per_sec = 0.0
    if audio_pcm is not None and len(audio_pcm) > 0:
        riser_detected, slope = detect_hook_tension_riser(audio_pcm, sr)
        perc_ratio, trans_per_sec = detect_percussive_transients(audio_pcm, sr)

    first_broll = None
    cadence = None
    if layout_events:
        dynamic = [e for e in layout_events if e.get("layout_id") not in {"full_subject", "talking_head"}]
        if dynamic:
            first_broll = round(float(dynamic[0].get("start_s", dynamic[0].get("start_ms", 0) / 1000)), 2)
            if len(dynamic) > 1:
                intervals = [
                    float(b.get("start_s", b.get("start_ms", 0) / 1000)) - float(a.get("start_s", a.get("start_ms", 0) / 1000))
                    for a, b in zip(dynamic, dynamic[1:])
                ]
                cadence = round(float(np.mean(intervals)), 2)

    return RetentionDNAProfile(
        wpm=wpm,
        pause_count=pause_info["count"],
        mean_pause_ms=pause_info["mean_pause_ms"],
        max_pause_ms=pause_info["max_pause_ms"],
        riser_detected=riser_detected,
        riser_centroid_slope=slope,
        percussive_ratio=perc_ratio,
        transients_per_second=trans_per_sec,
        first_visual_transition_s=first_broll,
        visual_cadence_s=cadence,
        hook_inverted=False,
        provenance={"engine": VERSION},
    )


def find_hook_forward_candidates(
    segments: list[dict[str, Any]],
    start_s: float,
    end_s: float,
) -> list[dict[str, Any]]:
    """Scan candidate story window for outcome-forward punchlines with explicit quantitative claims."""
    candidates = []
    window_segments = [s for s in segments if s.get("end", 0) > start_s and s.get("start", 0) < end_s]
    for seg in window_segments:
        text = str(seg.get("text", "")).strip()
        match = QUANTITATIVE_METRIC_PATTERN.search(text)
        if match:
            seg_start = float(seg.get("start", 0))
            seg_end = float(seg.get("end", 0))
            # If the punchline occurs after the first 3 seconds, it is an inversion candidate!
            if seg_start >= start_s + 2.5:
                candidates.append({
                    "source_s": [round(seg_start, 3), round(seg_end, 3)],
                    "text": text,
                    "metric_extracted": match.group(0),
                    "original_offset_s": round(seg_start - start_s, 2),
                    "classification": "hook_forward_inversion_candidate",
                    "confidence": 0.92,
                })
    return candidates


def apply_retention_pause_threshold(
    cleanup_result: dict[str, Any],
    max_pause_ms: int = MAX_PAUSE_MS,
) -> dict[str, Any]:
    """Enforce empirical retention pause threshold (<=200ms) on micro-speech cleanup."""
    res = copy.deepcopy(cleanup_result)
    policy = res.setdefault("policy", {})
    policy["retention_max_pause_ms"] = max_pause_ms
    policy["speech_pace_target_wpm"] = [TARGET_WPM_MIN, TARGET_WPM_MAX]
    return res
