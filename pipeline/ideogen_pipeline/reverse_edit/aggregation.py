"""Single-edit editor observations and non-measured retention hypotheses."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .alignment import stable_id


def aggregate(*, short_id: str, duration_ms: int, short_analysis: dict[str, Any],
              alignment: list[dict[str, Any]], removed_ranges: list[dict[str, Any]],
              transcript_segments: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    patterns = []

    def add(name: str, value: Any, confidence: float, evidence: list[dict[str, Any]]) -> None:
        patterns.append({"id": stable_id("pattern", short_id, name), "name": name, "value": value,
                         "source": "derived", "confidence": round(confidence, 4), "evidence": evidence})

    story = short_analysis["story"]
    add("hook_style", "spoken_or_semantic" if story["hook"] else "headline" if short_analysis["headline"] else None,
        .5 if story["hook"] or short_analysis["headline"] else 0,
        [{"kind": "beat_or_headline_ids", "ids": [item["id"] for item in story["hook"] + short_analysis["headline"]]}])
    matched = [row for row in alignment if row["decision"] != "UNKNOWN"]
    if len(matched) >= 2:
        window = max(row["source_end_ms"] for row in matched) - min(row["source_start_ms"] for row in matched)
        kept = sum(row["source_end_ms"] - row["source_start_ms"] for row in matched)
        compression = round(1 - kept / max(1, window), 4)
        add("compression_aggressiveness", {"internal_omission_ratio": compression,
                                          "qualitative": "high" if compression >= .5 else "medium" if compression >= .2 else "low"},
            min(row["confidence"] for row in matched) * .75,
            [{"kind": "matched_source_window", "alignment_ids": [row["id"] for row in matched],
              "removed_range_ids": [item["id"] for item in removed_ranges]}])
    else:
        add("compression_aggressiveness", None, 0, [{"kind": "insufficient_source_alignment"}])
    spans = [(round(float(item.get("start") or 0) * 1000), round(float(item.get("end") or 0) * 1000))
             for item in transcript_segments if float(item.get("end") or 0) > float(item.get("start") or 0)]
    lengths = [end - start for start, end in spans]
    pauses = [max(0, right[0] - left[1]) for left, right in zip(spans, spans[1:])]
    add("average_uninterrupted_speech_span_ms", round(mean(lengths)) if lengths else None,
        .7 if lengths else 0, [{"kind": "asr_segments", "count": len(lengths)}])
    add("pause_tolerance_ms", round(mean(pauses)) if pauses else None, .55 if pauses else 0,
        [{"kind": "observed_final_asr_gaps", "count": len(pauses), "not_editor_intent": True}])
    visuals = short_analysis["visual_edits"]
    interrupts = [item for item in visuals if item["type"] in {"scene_change", "layout_change", "zoom_punch_in", "crop_reframe"}]
    add("visual_interrupt_frequency_per_minute", round(len(interrupts) * 60000 / duration_ms, 3) if duration_ms else None,
        .6 if visuals else 0, [{"kind": "visual_event_ids", "ids": [item["id"] for item in interrupts]}])
    add("caption_behavior", {"presence": short_analysis["captions"]["presence"],
                             "words_per_caption": short_analysis["captions"]["words_per_caption"],
                             "emphasis": short_analysis["captions"]["emphasis_behavior"]},
        short_analysis["captions"]["confidence"], short_analysis["captions"]["evidence"])
    add("headline_behavior", {"present": bool(short_analysis["headline"]),
                              "count": len(short_analysis["headline"])},
        max((item["confidence"] for item in short_analysis["headline"]), default=0),
        [{"kind": "headline_ids", "ids": [item["id"] for item in short_analysis["headline"]]}])
    audio = short_analysis["audio_edits"]
    add("audio_pattern_behavior", {"music_events": sum(item["type"] == "music_presence" for item in audio),
                                   "sfx_events": sum(item["type"] == "sfx_presence" for item in audio)},
        max((item["confidence"] for item in audio), default=0),
        [{"kind": "audio_event_ids", "ids": [item["id"] for item in audio]}])

    zones = []
    for start in range(0, duration_ms, 2000):
        end = min(duration_ms, start + 2000)
        reasons = []
        refs = []
        for beat in ("hook", "context", "proof", "escalation", "payoff", "cta"):
            for item in story[beat]:
                if item["final_start_ms"] < end and item["final_end_ms"] > start:
                    reasons.append("payoff" if beat == "payoff" else "story_progress")
                    refs.append(item["id"])
        for item in visuals:
            if item["final_start_ms"] < end and item["final_end_ms"] >= start:
                reasons.append("visual_change")
                refs.append(item["id"])
        for item in audio:
            if (item["final_start_ms"] is not None and item["final_end_ms"] is not None
                    and item["final_start_ms"] < end and item["final_end_ms"] >= start):
                reasons.append("audio_change")
                refs.append(item["id"])
        if spans and not any(a < end and b > start for a, b in spans):
            reasons.append("dead_air")
        reasons = list(dict.fromkeys(reasons))
        value = "low" if "dead_air" in reasons and len(reasons) == 1 else "high" if "payoff" in reasons else "medium"
        zones.append({"id": stable_id("retention", short_id, start, end), "final_start_ms": start,
                      "final_end_ms": end, "qualitative_value": value, "reasons": reasons,
                      "source": "derived", "confidence": .25 if reasons else .1,
                      "evidence": [{"kind": "analysis_hypothesis_not_retention_measurement", "item_ids": refs,
                                    "asr_segment_count": len(spans)}]})
    return zones, patterns
