"""Unified source-only pre-render report for the existing experimental guards.

This orchestrates v1 checks without changing any proposed media ranges.
"""

from __future__ import annotations

import json
import math
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from ..file_hash import sha256_file as sha256

from .causal_setup_preservation_v1 import assess_causal_setup
from .opening_self_containment_v1 import assess_opening
from .semantic_continuity_guard_v1 import assess_cut, assess_duplicate_setup


def read(path: Path) -> dict:
    return json.loads(path.read_text())




def words_in(segments: list[dict], start: float, end: float) -> list[dict]:
    return [word for segment in segments for word in segment.get("words", [])
            if start - .005 <= (word["start"] + word["end"]) / 2 <= end + .005]


def speech(segments: list[dict], start: float, end: float) -> str:
    return " ".join(word["word"] for word in words_in(segments, start, end))


def decision_from_checks(entity: str, opening: str, causal: str | None,
                         semantic: str = "safe") -> str:
    """Existing policy only; no scoring or new cut thresholds."""
    if semantic in {"requires_context", "unsafe_semantic_jump"} or entity in {"requires_context", "unsafe_semantic_jump"}:
        return "reject"
    if semantic == "uncertain" or entity == "uncertain" or opening == "ambiguous" or causal == "uncertain":
        return "uncertain"
    if opening == "needs_minimal_context" or causal == "required_causal_setup":
        return "reject"
    if causal == "useful_causal_setup":
        return "variant_only"
    return "safe"


def model(decision: str, checks: dict, reason: str, confidence: str = "medium",
          required: list | None = None, optional: list | None = None,
          rejected: list | None = None) -> dict:
    return {"decision": decision,
            "checks": {"semantic_continuity": checks.get("semantic_continuity", "not_applicable"),
                       "entity_context": checks.get("entity_context", "not_applicable"),
                       "duplicate_setup": checks.get("duplicate_setup", "not_applicable"),
                       "opening_self_containment": checks.get("opening_self_containment", "not_applicable"),
                       "causal_setup": checks.get("causal_setup", "not_applicable")},
            "required_context": required or [], "optional_context": optional or [],
            "rejected_context": rejected or [], "confidence": confidence, "reason": reason}


def joins(segments: list[dict], spans: list[tuple[float, float]]) -> list[dict]:
    out = []
    for left, right in zip(spans, spans[1:]):
        result = assess_cut(speech(segments, *left), speech(segments, left[1], right[0]),
                            speech(segments, right[0], min(right[1], right[0] + 6)),
                            words_in(segments, left[1], right[0]))
        out.append({"source_s": [left[1], right[0]], **result})
    return out


def source_range(value: object, label: str) -> tuple[float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label}: expected [start, end] source timestamps")
    start, end = value
    if (not isinstance(start, (int, float)) or isinstance(start, bool) or
            not isinstance(end, (int, float)) or isinstance(end, bool) or
            not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start):
        raise ValueError(f"{label}: invalid source timestamps {value!r}")
    return float(start), float(end)


def select_plan(doc: dict) -> dict:
    if "plans" not in doc:
        if "retained_passages" not in doc:
            raise ValueError("plan: missing retained_passages or plans")
        return doc
    matches = [item for item in doc["plans"] if item.get("variant") == "compressed"]
    if len(matches) != 1:
        raise ValueError("plan: expected exactly one compressed variant")
    return matches[0]


def validate_inputs(doc: dict, plan: dict, envelope: dict) -> tuple[list, list, list]:
    retained = plan.get("retained_passages")
    if not isinstance(retained, list) or not retained:
        raise ValueError("plan: retained source spans are missing")
    spans = [source_range(item.get("source_s") if isinstance(item, dict) else None,
                          f"retained_passages[{index}]")
             for index, item in enumerate(retained)]
    if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        raise ValueError("plan: retained source spans are not ordered")
    cuts = plan.get("removal_candidates")
    if not isinstance(cuts, list):
        raise ValueError("plan: removal_candidates must be a list")
    cut_ranges = []
    for index, cut in enumerate(cuts):
        cut_ranges.append(source_range(cut.get("source_s") if isinstance(cut, dict) else None,
                                        f"removal_candidates[{index}]"))
        if cut.get("cut_safety") is not None and not isinstance(cut["cut_safety"], str):
            raise ValueError(f"removal_candidates[{index}]: cut_safety must be a string")
    try:
        segments = envelope["data"]["segments"]
    except (KeyError, TypeError) as exc:
        raise ValueError("source ASR: missing data.segments") from exc
    if not isinstance(segments, list) or not segments:
        raise ValueError("source ASR: segments are empty")
    try:
        asr_start = min(segment["start"] for segment in segments)
        asr_end = max(segment["end"] for segment in segments)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("source ASR: invalid segment timestamps") from exc
    reviewed_ranges = spans + cut_ranges
    if min(r[0] for r in reviewed_ranges) < asr_start - .01 or max(r[1] for r in reviewed_ranges) > asr_end + .01:
        raise ValueError("source ASR: does not cover reviewed source ranges")
    if not words_in(segments, *spans[0]):
        raise ValueError("source ASR: no words in first retained span")
    return spans, cuts, segments


def inspect(plan_path: Path, source_asr_path: Path | None = None) -> tuple[dict, dict]:
    parent = Path(plan_path).resolve()
    doc = deepcopy(read(parent))
    plan = select_plan(doc)
    embedded_asr = doc.get("generation_inputs", {}).get("source_asr")
    if source_asr_path is None:
        if not embedded_asr:
            raise ValueError("source ASR path missing: pass --source-asr")
        asr_path = Path(embedded_asr).resolve()
    else:
        asr_path = Path(source_asr_path).resolve()
    if embedded_asr:
        embedded_path = Path(embedded_asr).resolve()
        if embedded_path.exists() and sha256(asr_path) != sha256(embedded_path):
            raise ValueError("source ASR: differs from ASR recorded in plan")
    envelope = read(asr_path)
    spans, cuts, segments = validate_inputs(doc, plan, envelope)
    guard = plan.get("semantic_continuity_guard") or {}
    opening_review = plan.get("opening_self_containment_v1") or {}
    current_joins = joins(segments, spans)
    accepted_joins_safe = all(item["classification"] == "safe" for item in current_joins)

    # A/B: source order and the existing antecedent guard on accepted joins.
    required_context = [{"source_s": item["source_s"], "text": item["source_transcript"],
                         "purpose": item["reason"]}
                        for item in guard.get("context_spans_restored", [])]
    # C: reuse the saved deduplication decision; verify its source transcript.
    duplicate_status = "none_verified"
    prior = guard.get("duplicate_setup_removed")
    if prior:
        later = prior["retained_fuller_version_source_s"]
        duplicate = assess_duplicate_setup(prior["source_transcript"], speech(segments, *later))
        if duplicate["classification"] != "redundant_setup" or spans[0][0] < later[0] - .005:
            raise ValueError("plan: saved duplicate-opening decision disagrees with source ASR")
        duplicate_status = "verified_redundant_setup_removed"

    # D: opening v1 must still agree with cached retained source speech.
    first_segment = next((s for s in segments if s["end"] > spans[0][0] and s["start"] < spans[0][1]), None)
    if first_segment is None:
        raise ValueError("source ASR: no segment overlaps first retained span")
    first_text = speech(segments, max(spans[0][0], first_segment["start"]), min(spans[0][1], first_segment["end"]))
    following = speech(segments, first_segment["end"], min(spans[0][1], first_segment["end"] + 6))
    current_opening = assess_opening(first_text, following)
    if opening_review.get("opening_check") and current_opening["classification"] != opening_review["opening_check"]["classification"]:
        raise ValueError("plan: saved opening decision disagrees with source ASR")
    join_status = ("safe" if accepted_joins_safe else
                   "requires_context" if any(j["classification"] == "requires_context" for j in current_joins)
                   else "uncertain")
    opening_status = current_opening["classification"]
    current_decision = decision_from_checks("satisfied", opening_status, None, join_status)
    current = model(current_decision, {"semantic_continuity": join_status, "entity_context": "satisfied",
                             "duplicate_setup": duplicate_status,
                             "opening_self_containment": opening_status},
                    "Saved current opening remains source-ordered and self-contained.",
                    required=required_context)
    current["source_s"] = list(spans[0])

    # E/F: optional entry and minimum context, then causal preservation.
    alternate = None
    causal_review = None
    candidates = opening_review.get("later_entry_variant_candidates", [])
    if candidates:
        if len(candidates) != 1:
            raise ValueError("plan: expected at most one saved optional entry")
        choice = candidates[0]
        option = choice["optional_variant_choice"]
        alt_spans = [source_range(item, f"alternate retained span {index}")
                     for index, item in enumerate(option["retained_source_spans"])]
        if not alt_spans or any(a[1] > b[0] for a, b in zip(alt_spans, alt_spans[1:])):
            raise ValueError("plan: alternate retained spans are missing or unordered")
        alt_joins = joins(segments, alt_spans)
        alt_entity = "satisfied" if all(item["classification"] == "safe" for item in alt_joins) else "uncertain"
        alt_opening = assess_opening(choice["text"], speech(segments, choice["source_s"][1], alt_spans[0][1]))
        if alt_opening["classification"] != choice["opening_check"]["classification"]:
            raise ValueError("plan: saved alternate opening decision disagrees with source ASR")
        if "setup_passages_before_reviewed_entry" not in opening_review:
            raise ValueError("plan: alternate opening needs setup_passages_before_reviewed_entry")
        setup = deepcopy(opening_review["setup_passages_before_reviewed_entry"])
        for unit in setup:
            unit["words"] = words_in(segments, *unit["source_s"])
        response = speech(segments, choice["source_s"][1], alt_spans[0][1])
        if not response and len(alt_spans) > 1:
            response = speech(segments, alt_spans[1][0], min(alt_spans[1][1], alt_spans[1][0] + 9))
        causal_review = assess_causal_setup(setup, choice["text"], response,
                                            plan.get("hook_candidate", {}).get("source_semantic_role"))
        status = decision_from_checks(alt_entity, alt_opening["classification"],
                                      causal_review["classification"])
        if status == "reject" and causal_review["classification"] == "required_causal_setup":
            rejected = [{"source_s": item["source_s"], "text": item["text"]} for item in setup]
        else:
            rejected = []
        optional = ([{"source_s": causal_review["causal_context_source_range"],
                      "text": causal_review["causal_context_transcript_excerpt"], "kind": "useful_causal_setup"}]
                    if causal_review["classification"] == "useful_causal_setup" else
                    [{"source_s": unit["source_s"], "text": unit["text"], "kind": "noncausal_optional_context"}
                     for unit in setup] if causal_review["classification"] == "noncausal_optional_context" else [])
        alternate = model(status, {"semantic_continuity": "safe" if all(j["classification"] == "safe" for j in alt_joins) else "uncertain",
                                   "entity_context": alt_entity, "duplicate_setup": "none_new",
                                   "opening_self_containment": alt_opening["classification"],
                                   "causal_setup": causal_review["classification"]},
                          causal_review["reason"], causal_review["confidence"],
                          required=required_context, optional=optional, rejected=rejected)
        alternate.update({"source_s": choice["source_s"],
                          "retained_source_spans_if_selected": option["retained_source_spans"],
                          "automatically_selected": False})

    cut_decisions = []
    for cut in cuts:
        is_duplicate = bool(prior) and cut["source_s"][0] == prior["source_s"][0]
        enclosing_join = next((join for join in current_joins
                               if join["source_s"][0] - .01 <= cut["source_s"][0]
                               and cut["source_s"][1] <= join["source_s"][1] + .01), None)
        saved_status = cut.get("cut_safety")
        saved_semantic = ("safe" if saved_status in {"safe", "redundant_setup"} else
                          saved_status if saved_status in {"requires_context", "unsafe_semantic_jump"} else "uncertain")
        cut_semantic = (saved_semantic if saved_status not in {None, "safe", "redundant_setup"} else
                        enclosing_join["classification"] if enclosing_join else saved_semantic)
        cut_decision = decision_from_checks("satisfied", "self_contained", None, cut_semantic)
        item = model(cut_decision, {"semantic_continuity": cut_semantic, "entity_context": "satisfied",
                              "duplicate_setup": "verified_redundant_setup" if is_duplicate else "none_verified"},
                     "Source join reviewed by the continuity guard; saved cut status retained.",
                     required=[context for context in required_context
                               if abs(context["source_s"][1] - cut["source_s"][0]) < .01])
        item.update({"candidate_id": cut.get("candidate_id"), "source_s": cut["source_s"]})
        cut_decisions.append(item)
    rejected_original = []
    for item in guard.get("rejected_original_cuts", []):
        rejected_original.append({"source_s": item["original_source_s"],
                                  **model("reject", {"semantic_continuity": "requires_context",
                                                     "entity_context": "requires_context"},
                                          item["reason"],
                                          "high", required=required_context,
                                          rejected=[{"source_s": item["original_source_s"]}])})

    safety = {"version": "v1", "source_only": True, "gold_artifacts_read": False,
              "check_order": ["semantic_continuity", "entity_antecedent", "duplicate_setup",
                              "opening_self_containment", "minimum_sufficient_context", "causal_setup_preservation"],
              "current_opening_decision": current,
              "alternate_opening_decision": alternate,
              "cut_decisions": cut_decisions,
              "rejected_original_candidates": rejected_original,
              "accepted_join_checks": current_joins,
              "minimum_context_protected": required_context,
              "plan_ranges_changed": False,
              "prior_artifact_agreement": None}
    reviewed_decisions = [current["decision"], *(item["decision"] for item in cut_decisions)]
    safety["gate_decision"] = ("reject" if "reject" in reviewed_decisions else
                               "uncertain" if "uncertain" in reviewed_decisions else
                               "variant_only" if "variant_only" in reviewed_decisions else "safe")
    plan["planner_safety_pass_v1"] = safety
    doc["schema_version"] = "retention_planner_experiment_v1_safety_v1"
    provenance = doc.setdefault("generation_inputs", {})
    provenance["input_plan"] = str(parent)
    provenance["input_plan_sha256"] = sha256(parent)
    provenance["source_asr"] = str(asr_path)
    provenance["source_asr_sha256"] = sha256(asr_path)
    provenance["planner_safety_pass_version"] = "v1"
    provenance["planner_safety_reviewed_at_utc"] = datetime.now(timezone.utc).isoformat()
    provenance["gold_edit_artifacts_read"] = False
    return doc, safety
