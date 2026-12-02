"""Pure-Python soft chapter, local event spike, and control window mapping.

Chapters act strictly as soft navigation groups over source timelines and are
never a hard filter. Local event spikes (from audio events or high-salience
speech cues) are extracted into separate bounded windows so transient peaks are
not averaged away by coarse chapter intervals. Evenly spread control windows
sample portions of the timeline not covered by event windows.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Mapping, Sequence

SCHEMA_VERSION = 2
MAX_SOURCE_DURATION_SEC = 366 * 24 * 60 * 60
MAX_SOURCE_DURATION_MS = MAX_SOURCE_DURATION_SEC * 1000

MAX_CHAPTERS = 120
MAX_EVENT_WINDOWS = 40
MAX_CONTROL_WINDOWS = 12

DEFAULT_CHAPTER_WINDOW_SEC = 180.0
DEFAULT_CHAPTER_WINDOW_MS = 180_000
CHAPTER_SNAP_RADIUS_MS = 10_000
STORY_GAP_BRIDGE_MAX_MS = 60_000

DEFAULT_EVENT_WINDOW_MS = 8_000
MIN_EVENT_WINDOW_MS = 2_000
MAX_EVENT_WINDOW_MS = 30_000
EVENT_PADDING_MS = 2_500
EVENT_DEDUPE_IOU = 0.55

DEFAULT_CONTROL_WINDOW_MS = 15_000
MIN_CONTROL_WINDOW_MS = 2_000
MAX_CONTROL_WINDOW_MS = 30_000

MAX_TRANSCRIPT_SCAN_SEGMENTS = 20_000
MAX_AUDIO_EVENT_SCAN = 10_000

AUDIO_EVENT_WEIGHTS: dict[str, float] = {
    "laugh": 0.90,
    "laughter": 0.90,
    "cheer": 0.88,
    "applause": 0.84,
    "gasp": 0.92,
    "scream": 0.92,
    "shout": 0.85,
    "music": 0.45,
    "sfx": 0.65,
    "pause": 0.40,
}

LEXICAL_SPIKE_PATTERNS: tuple[tuple[str, re.Pattern[str], float], ...] = (
    (
        "surprise_or_reveal",
        re.compile(
            r"\b(turns out|Plot twist|shocking|unexpected|no way|couldn't believe|secret|revealed|truth is)\b",
            re.IGNORECASE,
        ),
        0.78,
    ),
    (
        "conflict_or_stakes",
        re.compile(
            r"\b(mistake|failed|disaster|terrified|crisis|destroyed|worst|danger|risk|fight)\b",
            re.IGNORECASE,
        ),
        0.74,
    ),
    (
        "quantified_claim",
        re.compile(
            r"(?:[$€£]\s?\d|\b\d[\d,.]*\s*(?:%|percent|million|billion|thousand|dollars?|x)\b)",
            re.IGNORECASE,
        ),
        0.70,
    ),
    (
        "direct_question",
        re.compile(r"\?"),
        0.62,
    ),
)


def _stable_id(prefix: str, start_ms: int, end_ms: int, payload: str = "") -> str:
    raw = f"{prefix}:{start_ms}:{end_ms}:{payload}"
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{max(0, int(start_ms)):09d}_{digest}"


def _safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(num):
        return None
    return num


def _parse_time_ms(
    item: Mapping[str, Any],
    ms_keys: Sequence[str],
    sec_keys: Sequence[str],
) -> int | None:
    for key in ms_keys:
        if key in item and item[key] is not None:
            val = _safe_float(item[key])
            if val is not None and 0 <= val <= MAX_SOURCE_DURATION_MS:
                return int(round(val))
            return None
    for key in sec_keys:
        if key in item and item[key] is not None:
            val = _safe_float(item[key])
            if val is not None and 0 <= val <= MAX_SOURCE_DURATION_SEC:
                return int(round(val * 1000.0))
            return None
    return None


def _invalid_timestamp_fields(item):
    for key in ('start_ms','end_ms','timestamp_ms','start','end','start_sec','end_sec','timestamp','time'):
        if key in item and item[key] is not None:
            value=_safe_float(item[key])
            limit=MAX_SOURCE_DURATION_MS if key.endswith('_ms') else MAX_SOURCE_DURATION_SEC
            if value is None or not 0 <= value <= limit: return True
    return False


def _bounded_count(value,default,minimum,maximum):
    parsed=_safe_float(value)
    if parsed is None: return default
    return int(max(minimum,min(maximum,parsed)))


def _clean_text(value: Any, max_len: int = 160) -> str:
    if not isinstance(value, str):
        if value is None:
            return ""
        value = str(value)
    collapsed = " ".join(value.split()).strip()
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 1].rstrip() + "…"


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.casefold())


def _Conservative_title_from_text(text: str, fallback: str) -> str:
    cleaned = _clean_text(text, max_len=96)
    if not cleaned:
        return fallback
    first_clause = re.split(r"[.!?;:\n]+", cleaned, maxsplit=1)[0].strip()
    candidate = first_clause if len(first_clause) >= 4 else cleaned
    words = candidate.split()
    if len(words) > 12:
        candidate = " ".join(words[:12]) + "…"
    return candidate or fallback


def _interval_iou(a_start: int, a_end: int, b_start: int, b_end: int) -> float:
    inter = max(0, min(a_end, b_end) - max(a_start, b_start))
    if inter <= 0:
        return 0.0
    union = max(a_end, b_end) - min(a_start, b_start)
    if union <= 0:
        return 1.0 if a_start == b_start else 0.0
    return inter / float(union)


def _merge_intervals(intervals: Sequence[tuple[int, int]]) -> list[tuple[int, int]]:
    valid = [(int(s), int(e)) for s, e in intervals if e > s]
    if not valid:
        return []
    ordered = sorted(valid, key=lambda x: (x[0], x[1]))
    merged: list[tuple[int, int]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _normalize_transcript_segments(
    transcript_segments: Any,
    duration_ms: int,
) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(transcript_segments, Sequence) or isinstance(
        transcript_segments, (str, bytes)
    ):
        return [], 0

    total = len(transcript_segments)
    stride = max(1, math.ceil(total / MAX_TRANSCRIPT_SCAN_SEGMENTS)) if total > MAX_TRANSCRIPT_SCAN_SEGMENTS else 1
    sampled = transcript_segments[::stride]

    normalized: list[dict[str, Any]] = []
    malformed_count = 0

    for idx, raw in enumerate(sampled):
        if not isinstance(raw, Mapping):
            malformed_count += 1
            continue
        if _invalid_timestamp_fields(raw):
            malformed_count += 1
            continue
        start_ms = _parse_time_ms(raw, ("start_ms",), ("start", "start_sec"))
        end_ms = _parse_time_ms(raw, ("end_ms",), ("end", "end_sec"))
        if start_ms is None and end_ms is None:
            malformed_count += 1
            continue
        if start_ms is None:
            start_ms = end_ms
        if end_ms is None:
            end_ms = start_ms
        assert start_ms is not None and end_ms is not None
        if end_ms < start_ms:
            malformed_count += 1
            continue

        if duration_ms > 0:
            if start_ms >= duration_ms or end_ms <= 0:
                if start_ms > duration_ms or end_ms < 0:
                    malformed_count += 1
                continue
            start_ms = max(0, min(duration_ms, start_ms))
            end_ms = max(start_ms, min(duration_ms, end_ms))
        else:
            if start_ms < 0 or end_ms < 0:
                malformed_count += 1
            start_ms = max(0, start_ms)
            end_ms = max(start_ms, end_ms)

        text = _clean_text(raw.get("text"), max_len=400)
        if not text and isinstance(raw.get("words"), Sequence):
            word_parts = [
                str(w.get("word") or w.get("text") or "").strip()
                for w in raw.get("words")
                if isinstance(w, Mapping)
            ]
            text = _clean_text(" ".join(p for p in word_parts if p), max_len=400)

        seg_id = str(
            raw.get("id")
            or raw.get("segment_id")
            or raw.get("transcript_ref_id")
            or _stable_id("seg", start_ms, end_ms, f"{idx * stride}:{text[:48]}")
        )
        speaker = raw.get("speaker")
        normalized.append(
            {
                "segment_id": seg_id,
                "index": idx * stride,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "text": text,
                "speaker": str(speaker) if speaker is not None else None,
            }
        )

    normalized.sort(key=lambda s: (s["start_ms"], s["end_ms"], s["segment_id"]))
    return normalized, malformed_count


def _normalize_audio_events(
    audio_events: Any,
    duration_ms: int,
) -> tuple[list[dict[str, Any]], int]:
    if isinstance(audio_events, Mapping):
        audio_events = audio_events.get("timeline") or audio_events.get("events") or []
    if not isinstance(audio_events, Sequence) or isinstance(audio_events, (str, bytes)):
        return [], 0

    total = len(audio_events)
    stride = max(1, math.ceil(total / MAX_AUDIO_EVENT_SCAN)) if total > MAX_AUDIO_EVENT_SCAN else 1
    sampled = audio_events[::stride]

    normalized: list[dict[str, Any]] = []
    malformed_count = 0

    for idx, raw in enumerate(sampled):
        if not isinstance(raw, Mapping):
            malformed_count += 1
            continue
        if _invalid_timestamp_fields(raw):
            malformed_count += 1
            continue
        start_ms = _parse_time_ms(
            raw,
            ("start_ms", "timestamp_ms"),
            ("start", "start_sec", "timestamp", "time"),
        )
        end_ms = _parse_time_ms(
            raw,
            ("end_ms",),
            ("end", "end_sec"),
        )
        if start_ms is None and end_ms is None:
            malformed_count += 1
            continue
        if start_ms is None:
            start_ms = end_ms
        if end_ms is None:
            end_ms = start_ms
        assert start_ms is not None and end_ms is not None
        if end_ms < start_ms:
            malformed_count += 1
            continue

        if duration_ms > 0:
            if start_ms >= duration_ms or end_ms < 0:
                malformed_count += 1
                continue
            start_ms = max(0, min(duration_ms, start_ms))
            end_ms = max(start_ms, min(duration_ms, end_ms))
        else:
            start_ms = max(0, start_ms)
            end_ms = max(start_ms, end_ms)

        etype = _clean_text(raw.get("type") or raw.get("event_type") or "audio_event", max_len=48).lower() or "audio_event"
        conf_val = _safe_float(raw.get("confidence"))
        if conf_val is None:
            conf_val = _safe_float(raw.get("score"))
        confidence = max(0.0, min(1.0, conf_val if conf_val is not None else 0.6))

        ev_id = str(
            raw.get("id")
            or raw.get("event_id")
            or _stable_id("aev", start_ms, end_ms, f"{etype}:{idx * stride}:{confidence:.3f}")
        )
        normalized.append(
            {
                "event_id": ev_id,
                "type": etype,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "confidence": round(confidence, 4),
            }
        )

    normalized.sort(key=lambda e: (e["start_ms"], e["end_ms"], e["event_id"]))
    return normalized, malformed_count


def _extract_usable_story_segments(
    story_semantics: Any,
    duration_ms: int,
) -> list[dict[str, Any]]:
    if not isinstance(story_semantics, Mapping) or duration_ms <= 0:
        return []
    raw_stories = story_semantics.get("story_segments")
    if not isinstance(raw_stories, Sequence) or isinstance(raw_stories, (str, bytes)):
        raw_stories = story_semantics.get("chapters")
    if not isinstance(raw_stories, Sequence) or isinstance(raw_stories, (str, bytes)):
        return []

    usable: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_stories):
        if not isinstance(item, Mapping):
            continue
        if _invalid_timestamp_fields(item):
            continue
        start_ms = _parse_time_ms(item, ("start_ms",), ("start", "start_sec"))
        end_ms = _parse_time_ms(item, ("end_ms",), ("end", "end_sec"))
        if start_ms is None or end_ms is None:
            continue
        if end_ms < start_ms:
            continue
        start_ms = max(0, min(duration_ms, start_ms))
        end_ms = max(start_ms, min(duration_ms, end_ms))
        if end_ms <= start_ms:
            continue

        story_id = str(
            item.get("story_id")
            or item.get("chapter_id")
            or item.get("id")
            or _stable_id("story", start_ms, end_ms, str(idx))
        )
        topic = _clean_text(
            item.get("topic_summary") or item.get("title") or item.get("summary") or "",
            max_len=160,
        )
        unit_ids = [
            str(u)
            for u in (item.get("semantic_unit_ids") or [])
            if u is not None and str(u).strip()
        ]
        conf_val = _safe_float(item.get("confidence"))
        confidence = max(0.1, min(0.95, conf_val if conf_val is not None else 0.65))
        usable.append(
            {
                "story_id": story_id,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "topic_summary": topic,
                "semantic_unit_ids": unit_ids,
                "confidence": round(confidence, 4),
                "start_reason": str(item.get("start_reason") or "story_segment"),
                "end_reason": str(item.get("end_reason") or "story_segment_end"),
            }
        )

    if not usable:
        return []

    usable.sort(key=lambda s: (s["start_ms"], s["end_ms"], s["story_id"]))
    non_overlapping: list[dict[str, Any]] = []
    for seg in usable:
        if not non_overlapping:
            non_overlapping.append(seg)
            continue
        prev = non_overlapping[-1]
        if seg["start_ms"] < prev["end_ms"]:
            if seg["end_ms"] <= prev["end_ms"]:
                continue
            seg = {**seg, "start_ms": prev["end_ms"]}
            if seg["end_ms"] <= seg["start_ms"]:
                continue
        non_overlapping.append(seg)
    return non_overlapping


def _build_contiguous_fallback_spans(
    start_ms: int,
    end_ms: int,
    target_window_ms: int,
    segments: Sequence[dict[str, Any]],
) -> list[tuple[int, int]]:
    span_ms = end_ms - start_ms
    if span_ms <= 0:
        return []
    count = max(1, math.ceil(span_ms / float(max(1, target_window_ms))))
    step = span_ms / float(count)

    boundaries = [
        s["end_ms"]
        for s in segments
        if start_ms < s["end_ms"] < end_ms
    ]

    cut_points: list[int] = [start_ms]
    for k in range(1, count):
        nominal = int(round(start_ms + k * step))
        prev_cut = cut_points[-1]
        min_allowed = prev_cut + max(1_000, int(step * 0.35))
        max_allowed = end_ms - max(1_000, int(step * 0.35))
        best = nominal
        if boundaries and min_allowed <= max_allowed:
            snap_radius = min(CHAPTER_SNAP_RADIUS_MS, int(step * 0.25))
            nearby = [
                b
                for b in boundaries
                if abs(b - nominal) <= snap_radius and min_allowed <= b <= max_allowed
            ]
            if nearby:
                best = min(nearby, key=lambda b: (abs(b - nominal), b))
        best = max(prev_cut + 1, min(end_ms - 1, best))
        cut_points.append(best)
    cut_points.append(end_ms)

    return [
        (cut_points[i], cut_points[i + 1])
        for i in range(len(cut_points) - 1)
        if cut_points[i + 1] > cut_points[i]
    ]


def _make_chapter_row(
    *,
    index: int,
    start_ms: int,
    end_ms: int,
    method: str,
    source: str,
    heuristic: str,
    topic_hint: str,
    confidence: float,
    story_ids: list[str],
    semantic_unit_ids: list[str],
    segments: Sequence[dict[str, Any]],
    audio_events: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    overlapping_segs = [
        s
        for s in segments
        if s["end_ms"] > start_ms and s["start_ms"] < end_ms
        or (s["start_ms"] == start_ms and s["end_ms"] == start_ms)
    ]
    overlapping_events = [
        e
        for e in audio_events
        if e["end_ms"] > start_ms and e["start_ms"] < end_ms
        or (e["start_ms"] == start_ms and e["end_ms"] == start_ms)
    ]

    seg_ids = [s["segment_id"] for s in overlapping_segs]
    ev_ids = [e["event_id"] for e in overlapping_events]
    combined_text = " ".join(s["text"] for s in overlapping_segs if s["text"]).strip()

    speech_ms = sum(
        max(0, min(end_ms, s["end_ms"]) - max(start_ms, s["start_ms"]))
        for s in overlapping_segs
        if s["text"]
    )
    span_ms = max(1, end_ms - start_ms)
    speech_coverage_ratio = round(min(1.0, speech_ms / float(span_ms)), 4)

    time_label = f"Chapter {index + 1} ({start_ms // 1000}s–{end_ms // 1000}s)"
    if topic_hint:
        title = _Conservative_title_from_text(topic_hint, time_label)
        topic_summary = topic_hint
        topic_certainty = "story_semantics_derived"
    elif combined_text:
        title = _Conservative_title_from_text(combined_text, time_label)
        topic_summary = _clean_text(combined_text, max_len=160)
        topic_certainty = "low_extractive_transcript_preview"
    else:
        title = f"Unvoiced / Low-Speech Span ({start_ms // 1000}s–{end_ms // 1000}s)"
        topic_summary = "No timestamped transcript speech in this navigation interval."
        topic_certainty = "none_unvoiced_span"
        confidence = min(confidence, 0.35)

    chapter_id = _stable_id(
        "chapter",
        start_ms,
        end_ms,
        f"{method}:{':'.join(story_ids[:4])}:{':'.join(seg_ids[:4])}",
    )

    uncertainty_note = (
        "Soft navigation boundary from existing story_semantics; topics are interpretive."
        if source == "story_semantics"
        else "Fallback time-bounded grouping; boundaries and extractive label do not imply verified topic change."
    )

    source_refs = {
        "story_ids": story_ids,
        "semantic_unit_ids": semantic_unit_ids,
        "transcript_segment_ids": seg_ids,
        "audio_event_ids": ev_ids,
    }

    return {
        "chapter_id": chapter_id,
        "id": chapter_id,
        "chapter_index": index,
        "start_ms": int(start_ms),
        "end_ms": int(end_ms),
        "start_sec": round(start_ms / 1000.0, 3),
        "end_sec": round(end_ms / 1000.0, 3),
        "duration_ms": int(end_ms - start_ms),
        "title": title,
        "topic_summary": topic_summary,
        "navigation_role": "soft_chapter",
        "soft_group": True,
        "is_hard_filter": False,
        "confidence": round(confidence, 4),
        "topic_certainty": topic_certainty,
        "speech_coverage_ratio": speech_coverage_ratio,
        "transcript_segment_count": len(seg_ids),
        "audio_event_count": len(ev_ids),
        "story_ids": story_ids,
        "semantic_unit_ids": semantic_unit_ids,
        "transcript_segment_ids": seg_ids,
        "audio_event_ids": ev_ids,
        "source_refs": source_refs,
        "references": source_refs,
        "provenance": {
            "method": method,
            "source": source,
            "status": "interpreted" if source == "story_semantics" else "fallback_grouped",
            "heuristic": heuristic,
            "uncertainty": uncertainty_note,
            "timestamp_unit": "ms",
            "soft_navigation_only": True,
        },
    }


def _compress_chapters_to_max(
    raw_specs: list[dict[str, Any]],
    max_chapters: int,
) -> list[dict[str, Any]]:
    if len(raw_specs) <= max_chapters or max_chapters <= 0:
        return raw_specs

    specs = list(raw_specs)
    while len(specs) > max_chapters and len(specs) >= 2:
        best_idx = 0
        best_combined_span = None
        for i in range(len(specs) - 1):
            combined_span = specs[i + 1]["end_ms"] - specs[i]["start_ms"]
            if best_combined_span is None or combined_span < best_combined_span:
                best_combined_span = combined_span
                best_idx = i
        left = specs[best_idx]
        right = specs[best_idx + 1]
        merged_topic = left["topic_hint"] or right["topic_hint"]
        if left["topic_hint"] and right["topic_hint"] and left["topic_hint"] != right["topic_hint"]:
            merged_topic = _clean_text(f"{left['topic_hint']} / {right['topic_hint']}", max_len=160)
        merged = {
            "start_ms": left["start_ms"],
            "end_ms": right["end_ms"],
            "method": left["method"] if left["source"] == right["source"] else "story_semantics_with_merged_bounds",
            "source": left["source"] if left["source"] == right["source"] else "hybrid",
            "heuristic": "merged_for_max_chapter_cap",
            "topic_hint": merged_topic,
            "confidence": round((left["confidence"] + right["confidence"]) / 2.0, 4),
            "story_ids": list(dict.fromkeys([*left["story_ids"], *right["story_ids"]])),
            "semantic_unit_ids": list(dict.fromkeys([*left["semantic_unit_ids"], *right["semantic_unit_ids"]])),
        }
        specs[best_idx : best_idx + 2] = [merged]
    return specs


def _build_chapters(
    *,
    duration_ms: int,
    segments: Sequence[dict[str, Any]],
    story_semantics: Any,
    audio_events: Sequence[dict[str, Any]],
    max_chapters: int,
    chapter_window_ms: int,
) -> tuple[list[dict[str, Any]], str]:
    if duration_ms <= 0:
        return [], "empty_duration"

    effective_window_ms = max(
        1_000,
        chapter_window_ms,
        math.ceil(duration_ms / float(max(1, max_chapters))),
    )

    usable_stories = _extract_usable_story_segments(story_semantics, duration_ms)
    raw_specs: list[dict[str, Any]] = []

    if usable_stories:
        stories = [dict(s) for s in usable_stories]
        if 0 < stories[0]["start_ms"] <= STORY_GAP_BRIDGE_MAX_MS:
            stories[0]["start_ms"] = 0
        for i in range(len(stories) - 1):
            gap = stories[i + 1]["start_ms"] - stories[i]["end_ms"]
            if 0 < gap <= STORY_GAP_BRIDGE_MAX_MS:
                stories[i]["end_ms"] = stories[i + 1]["start_ms"]
        if 0 < (duration_ms - stories[-1]["end_ms"]) <= STORY_GAP_BRIDGE_MAX_MS:
            stories[-1]["end_ms"] = duration_ms

        cursor = 0
        for story in stories:
            if story["start_ms"] > cursor:
                for g_start, g_end in _build_contiguous_fallback_spans(
                    cursor, story["start_ms"], effective_window_ms, segments
                ):
                    raw_specs.append(
                        {
                            "start_ms": g_start,
                            "end_ms": g_end,
                            "method": "fallback_contiguous_window",
                            "source": "transcript_fallback",
                            "heuristic": "unmapped_gap_fill_180s",
                            "topic_hint": "",
                            "confidence": 0.42,
                            "story_ids": [],
                            "semantic_unit_ids": [],
                        }
                    )
            raw_specs.append(
                {
                    "start_ms": story["start_ms"],
                    "end_ms": story["end_ms"],
                    "method": "story_semantics_boundaries",
                    "source": "story_semantics",
                    "heuristic": "reuse_story_segment_boundary",
                    "topic_hint": story["topic_summary"],
                    "confidence": story["confidence"],
                    "story_ids": [story["story_id"]],
                    "semantic_unit_ids": story["semantic_unit_ids"],
                }
            )
            cursor = story["end_ms"]

        if cursor < duration_ms:
            for g_start, g_end in _build_contiguous_fallback_spans(
                cursor, duration_ms, effective_window_ms, segments
            ):
                raw_specs.append(
                    {
                        "start_ms": g_start,
                        "end_ms": g_end,
                        "method": "fallback_contiguous_window",
                        "source": "transcript_fallback",
                        "heuristic": "unmapped_gap_fill_180s",
                        "topic_hint": "",
                        "confidence": 0.42,
                        "story_ids": [],
                        "semantic_unit_ids": [],
                    }
                )
        primary_mode = "story_semantics"
    else:
        for g_start, g_end in _build_contiguous_fallback_spans(
            0, duration_ms, effective_window_ms, segments
        ):
            raw_specs.append(
                {
                    "start_ms": g_start,
                    "end_ms": g_end,
                    "method": "fallback_contiguous_window",
                    "source": "transcript_fallback",
                    "heuristic": "contiguous_180s_soft_window",
                    "topic_hint": "",
                    "confidence": 0.48 if segments else 0.30,
                    "story_ids": [],
                    "semantic_unit_ids": [],
                }
            )
        primary_mode = "fallback_contiguous_180s"

    bounded_specs = _compress_chapters_to_max(raw_specs, max_chapters)
    chapters = [
        _make_chapter_row(
            index=idx,
            start_ms=spec["start_ms"],
            end_ms=spec["end_ms"],
            method=spec["method"],
            source=spec["source"],
            heuristic=spec["heuristic"],
            topic_hint=spec["topic_hint"],
            confidence=spec["confidence"],
            story_ids=spec["story_ids"],
            semantic_unit_ids=spec["semantic_unit_ids"],
            segments=segments,
            audio_events=audio_events,
        )
        for idx, spec in enumerate(bounded_specs)
    ]
    return chapters, primary_mode


def _build_event_windows(
    *,
    duration_ms: int,
    segments: Sequence[dict[str, Any]],
    story_semantics: Any,
    audio_events: Sequence[dict[str, Any]],
    chapters: Sequence[dict[str, Any]],
    max_event_windows: int,
) -> list[dict[str, Any]]:
    if duration_ms <= 0 or max_event_windows <= 0:
        return []

    raw_candidates: list[dict[str, Any]] = []

    # 1. Explicit audio events -> individual local spike windows (never averaged into chapter)
    for ev in audio_events:
        raw_start = ev["start_ms"]
        raw_end = max(raw_start, ev["end_ms"])
        center_ms = (raw_start + raw_end) // 2
        win_start = max(0, raw_start - EVENT_PADDING_MS)
        win_end = min(duration_ms, raw_end + EVENT_PADDING_MS)
        if win_end - win_start < MIN_EVENT_WINDOW_MS:
            half = MIN_EVENT_WINDOW_MS // 2
            win_start = max(0, min(duration_ms - MIN_EVENT_WINDOW_MS, center_ms - half))
            win_end = min(duration_ms, win_start + MIN_EVENT_WINDOW_MS)
        if win_end - win_start > MAX_EVENT_WINDOW_MS:
            half = MAX_EVENT_WINDOW_MS // 2
            win_start = max(0, min(duration_ms - MAX_EVENT_WINDOW_MS, center_ms - half))
            win_end = min(duration_ms, win_start + MAX_EVENT_WINDOW_MS)
        if win_end <= win_start:
            continue

        base_weight = AUDIO_EVENT_WEIGHTS.get(ev["type"], 0.70)
        salience = round(min(1.0, 0.55 * ev["confidence"] + 0.45 * base_weight), 4)
        raw_candidates.append(
            {
                "start_ms": win_start,
                "end_ms": win_end,
                "peak_ms": center_ms,
                "event_type": ev["type"],
                "trigger_source": "audio_event",
                "confidence": ev["confidence"],
                "salience": salience,
                "audio_event_ids": [ev["event_id"]],
                "semantic_unit_ids": [],
                "label_hint": f"Audio spike: {ev['type']}",
            }
        )

    # 2. Story semantics speech signals / hooks if available
    if isinstance(story_semantics, Mapping):
        units_by_id = {
            str(u.get("semantic_unit_id")): u
            for u in (story_semantics.get("semantic_units") or [])
            if isinstance(u, Mapping) and u.get("semantic_unit_id")
        }
        for sig in story_semantics.get("speech_signals") or []:
            if not isinstance(sig, Mapping):
                continue
            s_ms = _parse_time_ms(sig, ("start_ms",), ("start", "start_sec"))
            e_ms = _parse_time_ms(sig, ("end_ms",), ("end", "end_sec"))
            if s_ms is None or e_ms is None:
                continue
            if e_ms < s_ms:
                s_ms, e_ms = e_ms, s_ms
            s_ms = max(0, min(duration_ms, s_ms))
            e_ms = max(s_ms, min(duration_ms, e_ms))
            center_ms = (s_ms + e_ms) // 2
            win_start = max(0, s_ms - 1_500)
            win_end = min(duration_ms, e_ms + 1_500)
            if win_end - win_start > MAX_EVENT_WINDOW_MS:
                win_end = win_start + MAX_EVENT_WINDOW_MS
            if win_end <= win_start:
                continue
            sig_type = _clean_text(sig.get("type") or "speech_signal", max_len=48)
            conf = max(0.2, min(0.95, _safe_float(sig.get("confidence")) or 0.65))
            uid = str(sig.get("semantic_unit_id") or "")
            unit_text = _clean_text((units_by_id.get(uid) or {}).get("transcript") or "", max_len=120)
            raw_candidates.append(
                {
                    "start_ms": win_start,
                    "end_ms": win_end,
                    "peak_ms": center_ms,
                    "event_type": sig_type,
                    "trigger_source": "story_speech_signal",
                    "confidence": round(conf, 4),
                    "salience": round(min(0.95, conf * 0.85), 4),
                    "audio_event_ids": [],
                    "semantic_unit_ids": [uid] if uid else [],
                    "label_hint": unit_text or f"Speech signal: {sig_type}",
                }
            )

    # 3. Transcript lexical / pacing spikes when audio/semantic events are sparse
    for seg in segments:
        text = seg["text"]
        if not text:
            continue
        matched_kind = None
        matched_weight = 0.0
        for kind, pattern, weight in LEXICAL_SPIKE_PATTERNS:
            if pattern.search(text):
                if weight > matched_weight:
                    matched_kind = kind
                    matched_weight = weight
        seg_dur_ms = max(1, seg["end_ms"] - seg["start_ms"])
        word_count = len(_words(text))
        wps = (word_count * 1000.0) / float(seg_dur_ms)
        if wps >= 4.2 and word_count >= 8 and matched_weight < 0.68:
            matched_kind = "rapid_delivery_burst"
            matched_weight = 0.68

        if matched_kind is None:
            continue

        center_ms = (seg["start_ms"] + seg["end_ms"]) // 2
        win_start = max(0, seg["start_ms"] - 1_500)
        win_end = min(duration_ms, seg["end_ms"] + 1_500)
        if win_end - win_start > MAX_EVENT_WINDOW_MS:
            win_end = min(duration_ms, win_start + MAX_EVENT_WINDOW_MS)
        if win_end <= win_start:
            continue

        raw_candidates.append(
            {
                "start_ms": win_start,
                "end_ms": win_end,
                "peak_ms": center_ms,
                "event_type": matched_kind,
                "trigger_source": "transcript_lexical_cue",
                "confidence": round(matched_weight * 0.85, 4),
                "salience": round(matched_weight * 0.80, 4),
                "audio_event_ids": [],
                "semantic_unit_ids": [],
                "label_hint": text,
            }
        )

    if not raw_candidates:
        return []

    # Prioritize explicit audio events first, then higher salience, then earlier timestamp.
    def _priority_key(item: dict[str, Any]) -> tuple[int, float, float, int]:
        source_rank = (
            2
            if item["trigger_source"] == "audio_event"
            else 1
            if item["trigger_source"] == "story_speech_signal"
            else 0
        )
        return (-source_rank, -item["salience"], -item["confidence"], item["start_ms"])

    ordered = sorted(raw_candidates, key=_priority_key)
    kept: list[dict[str, Any]] = []
    for cand in ordered:
        is_dup = False
        for prior in kept:
            # Separate distinct audio events stay distinct unless they are nearly identical span & type
            same_audio = (
                cand["trigger_source"] == "audio_event"
                and prior["trigger_source"] == "audio_event"
            )
            iou_threshold = 0.85 if same_audio else EVENT_DEDUPE_IOU
            if _interval_iou(cand["start_ms"], cand["end_ms"], prior["start_ms"], prior["end_ms"]) >= iou_threshold:
                is_dup = True
                prior["audio_event_ids"] = list(
                    dict.fromkeys([*prior["audio_event_ids"], *cand["audio_event_ids"]])
                )
                prior["semantic_unit_ids"] = list(
                    dict.fromkeys([*prior["semantic_unit_ids"], *cand["semantic_unit_ids"]])
                )
                break
        if not is_dup:
            kept.append(cand)
        if len(kept) >= max_event_windows:
            break

    kept.sort(key=lambda c: (c["start_ms"], c["end_ms"], c["peak_ms"]))

    output: list[dict[str, Any]] = []
    for idx, item in enumerate(kept):
        start_ms = item["start_ms"]
        end_ms = item["end_ms"]
        overlapping_segs = [
            s for s in segments if s["end_ms"] > start_ms and s["start_ms"] < end_ms
        ]
        seg_ids = [s["segment_id"] for s in overlapping_segs]
        overlapping_chaps = [
            c["chapter_id"]
            for c in chapters
            if c["end_ms"] > start_ms and c["start_ms"] < end_ms
        ]
        snippet = " ".join(s["text"] for s in overlapping_segs if s["text"]).strip()
        title_base = item["label_hint"] or snippet or f"Local {item['event_type']} window"
        title = _Conservative_title_from_text(
            title_base,
            f"Event {idx + 1}: {item['event_type']} ({start_ms // 1000}s–{end_ms // 1000}s)",
        )
        win_id = _stable_id(
            "event_win",
            start_ms,
            end_ms,
            f"{item['event_type']}:{':'.join(item['audio_event_ids'][:3])}:{':'.join(seg_ids[:3])}",
        )
        source_refs = {
            "chapter_ids": overlapping_chaps,
            "audio_event_ids": item["audio_event_ids"],
            "semantic_unit_ids": item["semantic_unit_ids"],
            "transcript_segment_ids": seg_ids,
        }
        output.append(
            {
                "window_id": win_id,
                "event_window_id": win_id,
                "id": win_id,
                "window_index": idx,
                "start_ms": int(start_ms),
                "end_ms": int(end_ms),
                "start_sec": round(start_ms / 1000.0, 3),
                "end_sec": round(end_ms / 1000.0, 3),
                "peak_ms": int(item["peak_ms"]),
                "duration_ms": int(end_ms - start_ms),
                "title": title,
                "event_type": item["event_type"],
                "trigger_source": item["trigger_source"],
                "navigation_role": "local_event_spike",
                "is_hard_filter": False,
                "confidence": item["confidence"],
                "salience": item["salience"],
                "chapter_id": overlapping_chaps[0] if overlapping_chaps else None,
                "chapter_ids": overlapping_chaps,
                "audio_event_ids": item["audio_event_ids"],
                "semantic_unit_ids": item["semantic_unit_ids"],
                "transcript_segment_ids": seg_ids,
                "source_refs": source_refs,
                "references": source_refs,
                "provenance": {
                    "method": "local_event_window_extraction",
                    "source": item["trigger_source"],
                    "status": "observed_or_heuristic_cue",
                    "heuristic": "isolate_local_spike_from_chapter_average",
                    "uncertainty": "Local spike indicates acoustic or lexical salience only, not guaranteed editorial quality or virality.",
                    "timestamp_unit": "ms",
                },
            }
        )
    return output


def _build_control_windows(
    *,
    duration_ms: int,
    segments: Sequence[dict[str, Any]],
    chapters: Sequence[dict[str, Any]],
    event_windows: Sequence[dict[str, Any]],
    max_control_windows: int,
) -> list[dict[str, Any]]:
    if duration_ms <= 0 or max_control_windows <= 0:
        return []

    occupied = _merge_intervals(
        [(w["start_ms"], w["end_ms"]) for w in event_windows if w["end_ms"] > w["start_ms"]]
    )

    gaps: list[tuple[int, int]] = []
    cursor = 0
    for occ_start, occ_end in occupied:
        if occ_start > cursor:
            gaps.append((cursor, occ_start))
        cursor = max(cursor, occ_end)
    if cursor < duration_ms:
        gaps.append((cursor, duration_ms))

    usable_gaps = [(s, e) for s, e in gaps if (e - s) >= MIN_CONTROL_WINDOW_MS]
    if not usable_gaps:
        usable_gaps = [(s, e) for s, e in gaps if (e - s) > 0]
    if not usable_gaps:
        return []

    total_gap_ms = sum(e - s for s, e in usable_gaps)
    if total_gap_ms <= 0:
        return []

    desired_count = min(
        max_control_windows,
        max(1, math.ceil(total_gap_ms / 120_000.0)),
    )
    target_win_ms = min(
        DEFAULT_CONTROL_WINDOW_MS,
        max(MIN_CONTROL_WINDOW_MS, total_gap_ms // max(1, desired_count * 2)),
    )

    raw_controls: list[tuple[int, int]] = []
    for k in range(desired_count):
        target_offset = ((k + 0.5) / float(desired_count)) * total_gap_ms
        accum = 0.0
        chosen_gap = usable_gaps[-1]
        local_offset = (chosen_gap[1] - chosen_gap[0]) / 2.0
        for g_start, g_end in usable_gaps:
            g_len = g_end - g_start
            if accum + g_len >= target_offset:
                chosen_gap = (g_start, g_end)
                local_offset = target_offset - accum
                break
            accum += g_len

        g_start, g_end = chosen_gap
        g_len = g_end - g_start
        win_len = min(g_len, target_win_ms)
        if win_len <= 0:
            continue
        center = int(round(g_start + local_offset))
        w_start = max(g_start, min(g_end - win_len, center - win_len // 2))
        w_end = min(g_end, w_start + win_len)
        w_start = max(0, min(duration_ms, w_start))
        w_end = max(w_start, min(duration_ms, w_end))
        if w_end <= w_start:
            continue

        if any(_interval_iou(w_start, w_end, p_s, p_e) >= 0.25 for p_s, p_e in raw_controls):
            continue
        raw_controls.append((w_start, w_end))
        if len(raw_controls) >= max_control_windows:
            break

    raw_controls.sort(key=lambda x: (x[0], x[1]))

    controls: list[dict[str, Any]] = []
    for idx, (start_ms, end_ms) in enumerate(raw_controls):
        overlapping_segs = [
            s for s in segments if s["end_ms"] > start_ms and s["start_ms"] < end_ms
        ]
        seg_ids = [s["segment_id"] for s in overlapping_segs]
        overlapping_chaps = [
            c["chapter_id"]
            for c in chapters
            if c["end_ms"] > start_ms and c["start_ms"] < end_ms
        ]
        snippet = " ".join(s["text"] for s in overlapping_segs if s["text"]).strip()
        title = _Conservative_title_from_text(
            snippet,
            f"Control Window {idx + 1} ({start_ms // 1000}s–{end_ms // 1000}s)",
        )
        win_id = _stable_id(
            "ctrl_win",
            start_ms,
            end_ms,
            f"{idx}:{':'.join(seg_ids[:3])}",
        )
        source_refs = {
            "chapter_ids": overlapping_chaps,
            "transcript_segment_ids": seg_ids,
            "audio_event_ids": [],
            "semantic_unit_ids": [],
        }
        controls.append(
            {
                "window_id": win_id,
                "control_window_id": win_id,
                "id": win_id,
                "window_index": idx,
                "start_ms": int(start_ms),
                "end_ms": int(end_ms),
                "start_sec": round(start_ms / 1000.0, 3),
                "end_sec": round(end_ms / 1000.0, 3),
                "duration_ms": int(end_ms - start_ms),
                "title": title,
                "navigation_role": "uncovered_control",
                "sampling_strategy": "evenly_spaced_unspiked_gaps",
                "is_hard_filter": False,
                "confidence": 0.50 if seg_ids else 0.35,
                "chapter_id": overlapping_chaps[0] if overlapping_chaps else None,
                "chapter_ids": overlapping_chaps,
                "transcript_segment_ids": seg_ids,
                "source_refs": source_refs,
                "references": source_refs,
                "provenance": {
                    "method": "uniform_uncovered_gap_sampling",
                    "source": "timeline_gap_sampler",
                    "status": "baseline_control",
                    "heuristic": "sample_evenly_across_non_event_intervals",
                    "uncertainty": "Control windows provide baseline coverage in non-spiked regions without implying topical importance.",
                    "timestamp_unit": "ms",
                },
            }
        )
    return controls


def build_chapter_map(
    duration_sec: float | int | None = 0.0,
    transcript_segments: Sequence[Mapping[str, Any]] | None = None,
    story_semantics: Mapping[str, Any] | None = None,
    audio_events: Sequence[Mapping[str, Any]] | Mapping[str, Any] | None = None,
    *,
    max_chapters: int = MAX_CHAPTERS,
    max_event_windows: int = MAX_EVENT_WINDOWS,
    max_control_windows: int = MAX_CONTROL_WINDOWS,
    chapter_window_sec: float = DEFAULT_CHAPTER_WINDOW_SEC,
) -> dict[str, Any]:
    """Construct a soft navigation map over timestamped transcript segments.

    Can be called with keyword or positional arguments:
        build_chapter_map(
            duration_sec=...,
            transcript_segments=...,
            story_semantics=...,
            audio_events=...,
        )
    """
    parsed_duration = _safe_float(duration_sec)
    duration_invalid=parsed_duration is None or not 0 <= parsed_duration <= MAX_SOURCE_DURATION_SEC
    raw_duration_ms = 0 if duration_invalid else int(round(parsed_duration * 1000.0))

    # Normalize inputs first; if duration_sec was 0/missing, infer upper bound from valid inputs only if raw_duration_ms == 0
    segments, malformed_segments = _normalize_transcript_segments(
        [] if duration_invalid else transcript_segments, raw_duration_ms
    )
    events, malformed_events = _normalize_audio_events([] if duration_invalid else audio_events, raw_duration_ms)

    duration_ms = raw_duration_ms
    if duration_ms <= 0:
        max_seg_ms = max((s["end_ms"] for s in segments), default=0)
        max_ev_ms = max((e["end_ms"] for e in events), default=0)
        duration_ms = max(0, max_seg_ms, max_ev_ms)

    eff_max_chapters = _bounded_count(max_chapters,MAX_CHAPTERS,1,MAX_CHAPTERS)
    eff_max_events = _bounded_count(max_event_windows,MAX_EVENT_WINDOWS,0,MAX_EVENT_WINDOWS)
    eff_max_controls = _bounded_count(max_control_windows,MAX_CONTROL_WINDOWS,0,MAX_CONTROL_WINDOWS)
    parsed_window=_safe_float(chapter_window_sec)
    if parsed_window is None or not 0 < parsed_window <= MAX_SOURCE_DURATION_SEC:
        parsed_window=DEFAULT_CHAPTER_WINDOW_SEC
    chapter_window_ms = max(
        1_000,
        int(round(parsed_window * 1000.0)),
    )

    chapters, chapter_mode = _build_chapters(
        duration_ms=duration_ms,
        segments=segments,
        story_semantics=story_semantics,
        audio_events=events,
        max_chapters=eff_max_chapters,
        chapter_window_ms=chapter_window_ms,
    )

    event_windows = _build_event_windows(
        duration_ms=duration_ms,
        segments=segments,
        story_semantics=story_semantics,
        audio_events=events,
        chapters=chapters,
        max_event_windows=eff_max_events,
    )

    control_windows = _build_control_windows(
        duration_ms=duration_ms,
        segments=segments,
        chapters=chapters,
        event_windows=event_windows,
        max_control_windows=eff_max_controls,
    )

    chapter_merged = _merge_intervals([(c["start_ms"], c["end_ms"]) for c in chapters])
    speech_merged = _merge_intervals([(s["start_ms"], s["end_ms"]) for s in segments if s["text"]])
    event_merged = _merge_intervals([(w["start_ms"], w["end_ms"]) for w in event_windows])
    control_merged = _merge_intervals([(w["start_ms"], w["end_ms"]) for w in control_windows])

    chapter_cov_ms = sum(e - s for s, e in chapter_merged)
    speech_cov_ms = sum(e - s for s, e in speech_merged)
    event_cov_ms = sum(e - s for s, e in event_merged)
    control_cov_ms = sum(e - s for s, e in control_merged)

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "invalid_duration" if duration_invalid else ("empty" if duration_ms <= 0 else ("available" if chapter_mode == "story_semantics" else "fallback")),
        "duration_ms": duration_ms,
        "duration_sec": round(duration_ms / 1000.0, 3),
        "timestamp_unit": "ms",
        "navigation_policy": "soft_navigation_groups",
        "soft_navigation_only": True,
        "is_hard_filter": False,
        "chapters": chapters,
        "event_windows": event_windows,
        "control_windows": control_windows,
        "coverage": {
            "duration_ms": duration_ms,
            "chapter_covered_ms": chapter_cov_ms,
            "chapter_coverage_ratio": round(chapter_cov_ms / float(duration_ms), 4) if duration_ms > 0 else 0.0,
            "speech_covered_ms": speech_cov_ms,
            "speech_coverage_ratio": round(speech_cov_ms / float(duration_ms), 4) if duration_ms > 0 else 0.0,
            "event_covered_ms": event_cov_ms,
            "control_covered_ms": control_cov_ms,
            "uncovered_by_events_ms": max(0, duration_ms - event_cov_ms),
        },
        "provenance": {
            "method": "chapter-map-v1",
            "invalid_duration": duration_invalid,
            "maximum_source_duration_sec": MAX_SOURCE_DURATION_SEC,
            "chapter_boundary_source": chapter_mode,
            "timestamp_unit": "ms",
            "input_timestamp_units": {
                "transcript_segments": "seconds_or_ms",
                "story_semantics": "ms_or_seconds",
                "audio_events": "seconds_or_ms",
            },
            "soft_navigation_only": True,
            "is_hard_filter": False,
            "llm_calls_added": 0,
            "media_decode_added": False,
            "bounds": {
                "max_chapters": eff_max_chapters,
                "max_event_windows": eff_max_events,
                "max_control_windows": eff_max_controls,
                "default_chapter_window_ms": chapter_window_ms,
            },
            "input_counts": {
                "valid_transcript_segments": len(segments),
                "malformed_or_out_of_bounds_segments": malformed_segments,
                "valid_audio_events": len(events),
                "malformed_or_out_of_bounds_audio_events": malformed_events,
                "story_segments_available": len(_extract_usable_story_segments(story_semantics, duration_ms)),
            },
            "output_counts": {
                "chapters": len(chapters),
                "event_windows": len(event_windows),
                "control_windows": len(control_windows),
            },
            "heuristics": [
                "Reuses story_semantics.story_segments boundaries when valid and within duration bounds.",
                "Bridges short inter-story pauses (<=60s) and fills larger or unmapped spans with contiguous ~180s fallback soft chapters covering the entire duration.",
                "Extracts local audio events, semantic speech signals, and lexical/delivery spikes into separate event_windows so transient peaks are not averaged away.",
                "Samples evenly spaced control_windows from timeline intervals not covered by event_windows.",
            ],
            "uncertainty": (
                "Chapter boundaries and extractive titles are soft structural aids only; "
                "they do not certify topical shifts, viewer retention, or viral potential."
            ),
        },
        "limitations": [
            "Chapters are soft navigation groups only and must never be used as a hard candidate filter.",
            "Fallback 180s chapters partition time contiguously and do not claim semantic topic certainty.",
            "Local event windows isolate transient acoustic or lexical peaks without predicting audience or viral performance.",
            "Control windows sample unspiked timeline gaps for baseline comparison only.",
        ],
    }
