"""Calibration diagnostics are observations, never extra KEEP/CUT truth."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Any

from .alignment import stable_id
from .signatures import GRID_MS, AssetSignature, fingerprint

DIAGNOSTICS_VERSION = "1.0"


def build_diagnostics(*, short: AssetSignature, source: AssetSignature | None,
                      alignment: list[dict[str, Any]], removed_ranges: list[dict[str, Any]],
                      transcript_details: dict[str, Any] | None = None) -> dict[str, Any]:
    transcript_details = transcript_details or {}
    accepted = [row for row in alignment if row["decision"] in {"KEEP", "MOVE"}]
    coverage = sum(row["final_end_ms"] - row["final_start_ms"] for row in accepted) / max(1, short.duration_ms)
    similarities = []
    for row in alignment:
        for evidence in row["evidence"]:
            if evidence.get("kind") not in {"audio_spectral_match", "raw_audio_match", "vocal_audio_match",
                                            "ordered_asr_words", "asr_local_alignment",
                                            "frame_dhash_match", "frame_dhash_correspondence",
                                            "visual_local_feature_match"}:
                continue
            similarity = evidence.get("mean_cosine")
            metric = ("vocal_spectral_cosine" if evidence["kind"] == "vocal_audio_match" else "spectral_cosine") if similarity is not None else None
            if evidence["kind"] == "ordered_asr_words":
                similarity, metric = 1.0, "matched_token_identity_only"
            elif evidence["kind"] == "asr_local_alignment":
                similarity = evidence.get("exact_words", 0) / max(1, evidence.get("matched_words", 0))
                metric = "exact_token_fraction_with_fuzzy_alignment"
            elif evidence["kind"] == "frame_dhash_match":
                similarity, metric = 1.0, "accepted_frame_hash_identity_only"
            elif evidence["kind"] == "frame_dhash_correspondence":
                similarity = evidence["matching_frames"] / max(1, evidence["comparable_frames"])
                metric = "sampled_frame_match_fraction"
            elif evidence["kind"] == "visual_local_feature_match":
                similarity = evidence.get("mean_inlier_fraction")
                metric = "orb_affine_ransac_inlier_fraction"
            similarities.append({"id": stable_id("evidence_metric", row["id"], evidence["kind"]),
                                 "alignment_id": row["id"], "kind": evidence["kind"],
                                 "similarity": round(similarity, 4) if similarity is not None else None,
                                 "similarity_metric": metric,
                                 "matched_units": evidence.get("matched_frames", evidence.get("matched_words",
                                                        evidence.get("matching_frames", evidence.get("mean_inliers")))),
                                 "confidence": row["confidence"], "source": "derived",
                                 "evidence": [{"kind": "alignment_evidence_ref", "alignment_id": row["id"]}]})
    unknown = [{"id": row["id"], "final_start_ms": row["final_start_ms"],
                "final_end_ms": row["final_end_ms"], "confidence": row["confidence"],
                "source": "derived", "evidence": row["evidence"]} for row in alignment if row["decision"] == "UNKNOWN"]
    gaps = []
    if source:
        spans = sorted((row for row in accepted if row["source_start_ms"] is not None),
                       key=lambda row: row["source_start_ms"])
        cursor = 0
        for row in spans:
            if row["source_start_ms"] > cursor:
                gaps.append(_gap(source.asset_id, cursor, row["source_start_ms"],
                                 "leading_unselected" if cursor == 0 else "internal_unmatched",
                                 removed_ranges))
            cursor = max(cursor, row["source_end_ms"])
        if cursor < source.duration_ms:
            gaps.append(_gap(source.asset_id, cursor, source.duration_ms,
                             "trailing_unselected" if spans else "entire_source_unmatched", removed_ranges))
    ambiguity = []
    if source and source.audio_frames and short.audio_frames:
        # Two-frame coarse hashes index possible repeats without another dense
        # short×source similarity matrix. This is a warning, not a match.
        source_hashes = [fingerprint([frame])[0] if any(frame) else "" for frame in source.audio_frames]
        short_hashes = [fingerprint([frame])[0] if any(frame) else "" for frame in short.audio_frames]
        pairs: dict[tuple[str, str], int] = defaultdict(int)
        for left, right in zip(source_hashes, source_hashes[1:]):
            if not left or not right:
                continue
            pairs[(left, right)] += 1
        for row in unknown:
            index = row["final_start_ms"] // GRID_MS
            if index + 1 < len(short_hashes):
                count = pairs.get((short_hashes[index], short_hashes[index + 1]), 0)
                if count > 1:
                    ambiguity.append({"id": stable_id("ambiguity", short.asset_id, row["final_start_ms"]),
                                      "final_start_ms": row["final_start_ms"], "final_end_ms": row["final_end_ms"],
                                      "possible_source_occurrences": count, "source": "derived", "confidence": 0.0,
                                      "evidence": [{"kind": "repeated_coarse_audio_pair_not_alignment"}]})
    asr_rows = [row for row in accepted if any(e.get("kind") in {"asr_local_alignment", "ordered_asr_words"}
                                               for e in row["evidence"])]
    audio_only_rows = [row for row in accepted if any(e.get("kind") in {"audio_spectral_match", "raw_audio_match"}
                                                 for e in row["evidence"])
                       and not any(e.get("kind") in {"asr_local_alignment", "ordered_asr_words"} for e in row["evidence"])]
    raw_rows = [row for row in accepted if any(e.get("kind") in {"audio_spectral_match", "raw_audio_match"}
                                              for e in row["evidence"])]
    vocal_rows = [row for row in accepted if any(e.get("kind") == "vocal_audio_match" for e in row["evidence"])]
    visual_rows = [row for row in accepted if any(e.get("kind") == "visual_local_feature_match"
                                                 for e in row["evidence"])]
    visual_intervals = sorted((max(row["final_start_ms"], item.get("final_start_ms", row["final_start_ms"])),
                               min(row["final_end_ms"], item.get("final_end_ms", row["final_end_ms"])))
                              for row in visual_rows for item in row["evidence"]
                              if item.get("kind") == "visual_local_feature_match")
    visual_covered_ms = 0
    merged_end = 0
    for start, end in visual_intervals:
        visual_covered_ms += max(0, end - max(start, merged_end))
        merged_end = max(merged_end, end)
    confidences = sorted(row["confidence"] for row in accepted)
    phrase_warnings = [{"id": stable_id("asr_ambiguity", short.asset_id, source.asset_id if source else "none"),
                        "count": transcript_details.get("ambiguous_phrase_count", 0), "source": "derived",
                        "confidence": 0.0, "evidence": [{"kind": "repeated_source_phrase_candidates_need_independent_corroboration"}]}
                       ] if transcript_details.get("ambiguous_phrase_count") else []
    span_evidence = [{"id": stable_id("span_evidence", row["id"]), "alignment_id": row["id"],
                      "evidence_types": [item.get("kind") for item in row["evidence"]],
                      "confidence": row["confidence"], "source": "derived",
                      "evidence": [{"kind": "alignment_ref", "alignment_id": row["id"]}]}
                     for row in alignment]
    return {"schema_version": DIAGNOSTICS_VERSION, "aligned_coverage": round(coverage, 4),
            "aligned_coverage_percent": round(coverage * 100, 2),
            "fused_aligned_coverage_percent": round(coverage * 100, 2),
            "transcript_matched_coverage_percent": round(sum(row["final_end_ms"] - row["final_start_ms"] for row in asr_rows)
                                                         / max(1, short.duration_ms) * 100, 2),
            "audio_only_coverage_percent": round(sum(row["final_end_ms"] - row["final_start_ms"] for row in audio_only_rows)
                                                  / max(1, short.duration_ms) * 100, 2),
            "raw_audio_coverage_percent": round(sum(row["final_end_ms"] - row["final_start_ms"] for row in raw_rows)
                                                / max(1, short.duration_ms) * 100, 2),
            "vocal_audio_coverage_percent": round(sum(row["final_end_ms"] - row["final_start_ms"] for row in vocal_rows)
                                                  / max(1, short.duration_ms) * 100, 2),
            "visual_supported_coverage_percent": round(visual_covered_ms / max(1, short.duration_ms) * 100, 2),
            "visual_supported_alignment_ids": [row["id"] for row in visual_rows],
            "visual_disagreements": transcript_details.get("visual_disagreements", []),
            "weak_visual_candidates_abstained": transcript_details.get("weak_visual_candidates_abstained", 0),
            "vocal_extraction_available": bool(short.vocal_frames and source and source.vocal_frames),
            "raw_vocal_disagreements": transcript_details.get("raw_vocal_disagreements", []),
            "vocal_asr_disagreements": transcript_details.get("vocal_asr_disagreements", []),
            "weak_vocal_candidates_abstained": transcript_details.get("weak_vocal_candidates_abstained", 0),
            "vocal_strengthened_alignment_ids": [row["id"] for row in vocal_rows if any(
                e.get("kind") in {"asr_local_alignment", "raw_audio_match", "audio_spectral_match"}
                for e in row["evidence"])],
            "asr_availability": {"source": bool(source and source.transcript_words),
                                 "short": bool(short.transcript_words)},
            "transcript_word_counts": {"source": len(source.transcript_words) if source else 0,
                                       "short": len(short.transcript_words)},
            "strong_asr_anchor_count": transcript_details.get("strong_anchor_count", 0),
            "ambiguous_phrase_warnings": phrase_warnings,
            "per_alignment_evidence": span_evidence,
            "confidence_distribution": {"min": confidences[0] if confidences else None,
                                        "median": confidences[len(confidences) // 2] if confidences else None,
                                        "max": confidences[-1] if confidences else None,
                                        "below_0_7": sum(value < .7 for value in confidences)},
            "mean_accepted_confidence": round(mean(row["confidence"] for row in accepted), 4) if accepted else None,
            "per_evidence_similarity": similarities, "ambiguity": ambiguity,
            "unmatched_final_ranges": unknown, "unmatched_source_gaps": gaps,
            "thresholds": {"audio_cosine_min": .965, "minimum_audio_frames": 2,
                           "minimum_transcript_words": 3, "asr_local_score_min": 7.0,
                           "vocal_cosine_min": .965, "vocal_only_keep_min_ms": 1000,
                           "vocal_only_move_allowed": False,
                           "keep_confidence_min": .62, "move_confidence_min": .7,
                           "removed_range_neighbor_confidence_min": .7,
                           "probable_source_coverage_min": .5},
            "note": "Diagnostics are for calibration and human review, not additional edit decisions."}


def _gap(asset_id: str, start: int, end: int, kind: str,
         removals: list[dict[str, Any]]) -> dict[str, Any]:
    return {"id": stable_id("source_gap", asset_id, start, end),
            "source_start_ms": start, "source_end_ms": end, "kind": kind,
            "removed_range_candidate_id": next((item["id"] for item in removals
                                                if item["source_start_ms"] == start and item["source_end_ms"] == end), None),
            "source": "derived", "confidence": 0.0,
            "evidence": [{"kind": "complement_of_accepted_alignment_not_cut_proof"}]}
