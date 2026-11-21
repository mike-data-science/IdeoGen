"""Conservative short-to-source temporal matching from audio and ASR words."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np

from .signatures import GRID_MS, AssetSignature
from .transcript_alignment import transcript_matches


# A half-second spectral coincidence can be caused by shared music or effects.
# Reordering needs either independent evidence or a sustained audio match.
MIN_AUDIO_ONLY_MOVE_MS = 1000


def stable_id(prefix: str, *parts: object) -> str:
    return f"{prefix}_{hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()[:14]}"


def frame_correspondence(short_hashes: list[str], source_hashes: list[str], row: dict[str, Any],
                         *, window_start_ms: int | None = None,
                         window_end_ms: int | None = None) -> tuple[int, int]:
    """Count visually comparable and matching frames on one audio/ASR alignment."""
    if not short_hashes or not source_hashes or row.get("decision") == "UNKNOWN":
        return 0, 0
    start = max(row["final_start_ms"], window_start_ms if window_start_ms is not None else row["final_start_ms"])
    end = min(row["final_end_ms"], window_end_ms if window_end_ms is not None else row["final_end_ms"])
    comparable = matches = 0
    for fi in range((start + GRID_MS - 1) // GRID_MS, (end + GRID_MS - 1) // GRID_MS):
        source_ms = row["source_start_ms"] + fi * GRID_MS - row["final_start_ms"]
        si = round(source_ms / GRID_MS)
        if fi >= len(short_hashes) or si < 0 or si >= len(source_hashes):
            continue
        left, right = short_hashes[fi], source_hashes[si]
        if len(left) != 18 or len(right) != 18:
            continue
        if int(left[:16], 16).bit_count() < 4 or int(right[:16], 16).bit_count() < 4:
            continue  # flat/near-flat frames are not identity evidence
        comparable += 1
        if (int(left[:16], 16) ^ int(right[:16], 16)).bit_count() <= 10 and abs(int(left[16:], 16) - int(right[16:], 16)) <= 2:
            matches += 1
    return comparable, matches


def _runs(match: np.ndarray, *, minimum: int) -> list[tuple[int, int, int]]:
    """(final index, source index, frame/word count), including reordered blocks."""
    final_count, source_count = match.shape
    runs = []
    for diagonal in range(-source_count + 1, final_count):
        fi, si = max(0, diagonal), max(0, -diagonal)
        while fi < final_count and si < source_count:
            if not match[fi, si]:
                fi += 1
                si += 1
                continue
            begin_f, begin_s = fi, si
            while fi < final_count and si < source_count and match[fi, si]:
                fi += 1
                si += 1
            if fi - begin_f >= minimum:
                runs.append((begin_f, begin_s, fi - begin_f))
    return runs


def _audio_matches(short: AssetSignature, source: AssetSignature, *, vocal: bool = False) -> list[dict[str, Any]]:
    short_frames = short.vocal_frames if vocal else short.audio_frames
    source_frames = source.vocal_frames if vocal else source.audio_frames
    if not short_frames or not source_frames:
        return []
    a = np.asarray(short_frames, dtype=np.float32)
    b = np.asarray(source_frames, dtype=np.float32)
    if a.shape[1] != b.shape[1]:
        return []
    similarity = a @ b.T
    active = (np.linalg.norm(a, axis=1) > .5)[:, None] & (np.linalg.norm(b, axis=1) > .5)[None, :]
    runs = _runs((similarity >= .965) & active, minimum=2)
    selected = []
    occupied_final: set[int] = set()
    for fi, si, count in sorted(runs, key=lambda run: (-run[2], -float(np.mean(np.diag(similarity[run[0]:run[0]+run[2], run[1]:run[1]+run[2]]))))):
        if any(i in occupied_final for i in range(fi, fi + count)):
            continue
        # A repeated source sequence makes absolute placement ambiguous.
        equivalent = [r for r in runs if r[0] == fi and r[2] >= count and r[1] != si]
        if equivalent:
            continue
        occupied_final.update(range(fi, fi + count))
        score = float(np.mean(np.diag(similarity[fi:fi+count, si:si+count])))
        selected.append({"final_start_ms": fi * GRID_MS, "final_end_ms": (fi + count) * GRID_MS,
                         "source_start_ms": si * GRID_MS, "source_end_ms": (si + count) * GRID_MS,
                         "confidence": round(min(.94, .65 + .2 * score + .015 * count), 4),
                         "evidence": [{"kind": ("vocal_audio_match" if vocal else
                                                "raw_audio_match" if short.vocal_frames and source.vocal_frames
                                                else "audio_spectral_match"), "grid_ms": GRID_MS,
                                       "matched_frames": count, "mean_cosine": round(score, 4)}]})
    return sorted(selected, key=lambda item: item["final_start_ms"])


def _visual_matches(short: AssetSignature, source: AssetSignature) -> list[dict[str, Any]]:
    if not short.visual_hashes or not source.visual_hashes:
        return []
    match = np.array([[
        len(left) == len(right) == 18
        and int(left[:16], 16).bit_count() >= 4
        and int(right[:16], 16).bit_count() >= 4
        and (int(left[:16], 16) ^ int(right[:16], 16)).bit_count() <= 10
        and abs(int(left[16:], 16) - int(right[16:], 16)) <= 2
        for right in source.visual_hashes] for left in short.visual_hashes], dtype=bool)
    runs = sorted(_runs(match, minimum=2), key=lambda item: -item[2])
    occupied = set()
    selected = []
    for fi, si, count in runs:
        if any(index in occupied for index in range(fi, fi + count)):
            continue
        if any(other[0] == fi and other[2] >= count and other[1] != si for other in runs):
            continue
        occupied.update(range(fi, fi + count))
        selected.append({"final_start_ms": fi * GRID_MS, "final_end_ms": (fi + count) * GRID_MS,
                         "source_start_ms": si * GRID_MS, "source_end_ms": (si + count) * GRID_MS,
                         "confidence": round(min(.78, .55 + .025 * count), 4),
                         "evidence": [{"kind": "frame_dhash_match", "matched_frames": count,
                                       "limitation": "crop_or_reframe_may_break_match"}]})
    return sorted(selected, key=lambda item: item["final_start_ms"])


def _compatible(left: dict[str, Any], right: dict[str, Any]) -> bool:
    overlap = min(left["final_end_ms"], right["final_end_ms"]) - max(left["final_start_ms"], right["final_start_ms"])
    if overlap <= 0:
        return False
    start_offset = abs((left["source_start_ms"] - left["final_start_ms"]) -
                       (right["source_start_ms"] - right["final_start_ms"]))
    end_offset = abs((left["source_end_ms"] - left["final_end_ms"]) -
                     (right["source_end_ms"] - right["final_end_ms"]))
    return start_offset <= 800 and end_offset <= 800


def _visual_compatible(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """Compare source time over the overlapping interval, allowing ASR drift."""
    start = max(left["final_start_ms"], right["final_start_ms"])
    end = min(left["final_end_ms"], right["final_end_ms"])
    if end <= start:
        return False
    def source_at(row: dict[str, Any], final_ms: int) -> float:
        return row["source_start_ms"] + (final_ms - row["final_start_ms"]) * (
            row["source_end_ms"] - row["source_start_ms"]) / max(1, row["final_end_ms"] - row["final_start_ms"])
    return max(abs(source_at(left, timestamp) - source_at(right, timestamp))
               for timestamp in (start, (start + end) // 2, end)) <= 800


def _fuse(primary: dict[str, Any], transcript: dict[str, Any], *, agreement_kind: str | None = None,
          bonus: float = .06) -> dict[str, Any]:
    first = primary if primary["final_start_ms"] <= transcript["final_start_ms"] else transcript
    last = primary if primary["final_end_ms"] >= transcript["final_end_ms"] else transcript
    primary_kinds = {e.get("kind") for e in primary["evidence"]}
    agreement_kind = agreement_kind or ("audio_asr_offset_agreement" if primary_kinds & {
        "audio_spectral_match", "raw_audio_match", "vocal_audio_match"} else "visual_asr_offset_agreement")
    return {"final_start_ms": first["final_start_ms"], "final_end_ms": last["final_end_ms"],
            "source_start_ms": first["source_start_ms"], "source_end_ms": last["source_end_ms"],
            "confidence": round(min(.97, max(primary["confidence"], transcript["confidence"]) + bonus), 4),
            "evidence": [*primary["evidence"], *transcript["evidence"],
                         {"kind": agreement_kind, "max_offset_delta_ms": 800}]}


def align_with_details(short: AssetSignature, source: AssetSignature,
                       *, visual_candidates: list[dict[str, Any]] | None = None,
                       precomputed_evidence=None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    if precomputed_evidence is None:
        audio = _audio_matches(short, source)
        vocal = _audio_matches(short, source, vocal=True)
        visual = _visual_matches(short, source) if not audio else []
        transcript, transcript_details = transcript_matches(short, source)
    else:
        audio, vocal, visual, transcript, transcript_details = precomputed_evidence
    selected = list(audio or visual)
    disagreements = []
    weak_vocal_candidates = 0
    for item in vocal:
        if item["final_end_ms"] - item["final_start_ms"] < MIN_AUDIO_ONLY_MOVE_MS:
            # A brief vocal spectral coincidence may be speech-like SFX or a
            # repeated syllable. It must not occupy time needed by strong ASR.
            weak_vocal_candidates += 1
            continue
        compatible = [candidate for candidate in selected if _compatible(candidate, item)]
        if compatible:
            chosen = max(compatible, key=lambda candidate: min(candidate["final_end_ms"], item["final_end_ms"]) -
                         max(candidate["final_start_ms"], item["final_start_ms"]))
            selected.remove(chosen)
            selected.append(_fuse(chosen, item, agreement_kind="raw_vocal_offset_agreement", bonus=.03))
            continue
        conflicting = [candidate for candidate in selected if min(candidate["final_end_ms"], item["final_end_ms"]) >
                       max(candidate["final_start_ms"], item["final_start_ms"])]
        if conflicting:
            disagreements.append({"final_start_ms": item["final_start_ms"], "final_end_ms": item["final_end_ms"],
                                  "vocal_source_start_ms": item["source_start_ms"],
                                  "raw_source_start_ms": conflicting[0]["source_start_ms"]})
        else:
            selected.append(item)
    transcript_details["raw_vocal_disagreements"] = disagreements
    transcript_details["weak_vocal_candidates_abstained"] = weak_vocal_candidates
    asr_vocal_disagreements = []
    for item in transcript:
        compatible = [candidate for candidate in selected if _compatible(candidate, item)]
        if compatible:
            chosen = max(compatible, key=lambda candidate: min(candidate["final_end_ms"], item["final_end_ms"]) -
                         max(candidate["final_start_ms"], item["final_start_ms"]))
            selected.remove(chosen)
            selected.append(_fuse(chosen, item))
            continue
        if item.get("ambiguous"):
            continue  # repeated phrase without independent offset evidence
        conflicting = [candidate for candidate in selected
                       if min(candidate["final_end_ms"], item["final_end_ms"]) >
                       max(candidate["final_start_ms"], item["final_start_ms"])]
        vocal_only_conflicts = [candidate for candidate in conflicting if
                                {e.get("kind") for e in candidate["evidence"]} == {"vocal_audio_match"}]
        for candidate in vocal_only_conflicts:
            asr_vocal_disagreements.append({"final_start_ms": candidate["final_start_ms"],
                                           "final_end_ms": candidate["final_end_ms"],
                                           "vocal_source_start_ms": candidate["source_start_ms"],
                                           "asr_source_start_ms": item["source_start_ms"]})
            selected.remove(candidate)
        conflicting = [candidate for candidate in conflicting if candidate not in vocal_only_conflicts]
        if not conflicting:
            selected.append(item)
        elif all(item["confidence"] > candidate["confidence"] + .12 for candidate in conflicting):
            for candidate in conflicting:
                selected.remove(candidate)
            selected.append(item)
    transcript_details["vocal_asr_disagreements"] = asr_vocal_disagreements
    visual_disagreements = []
    weak_visual_candidates = 0
    for item in visual_candidates or []:
        compatible = [candidate for candidate in selected if _visual_compatible(candidate, item)]
        if compatible:
            chosen = max(compatible, key=lambda candidate: min(candidate["final_end_ms"], item["final_end_ms"]) -
                         max(candidate["final_start_ms"], item["final_start_ms"]))
            expanded = _fuse(chosen, item, agreement_kind="visual_offset_agreement", bonus=.04)
            other_overlap = any(candidate is not chosen and candidate["final_start_ms"] < expanded["final_end_ms"]
                                and candidate["final_end_ms"] > expanded["final_start_ms"] for candidate in selected)
            if other_overlap:
                chosen["confidence"] = round(min(.97, chosen["confidence"] + .04), 4)
                chosen["evidence"] = [*chosen["evidence"], *item["evidence"],
                                      {"kind": "visual_offset_agreement", "max_offset_delta_ms": 800}]
            else:
                selected.remove(chosen)
                selected.append(expanded)
            continue
        conflicting = [candidate for candidate in selected if min(candidate["final_end_ms"], item["final_end_ms"]) >
                       max(candidate["final_start_ms"], item["final_start_ms"])]
        if conflicting:
            visual_disagreements.append({"final_start_ms": item["final_start_ms"],
                                         "final_end_ms": item["final_end_ms"],
                                         "visual_source_start_ms": item["source_start_ms"],
                                         "other_source_start_ms": conflicting[0]["source_start_ms"],
                                         "other_evidence": [e["kind"] for e in conflicting[0]["evidence"]]})
        elif item["evidence"][0].get("sampled_frames", 0) >= 3:
            selected.append(item)
        else:
            weak_visual_candidates += 1
    transcript_details["visual_disagreements"] = visual_disagreements
    transcript_details["weak_visual_candidates_abstained"] = weak_visual_candidates
    selected.sort(key=lambda item: item["final_start_ms"])
    result = []
    cursor = 0
    previous_source_start = -1
    previous_confidence = 0.0
    for item in selected:
        start, end = item["final_start_ms"], min(short.duration_ms, item["final_end_ms"])
        if end <= start or start < cursor:
            continue
        if start > cursor:
            result.append(_unknown(short.asset_id, cursor, start))
        reordered = previous_source_start > item["source_start_ms"]
        evidence_kinds = {e.get("kind") for e in item["evidence"]}
        independent_move_evidence = bool(evidence_kinds & {
            "asr_local_alignment", "audio_asr_offset_agreement", "visual_asr_offset_agreement"})
        sustained_audio = (bool(evidence_kinds & {"audio_spectral_match", "raw_audio_match"})
                           and end - start >= MIN_AUDIO_ONLY_MOVE_MS)
        vocal_only = ("vocal_audio_match" in evidence_kinds and not evidence_kinds & {
            "audio_spectral_match", "raw_audio_match", "asr_local_alignment", "frame_dhash_match"})
        visual_only = ("visual_local_feature_match" in evidence_kinds
                       and not evidence_kinds & {"audio_spectral_match", "raw_audio_match",
                                                "vocal_audio_match", "asr_local_alignment"})
        sustained_visual = (any(e.get("kind") == "visual_local_feature_match" and e.get("sampled_frames", 0) >= 4
                                for e in item["evidence"]) and end - start >= 2000)
        move_supported = (min(previous_confidence, item["confidence"]) >= .7
                          and (independent_move_evidence or sustained_audio or sustained_visual)
                          and not vocal_only and (not visual_only or sustained_visual))
        decision = (("MOVE" if move_supported else "UNKNOWN")
                    if reordered else "KEEP" if item["confidence"] >= (.7 if vocal_only else .62)
                    and (not vocal_only or end - start >= MIN_AUDIO_ONLY_MOVE_MS)
                    and (not visual_only or "visual_local_feature_match" in evidence_kinds
                         and any(e.get("sampled_frames", 0) >= 3 for e in item["evidence"])) else "UNKNOWN")
        if decision != "UNKNOWN":
            previous_source_start = item["source_start_ms"]
            previous_confidence = item["confidence"]
        row = {"id": stable_id("align", short.asset_id, source.asset_id, start, item["source_start_ms"]),
               "final_start_ms": start, "final_end_ms": end,
               "source_start_ms": item["source_start_ms"], "source_end_ms": item["source_end_ms"],
               "decision": decision, "source": "derived", "confidence": item["confidence"],
               "evidence": item["evidence"]}
        comparable, matching = frame_correspondence(short.visual_hashes, source.visual_hashes, row)
        if comparable >= 2 and matching / comparable >= .7:
            row["confidence"] = min(.98, round(row["confidence"] + .04, 4))
            row["evidence"].append({"kind": "frame_dhash_correspondence", "matching_frames": matching,
                                    "comparable_frames": comparable})
        if reordered and decision == "UNKNOWN":
            if min(previous_confidence, item["confidence"]) < .7:
                row["evidence"].append({"kind": "reorder_below_move_confidence_threshold", "threshold": .7})
            else:
                row["evidence"].append({"kind": "reorder_insufficient_independent_evidence",
                                        "audio_only_min_duration_ms": MIN_AUDIO_ONLY_MOVE_MS})
        result.append(row)
        cursor = end
    if cursor < short.duration_ms:
        result.append(_unknown(short.asset_id, cursor, short.duration_ms))
    # Only *internal* gaps between matched source spans qualify; the rest of a
    # long source was simply unselected and is not called an edit/cut.
    matched = sorted((item for item in result if item["decision"] in {"KEEP", "MOVE"} and item["confidence"] >= .7
                      and (not {e["kind"] for e in item["evidence"]} & {"vocal_audio_match"}
                           or bool({e["kind"] for e in item["evidence"]} & {
                               "audio_spectral_match", "raw_audio_match", "asr_local_alignment", "frame_dhash_match"}))
                      and (not {e["kind"] for e in item["evidence"]} & {"visual_local_feature_match"}
                           or bool({e["kind"] for e in item["evidence"]} & {
                               "audio_spectral_match", "raw_audio_match", "vocal_audio_match", "asr_local_alignment"})
                           or any(e.get("kind") == "visual_local_feature_match" and e.get("sampled_frames", 0) >= 4
                                  for e in item["evidence"]))),
                     key=lambda item: item["source_start_ms"])
    removals = []
    for left, right in zip(matched, matched[1:]):
        start, end = left["source_end_ms"], right["source_start_ms"]
        if end - start >= GRID_MS:
            removals.append({"id": stable_id("removed", source.asset_id, start, end),
                             "source_start_ms": start, "source_end_ms": end,
                             "reason_hypothesis": None, "source": "derived",
                             "confidence": round(min(left["confidence"], right["confidence"]) * .8, 4),
                             "evidence": [{"kind": "gap_between_aligned_source_spans",
                                           "left_alignment_id": left["id"], "right_alignment_id": right["id"]}]})
    return result, removals, transcript_details


def align(short: AssetSignature, source: AssetSignature) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows, removals, _ = align_with_details(short, source)
    return rows, removals


def _unknown(asset_id: str, start: int, end: int) -> dict[str, Any]:
    return {"id": stable_id("align_unknown", asset_id, start, end), "final_start_ms": start,
            "final_end_ms": end, "source_start_ms": None, "source_end_ms": None,
            "decision": "UNKNOWN", "source": "derived", "confidence": 0.0,
            "evidence": [{"kind": "no_reliable_source_match"}]}
