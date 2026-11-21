"""Normalize existing final-short Analyzer observations without new model runs."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .alignment import frame_correspondence, stable_id


BEATS = ("hook", "context", "proof", "escalation", "payoff", "cta")
ROLE_TO_BEAT = {"hook": "hook", "question": "hook", "setup": "context", "context": "context",
                "claim": "proof", "explanation": "proof", "proof": "proof", "conflict": "escalation",
                "contrast": "escalation", "surprise": "escalation", "reveal": "payoff", "payoff": "payoff",
                "conclusion": "payoff", "CTA": "cta"}


def _evidence(artifact: str, item_id: Any, **detail: Any) -> list[dict[str, Any]]:
    return [{"kind": "existing_analysis_artifact", "artifact": artifact, "item_id": item_id, **detail}]


def _span(item: dict[str, Any]) -> tuple[int, int]:
    return int(item.get("start_ms") or round(float(item.get("start") or 0) * 1000)), int(
        item.get("end_ms") or round(float(item.get("end") or 0) * 1000))


def analyze_short(*, short_id: str, duration_ms: int, analysis: dict[str, Any] | None = None,
                  transcript_segments: list[dict[str, Any]] | None = None,
                  alignment: list[dict[str, Any]] | None = None,
                  source_media_kind: str | None = None,
                  short_visual_hashes: list[str] | None = None,
                  source_visual_hashes: list[str] | None = None) -> dict[str, Any]:
    analysis = analysis or {}
    caption_system = analysis.get("caption_system") or {}
    editing = analysis.get("source_editing") or {}
    visual = analysis.get("visual_understanding") or {}
    audio = analysis.get("audio_intelligence") or {}
    story_units = (analysis.get("story_semantics") or {}).get("semantic_units") or []
    if not story_units and transcript_segments:
        # Reuse the existing deterministic story rules; never trigger the LLM.
        from ..source_analysis.story import build_story_semantics

        story_units = build_story_semantics(
            duration=duration_ms / 1000, transcript_segments=transcript_segments,
            source_editing={"cuts": [], "reframes": [], "zooms": [], "pattern_interrupts": []},
            visual_units=[], caption_tracks=[], emphasis_events=[], title_hooks=[],
            audio_events=[], llm_client=None,
        ).get("semantic_units") or []
    alignment = alignment or []
    story = {beat: [] for beat in BEATS}
    for unit in story_units:
        beat = ROLE_TO_BEAT.get(unit.get("primary_story_role"))
        if beat is None:
            continue
        start, end = _span(unit)
        story[beat].append({"id": stable_id("beat", short_id, beat, start, end), "final_start_ms": start,
                            "final_end_ms": end, "source_refs": [item["id"] for item in alignment
                                if item["decision"] != "UNKNOWN" and item["final_start_ms"] < end and item["final_end_ms"] > start],
                            "text": unit.get("semantic_summary") or unit.get("transcript"),
                            "source": unit.get("source") if unit.get("source") in {"derived", "llm", "human"} else "derived",
                            "confidence": round(min(.85, float(unit.get("confidence") or 0) * .85), 4),
                            "evidence": _evidence("source_analysis.json:story_semantics", unit.get("semantic_unit_id"),
                                                  role=unit.get("primary_story_role"))})
    headlines = []
    for index, item in enumerate(analysis.get("title_hook_candidates") or []):
        start, end = _span(item)
        if not item.get("text"):
            continue
        headlines.append({"id": stable_id("headline", short_id, index, start), "text": item["text"],
                          "type": item.get("type") or "title_hook_candidate",
                          "supporting_span": {"final_start_ms": start, "final_end_ms": end},
                          "position": item.get("bbox") or None, "source": "derived",
                          "confidence": round(min(.85, float(item.get("confidence") or 0) * .9), 4),
                          "evidence": _evidence("source_analysis.json:title_hook_candidates", item.get("track_id") or index)})
    caption_tracks = caption_system.get("caption_tracks") or []
    caption_metrics = caption_system.get("caption_metrics") or {}
    colors = Counter(item.get("style", {}).get("dominant_text_color") for item in caption_tracks
                     if item.get("style", {}).get("dominant_text_color"))
    captions = {"id": stable_id("captions", short_id),
                "presence": "detected" if caption_tracks else "not_detected" if "evidence" in caption_system else "unavailable",
                "approximate_style": {"dominant_text_color": colors.most_common(1)[0][0] if colors else None,
                                      "case": Counter(item.get("style", {}).get("case") for item in caption_tracks
                                                      if item.get("style", {}).get("case")).most_common(1)[0][0]
                                      if any(item.get("style", {}).get("case") for item in caption_tracks) else None},
                "placement": caption_metrics.get("most_common_caption_region"),
                "words_per_caption": caption_metrics.get("average_words_per_caption"),
                "emphasis_behavior": sorted({item.get("emphasis_type") for item in caption_system.get("emphasis_events") or []
                                             if item.get("emphasis_type")}),
                "source": "derived", "confidence": round(min(.8, max((float(item.get("confidence") or 0) for item in caption_tracks), default=0)), 4),
                "evidence": _evidence("source_analysis.json:caption_system", [item.get("id") for item in caption_tracks])
                if caption_tracks else [{"kind": "detector_unavailable_or_no_caption_tracks"}]}
    visual_edits = []

    def visual_item(kind: str, item: dict[str, Any], artifact: str, confidence_cap: float = .8) -> None:
        start, end = _span(item)
        matches = comparisons = 0
        if source_media_kind == "video":
            for row in alignment:
                count, found = frame_correspondence(
                    short_visual_hashes or [], source_visual_hashes or [], row,
                    window_start_ms=max(0, start - 250) if end == start else start,
                    window_end_ms=end + 500 if end == start else end)
                comparisons += count
                matches += found
        source_match = comparisons >= 2 and matches / comparisons >= .7
        visual_edits.append({"id": stable_id("visual", short_id, kind, start, item.get("id")),
                             "type": kind, "final_start_ms": start, "final_end_ms": end,
                             "source_vs_inserted": "source_frame_match" if source_match else "unknown",
                             "details": {"visual_type": item.get("visual_type"),
                                         "from_bbox": (item.get("evidence") or {}).get("from_bbox"),
                                         "to_bbox": (item.get("evidence") or {}).get("to_bbox")},
                             "source": "derived", "confidence": round(min(confidence_cap, float(item.get("confidence") or 0)), 4),
                             "evidence": _evidence(artifact, item.get("id"),
                                                   matching_source_frames=matches,
                                                   comparable_source_frames=comparisons,
                                                   alignment_ref=next((row["id"] for row in alignment if row["decision"] != "UNKNOWN" and row["final_start_ms"] <= start < row["final_end_ms"]), None))})

    for kind, key in (("scene_change", "cuts"), ("crop_reframe", "reframes"),
                      ("zoom_punch_in", "zooms")):
        for item in editing.get(key) or []:
            visual_item(kind, item, f"source_analysis.json:source_editing.{key}")
    for item in analysis.get("layout_changes") or (analysis.get("source_editing_evidence") or {}).get("layout_changes") or []:
        visual_item("layout_change", item, "source_analysis.json:layout_changes", .68)
    for item in visual.get("visual_units") or []:
        kind = {"b_roll": "b_roll_candidate", "screenshot": "inserted_image_candidate",
                "meme_or_graphic": "inserted_image_candidate"}.get(item.get("visual_type"))
        if kind:
            visual_item(kind, item, "source_analysis.json:visual_understanding", .65)
    for item in caption_system.get("overlays") or []:
        if item.get("role") not in {"caption", "title_hook"}:
            visual_item("overlay", item, "source_analysis.json:caption_system.overlays", .7)
    audio_edits = []
    for key, kind in (("music_segments", "music_presence"), ("sfx_events", "sfx_presence"),
                      ("ducking_events", "possible_gain_change")):
        for item in audio.get(key) or []:
            start, end = _span(item)
            audio_edits.append({"id": stable_id("audio", short_id, kind, start, item.get("id")), "type": kind,
                                "subtype": item.get("subtype"), "final_start_ms": start, "final_end_ms": end,
                                "source": "derived", "confidence": round(min(.8, float(item.get("confidence") or .45)), 4),
                                "evidence": _evidence(f"source_analysis.json:audio_intelligence.{key}", item.get("id"))})
    return {"story": story, "headline": headlines, "captions": captions,
            "visual_edits": visual_edits, "audio_edits": audio_edits}
