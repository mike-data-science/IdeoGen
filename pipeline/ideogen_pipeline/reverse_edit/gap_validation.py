"""Conservative transcript check for existing Reverse Edit removed-range candidates.

This is a read-only overlay. It never changes the underlying alignment or
removed_ranges and never decodes media or invokes a model.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from .preparation import file_fingerprint

RELIABLE_ANCHOR_CONFIDENCE = .7  # Existing removed-range anchor requirement.
STOPWORDS = {"a", "an", "and", "as", "at", "be", "but", "by", "do", "for", "from", "he", "i",
             "in", "is", "it", "of", "on", "or", "she", "so", "that", "the", "they", "this",
             "to", "was", "we", "were", "what", "when", "with", "you", "your", "are", "how"}
EVIDENCE_KINDS = {"raw_audio_match", "audio_spectral_match", "vocal_audio_match",
                  "visual_local_feature_match", "asr_local_alignment", "ordered_asr_words"}
FOCUS = {"manual_short_01": "manual/manual_short_01.reverse_edit_v1.json",
         "manual_short_02": "manual/manual_short_02.reverse_edit_v1.json",
         "manual_short_05": "manual/manual_short_05.reverse_edit_v1.json",
         "submagic_7": "submagic/7.reverse_edit_v1.json"}


def token(value: str) -> str:
    return re.sub(r"[^\w]", "", value.casefold().replace("’", "'"))


def one_edit(left: str, right: str) -> bool:
    if min(len(left), len(right)) < 5 or abs(len(left) - len(right)) > 1:
        return False
    i = j = errors = 0
    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            i += 1
            j += 1
        else:
            errors += 1
            if errors > 1:
                return False
            if len(left) > len(right):
                i += 1
            elif len(right) > len(left):
                j += 1
            else:
                i += 1
                j += 1
    return errors + (len(left) - i) + (len(right) - j) <= 1


def flatten_words(asr_data: dict[str, Any]) -> list[dict[str, Any]]:
    words = []
    for segment in asr_data.get("segments", []):
        for word in segment.get("words", []):
            if not isinstance(word.get("start"), (int, float)) or not isinstance(word.get("end"), (int, float)):
                continue
            normalized = token(word.get("word", ""))
            if normalized and word["end"] > word["start"]:
                words.append({"token": normalized, "text": word["word"],
                              "start_ms": round(word["start"] * 1000),
                              "end_ms": round(word["end"] * 1000)})
    return sorted(words, key=lambda word: word["start_ms"])


def _content_count(words: list[dict[str, Any]]) -> int:
    return sum(word["token"] not in STOPWORDS and len(word["token"]) >= 3 for word in words)


def phrase_matches(source_words: list[dict[str, Any]], short_words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find maximal contiguous local phrases, allowing a single-character ASR typo."""
    matches = []
    for i, source_word in enumerate(source_words):
        for j, short_word in enumerate(short_words):
            if source_word["token"] != short_word["token"] and not one_edit(source_word["token"], short_word["token"]):
                continue
            # A run beginning one word earlier will already cover this pair.
            if i and j and (source_words[i - 1]["token"] == short_words[j - 1]["token"] or
                            one_edit(source_words[i - 1]["token"], short_words[j - 1]["token"])):
                continue
            length = fuzzy = 0
            while i + length < len(source_words) and j + length < len(short_words):
                left, right = source_words[i + length]["token"], short_words[j + length]["token"]
                if left != right and not one_edit(left, right):
                    break
                fuzzy += left != right
                length += 1
            if length < 3:
                continue
            phrase = source_words[i:i + length]
            if _content_count(phrase) < 2:
                continue
            matches.append({"source_start_ms": phrase[0]["start_ms"],
                            "source_end_ms": phrase[-1]["end_ms"],
                            "final_start_ms": short_words[j]["start_ms"],
                            "final_end_ms": short_words[j + length - 1]["end_ms"],
                            "word_count": length, "fuzzy_word_count": fuzzy,
                            "source_phrase": " ".join(word["text"] for word in phrase),
                            "short_phrase": " ".join(word["text"] for word in short_words[j:j + length])})
    return sorted(matches, key=lambda match: (-match["word_count"], match["source_start_ms"],
                                              match["final_start_ms"]))


def _source_words_in_gap(source_words: list[dict[str, Any]], gap: dict[str, Any]) -> list[dict[str, Any]]:
    return [word for word in source_words
            if word["start_ms"] >= gap["source_start_ms"] and word["end_ms"] <= gap["source_end_ms"]]


def _anchors(gap: dict[str, Any], alignment: list[dict[str, Any]]) -> tuple[dict | None, dict | None]:
    evidence = next((item for item in gap["evidence"] if item.get("kind") == "gap_between_aligned_source_spans"), {})
    by_id = {item["id"]: item for item in alignment}
    return by_id.get(evidence.get("left_alignment_id")), by_id.get(evidence.get("right_alignment_id"))


def _reliable_ordered(left: dict | None, right: dict | None, gap: dict[str, Any]) -> bool:
    return bool(left and right and left["decision"] == right["decision"] == "KEEP"
                and min(left["confidence"], right["confidence"]) >= RELIABLE_ANCHOR_CONFIDENCE
                and left["final_end_ms"] <= right["final_start_ms"]
                and left["source_end_ms"] <= gap["source_start_ms"]
                and gap["source_end_ms"] <= right["source_start_ms"])


def _other_evidence(gap: dict[str, Any], alignment: list[dict[str, Any]], left: dict | None,
                    right: dict | None) -> list[dict[str, Any]]:
    found = []
    for item in alignment:
        if item is left or item is right or item.get("source_start_ms") is None:
            continue
        if min(item["source_end_ms"], gap["source_end_ms"]) <= max(item["source_start_ms"], gap["source_start_ms"]):
            continue
        kinds = sorted({e.get("kind") for e in item["evidence"] if e.get("kind") in EVIDENCE_KINDS})
        if item["decision"] in {"KEEP", "MOVE"} or (item["confidence"] >= RELIABLE_ANCHOR_CONFIDENCE and kinds):
            found.append({"alignment_id": item["id"], "decision": item["decision"],
                          "confidence": item["confidence"], "evidence_kinds": kinds})
    return found


def _asr_covers_gap(words: list[dict[str, Any]], gap: dict[str, Any]) -> bool:
    """Speech must span the bounded interval; do not verify mostly untranscribed gaps."""
    if len(words) < 4 or _content_count(words) < 2:
        return False
    if words[0]["start_ms"] - gap["source_start_ms"] > 2000:
        return False
    if gap["source_end_ms"] - words[-1]["end_ms"] > 2000:
        return False
    return all(words[i + 1]["start_ms"] - words[i]["end_ms"] <= 3000 for i in range(len(words) - 1))


def _inside_accepted_final(match: dict[str, Any], alignment: list[dict[str, Any]]) -> bool:
    return any(item["decision"] in {"KEEP", "MOVE"} and
               item["final_start_ms"] < match["final_end_ms"] and
               item["final_end_ms"] > match["final_start_ms"] for item in alignment)


def validate_gap(gap: dict[str, Any], alignment: list[dict[str, Any]],
                 source_words: list[dict[str, Any]], short_words: list[dict[str, Any]]) -> dict[str, Any]:
    left, right = _anchors(gap, alignment)
    words = _source_words_in_gap(source_words, gap)
    matches = phrase_matches(words, short_words)
    ordered = _reliable_ordered(left, right, gap)
    contradictory = _other_evidence(gap, alignment, left, right)
    recovered = []
    for match in matches:
        if (ordered and left["final_end_ms"] <= match["final_start_ms"] and
                match["final_end_ms"] <= right["final_start_ms"] and
                not _inside_accepted_final(match, alignment)):
            recovered.append(match)
    # Keep only a few non-overlapping, strongest local transcript correspondences.
    chosen = []
    for match in recovered:
        if not any(min(match["final_end_ms"], prior["final_end_ms"]) >
                   max(match["final_start_ms"], prior["final_start_ms"]) for prior in chosen):
            chosen.append(match)
    if matches:
        status, reason = "transcript_conflicted_gap", "source_gap_phrase_present_in_short_asr"
    elif not ordered:
        status, reason = "unresolved_gap", "unreliable_or_reordered_bounding_alignment"
    elif contradictory:
        status, reason = "unresolved_gap", "other_audio_vocal_visual_or_alignment_evidence"
    elif not _asr_covers_gap(words, gap):
        status, reason = "unresolved_gap", "insufficient_source_transcript_coverage"
    else:
        status, reason = "verified_removed_gap", "bounded_ordered_and_transcribed_source_speech_absent_from_short"
    return {"candidate_gap_id": gap["id"], "prior_status": "candidate_gap",
            "status": status, "reason": reason,
            "source_start_ms": gap["source_start_ms"], "source_end_ms": gap["source_end_ms"],
            "source_word_count": len(words), "reliable_ordered_bounds": ordered,
            "left_alignment_id": left["id"] if left else None,
            "right_alignment_id": right["id"] if right else None,
            "other_evidence": contradictory,
            "transcript_matches": matches[:8], "recovered_source_mappings": chosen[:8]}


def _short_phrase_audit(short_asr: dict[str, Any], alignment: list[dict[str, Any]],
                        validated: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mapping = [match for item in validated for match in item["recovered_source_mappings"]]
    output = []
    for segment in short_asr.get("segments", []):
        start, end = round(segment["start"] * 1000), round(segment["end"] * 1000)
        accepted = [item for item in alignment if item["decision"] in {"KEEP", "MOVE"}
                    and min(end, item["final_end_ms"]) > max(start, item["final_start_ms"])]
        recovered = [match for match in mapping
                     if min(end, match["final_end_ms"]) > max(start, match["final_start_ms"])]
        output.append({"final_start_ms": start, "final_end_ms": end, "text": segment["text"],
                       "status": "accepted_alignment" if any(item["final_start_ms"] <= start and
                                                               item["final_end_ms"] >= end for item in accepted)
                       else "partly_accepted_and_locally_recovered" if accepted and recovered
                       else "partly_accepted" if accepted else "locally_recovered" if recovered else "unresolved",
                       "accepted_alignment_ids": [item["id"] for item in accepted],
                       "recovered_source_ranges_ms": [[match["source_start_ms"], match["source_end_ms"]]
                                                      for match in recovered]})
    return output


def validate_document(document: dict[str, Any], source_asr: dict[str, Any],
                      short_asr: dict[str, Any]) -> dict[str, Any]:
    source_words, short_words = flatten_words(source_asr), flatten_words(short_asr)
    alignment = document["alignment"]
    validated = [validate_gap(gap, alignment, source_words, short_words)
                 for gap in document["removed_ranges"]]
    counts = {kind: sum(item["status"] == kind for item in validated)
              for kind in ("candidate_gap", "transcript_conflicted_gap", "verified_removed_gap", "unresolved_gap")}
    counts["candidate_gap"] = len(validated)
    verified_ms = sum(item["source_end_ms"] - item["source_start_ms"] for item in validated
                      if item["status"] == "verified_removed_gap")
    recovered = [dict(match, candidate_gap_id=item["candidate_gap_id"])
                 for item in validated for match in item["recovered_source_mappings"]]
    return {"schema_version": "reverse_edit_validated_gaps_v1",
            "analysis_id": document["analysis_id"], "source_id": document["identities"]["source_asset_id"],
            "short_id": document["dataset_provenance"]["short_id"],
            "origin": document["dataset_provenance"]["origin"],
            "gold": document["dataset_provenance"]["gold"],
            "summary": {"previous_candidate_gap_count": len(validated),
                        "verified_removed_gap_count": counts["verified_removed_gap"],
                        "transcript_conflicted_gap_count": counts["transcript_conflicted_gap"],
                        "unresolved_gap_count": counts["unresolved_gap"],
                        "verified_removed_source_duration_ms": verified_ms,
                        "recovered_source_mapping_count": len(recovered)},
            "validated_gaps": validated, "recovered_source_mappings": recovered,
            "short_phrase_audit": _short_phrase_audit(short_asr, alignment, validated),
            "limitations": ["Verified means transcript-supported absence within reliable ordered bounds, not a human-reviewed edit.",
                            "No editorial reason is inferred; untranscribed audio/visual content can remain unresolved.",
                            "Recovered source mappings are local transcript suggestions, not accepted KEEP spans.",
                            "Original alignment and removed_ranges are unchanged."]}


def run_focus(root: Path) -> list[dict[str, Any]]:
    results = root / "results"
    destination = results / "validated_gaps"
    destination.mkdir(parents=True, exist_ok=True)
    summaries = []
    for clip_id, relative in FOCUS.items():
        input_path = results / relative
        document = json.loads(input_path.read_text())
        prep = document["preparation"]
        source_asr_path, short_asr_path = Path(prep["source_asr_artifact"]), Path(prep["short_asr_artifact"])
        source_asr = json.loads(source_asr_path.read_text())["data"]
        short_asr = json.loads(short_asr_path.read_text())["data"]
        overlay = validate_document(document, source_asr, short_asr)
        overlay["input_artifacts"] = {"reverse_edit": str(input_path), "source_asr": str(source_asr_path),
                                      "short_asr": str(short_asr_path)}
        overlay["input_fingerprints"] = {name: file_fingerprint(path) for name, path in
                                         (("reverse_edit", input_path), ("source_asr", source_asr_path),
                                          ("short_asr", short_asr_path))}
        output = destination / f"{clip_id}.reverse_edit_validated_v1.json"
        if output.exists():
            raise FileExistsError(f"Validation result exists; refusing overwrite: {output}")
        output.write_text(json.dumps(overlay, indent=2, ensure_ascii=False) + "\n")
        summaries.append({"clip_id": clip_id, "output": str(output), **overlay["summary"]})
    return summaries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate only Antonv1 story group 01 from cached artifacts")
    parser.add_argument("--root", type=Path, default=Path("/data/IDEOGEN/gold/Antonv1"))
    args = parser.parse_args(argv)
    print(json.dumps(run_focus(args.root), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
