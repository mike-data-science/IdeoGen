"""Source-only context proposals for an already safety-reviewed experimental plan.

This does not edit media or change Planner Safety Pass decisions. Gold is never read.
"""

from __future__ import annotations

import json
import re
import tempfile
from copy import deepcopy
from pathlib import Path

from ..file_hash import sha256_file as sha256

from .planner_safety_pass_v1 import inspect as safety_inspect
from .planner_safety_pass_v1 import read, select_plan, speech, words_in
from .semantic_continuity_guard_v1 import assess_duplicate_setup, tokens




def overlap(a: list[float], b: list[float]) -> float:
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0]))


def duration(spans: list[list[float]]) -> float:
    return round(sum(end - start for start, end in spans), 3)


def retained_units(plan: dict, segments: list[dict]) -> list[dict]:
    units = []
    for span_index, retained in enumerate(plan["retained_passages"]):
        start, end = retained["source_s"]
        for segment_index, segment in enumerate(segments):
            if segment["end"] <= start or segment["start"] >= end:
                continue
            words = words_in([segment], start, end)
            if not words:
                continue
            unit_start = max(start, words[0]["start"])
            unit_end = min(end, words[-1]["end"])
            if unit_end <= unit_start:
                continue
            units.append({"unit_id": f"retained_{span_index + 1:02d}_{segment_index:04d}",
                          "span_id": retained.get("span_id"), "parent_source_s": [start, end],
                          "source_s": [round(unit_start, 3), round(unit_end, 3)],
                          "text": " ".join(word["word"] for word in words)})
    return units


def classify_unit(unit: dict, earlier: dict | None, later: dict | None,
                  anchors: list[dict], safety: dict, hook: dict | None = None) -> dict:
    span, text = unit["source_s"], unit["text"]
    required = next((context for context in safety.get("minimum_context_protected", [])
                     if overlap(span, context["source_s"]) > .05), None)
    if required:
        return {"classification": "required_context", "confidence": "high",
                "depends_on": [later["unit_id"]] if later else [], "dependency_type": "entity",
                "minimum_required_source_s": required["source_s"], "removable_source_s": None,
                "reason": required["purpose"]}

    alternate = safety.get("alternate_opening_decision") or {}
    for context in alternate.get("optional_context", []):
        if not context.get("source_s") or overlap(span, context["source_s"]) <= .05:
            continue
        context_range = context["source_s"]
        dependency = ["alternate_opening"] if context["kind"] == "useful_causal_setup" else []
        if context["kind"] == "useful_causal_setup" and context_range[1] < span[1] - .05:
            return {"classification": "compressible", "confidence": "medium",
                    "depends_on": dependency, "dependency_type": "causal",
                    "minimum_required_source_s": context_range,
                    "removable_source_s": [context_range[1], span[1]],
                    "reason": "The saved causal review identifies a shorter setup clause; the rest is a review-only compression candidate."}
        return {"classification": "useful_optional", "confidence": "medium",
                "depends_on": dependency,
                "dependency_type": "causal" if dependency else "none",
                "minimum_required_source_s": context_range if dependency else None,
                "removable_source_s": span if not dependency else None,
                "reason": "The saved opening review calls this context useful or optional; it is not an automatic cut."}

    matched = next((anchor for anchor in anchors if overlap(span, anchor["source_s"]) > .05), None)
    if matched and matched["role"] in {"proof", "payoff", "ending"}:
        return {"classification": "required_core", "confidence": "high", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": span,
                "removable_source_s": None, "reason": f"Saved story role: {matched['role']}."}
    if matched and matched["role"] == "context":
        if "?" in text:
            return {"classification": "required_core", "confidence": "medium", "depends_on": [],
                    "dependency_type": "none", "minimum_required_source_s": span,
                    "removable_source_s": None, "reason": "Saved context unit is the direct story question."}
        if re.search(r"\b(so that(?:'s| is)|that means|in other words)\b", text.casefold()):
            return {"classification": "required_context", "confidence": "medium",
                    "depends_on": [earlier["unit_id"]] if earlier else [],
                    "dependency_type": "semantic", "minimum_required_source_s": span,
                    "removable_source_s": None, "reason": "This unit identifies the referent of the preceding claim."}
        return {"classification": "useful_optional", "confidence": "medium", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": None,
                "removable_source_s": span, "reason": "Saved context adds stakes; necessity is not established."}

    if re.search(r"\b(so that's|so that is|that means|in other words)\b", text.casefold()):
        return {"classification": "required_context", "confidence": "medium",
                "depends_on": [earlier["unit_id"]] if earlier else [],
                "dependency_type": "semantic", "minimum_required_source_s": span,
                "removable_source_s": None, "reason": "This unit identifies the referent of a preceding claim."}
    if "?" in text:
        if len(tokens(text)) <= 4 and any(word.isdigit() for word in tokens(text)):
            return {"classification": "required_context", "confidence": "medium",
                    "depends_on": [earlier["unit_id"]] if earlier else [],
                    "dependency_type": "semantic", "minimum_required_source_s": span,
                    "removable_source_s": None, "reason": "Short numeric question checks the referent of the preceding claim."}
        return {"classification": "required_core", "confidence": "medium", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": span,
                "removable_source_s": None, "reason": "Direct retained story question."}

    if hook and overlap(span, hook["source_s"]) > .05:
        return {"classification": "required_core", "confidence": "medium", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": span,
                "removable_source_s": None, "reason": "Saved hook candidate supplies the selected entry."}

    if later and assess_duplicate_setup(text, later["text"])["classification"] == "redundant_setup":
        return {"classification": "redundant", "confidence": "high", "depends_on": [],
                "dependency_type": "semantic", "minimum_required_source_s": None,
                "removable_source_s": span,
                "reason": "The next retained unit repeats and completes this setup."}

    if tokens(text) in (["oh", "my", "god"], ["wow"], ["oh", "wow"]):
        return {"classification": "useful_optional", "confidence": "high", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": None,
                "removable_source_s": span,
                "reason": "Standalone reaction contains no new source-story fact or referent."}
    if re.search(r"\b(i (?:just )?moved to|living in a|first year of)\b", text.casefold()):
        return {"classification": "useful_optional", "confidence": "medium", "depends_on": [],
                "dependency_type": "none", "minimum_required_source_s": None,
                "removable_source_s": span,
                "reason": "Descriptive background is present; whether it is needed for stakes is uncertain."}
    if earlier and "?" in earlier["text"] and "?" not in text:
        return {"classification": "required_core", "confidence": "medium", "depends_on": [],
                "dependency_type": "chronological", "minimum_required_source_s": span,
                "removable_source_s": None, "reason": "This unit is the immediate answer to a retained question."}
    return {"classification": "uncertain", "confidence": "low", "depends_on": [],
            "dependency_type": "unknown", "minimum_required_source_s": None,
            "removable_source_s": None, "reason": "Existing story evidence does not establish necessity or dispensability."}


def candidate_for(unit: dict) -> dict | None:
    if unit["classification"] not in {"compressible", "redundant", "useful_optional"}:
        return None
    removable = unit["removable_source_s"]
    if not removable or removable[1] - removable[0] <= .05:
        return None
    parent = unit["parent_source_s"]
    # Absorb wordless tails so a candidate does not leave a tiny silent span.
    if abs(removable[1] - unit["source_s"][1]) < .01 and parent[1] - removable[1] < .5:
        removable = [removable[0], parent[1]]
    if abs(removable[0] - unit["source_s"][0]) < .01 and removable[0] - parent[0] < .5:
        removable = [parent[0], removable[1]]
    return {"unit_id": unit["unit_id"], "source_s": unit["source_s"],
            "classification": unit["classification"], "depends_on": unit["depends_on"],
            "minimum_required_source_s": unit["minimum_required_source_s"],
            "removable_source_s": [round(v, 3) for v in removable],
            "reason": unit["reason"], "confidence": unit["confidence"]}


def apply_removal(plan: dict, removal: list[float], segments: list[dict]) -> dict:
    updated = deepcopy(plan)
    new_spans = []
    changed = False
    for kept in plan["retained_passages"]:
        start, end = kept["source_s"]
        left, right = removal
        if left >= end or right <= start:
            new_spans.append(deepcopy(kept))
            continue
        if left < start - .01 or right > end + .01:
            raise ValueError("candidate must fit inside one retained span")
        changed = True
        for part_start, part_end in ((start, left), (right, end)):
            if part_end - part_start <= .05:
                continue
            part = deepcopy(kept)
            part["source_s"] = [round(part_start, 3), round(part_end, 3)]
            part["transcript_excerpt"] = speech(segments, part_start, part_end)
            if part["transcript_excerpt"].strip():
                new_spans.append(part)
    if not changed or not new_spans:
        raise ValueError("candidate did not leave retained speech")
    for index, part in enumerate(new_spans):
        part["span_id"] = f"minimality_keep_{index + 1:02d}"
        part["source_order"] = index + 1
    updated["retained_passages"] = new_spans
    updated["removal_candidates"] = deepcopy(plan["removal_candidates"]) + [
        {"candidate_id": f"minimality_remove_{len(plan['removal_candidates']) + 1:02d}",
         "source_s": removal, "category": "context_minimality_candidate"}]
    updated["estimated_final_duration_s"] = duration([part["source_s"] for part in new_spans])
    return updated


def revalidate(doc: dict, proposed: dict, asr_path: Path,
               reviewer=safety_inspect) -> tuple[bool, str]:
    candidate_doc = deepcopy(doc)
    if "plans" in candidate_doc:
        candidate_doc["plans"] = [proposed if item.get("variant") == "compressed" else item
                                  for item in candidate_doc["plans"]]
    else:
        candidate_doc = proposed
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "minimality_candidate.json"
        path.write_text(json.dumps(candidate_doc, ensure_ascii=False))
        try:
            _, review = reviewer(path, asr_path)
        except (ValueError, KeyError, TypeError) as exc:
            return False, f"safety review failed: {exc}"
    decision = review["gate_decision"]
    return decision == "safe", decision


def analyze(plan_path: Path) -> dict:
    plan_path = plan_path.resolve()
    doc = read(plan_path)
    plan = select_plan(doc)
    safety = plan.get("planner_safety_pass_v1")
    if not isinstance(safety, dict):
        raise ValueError("input must be a Planner Safety Pass v1 reviewed plan")
    if safety.get("gate_decision") not in (None, "safe"):
        raise ValueError("input safety gate is not safe")
    if safety.get("gate_decision") is None and (safety["current_opening_decision"]["decision"] != "safe" or
            any(c["decision"] != "safe" for c in safety["cut_decisions"])):
        raise ValueError("input safety decisions are not safe")
    asr_value = doc.get("generation_inputs", {}).get("source_asr")
    if not asr_value:
        raise ValueError("source ASR path missing from reviewed plan")
    asr_path = Path(asr_value)
    segments = read(asr_path)["data"]["segments"]
    units = retained_units(plan, segments)
    if not units:
        raise ValueError("source ASR has no retained speech units")
    anchors = doc.get("source_semantic_timeline", {}).get("role_anchor_units", [])
    for index, unit in enumerate(units):
        earlier = units[index - 1] if index else None
        later = units[index + 1] if index + 1 < len(units) else None
        unit.update(classify_unit(unit, earlier, later, anchors, safety, plan.get("hook_candidate")))
    candidates = [candidate for unit in units if (candidate := candidate_for(unit))]
    original_spans = [item["source_s"] for item in plan["retained_passages"]]
    accepted = deepcopy(plan)
    attempts = []
    for candidate in candidates:
        if (candidate["classification"] not in {"redundant", "useful_optional"} or
                candidate["confidence"] != "high" or candidate["depends_on"]):
            continue
        try:
            proposed = apply_removal(accepted, candidate["removable_source_s"], segments)
            passed, result = revalidate(doc, proposed, asr_path)
        except ValueError as exc:
            passed, result = False, str(exc)
        attempts.append({"unit_id": candidate["unit_id"], "removable_source_s": candidate["removable_source_s"],
                         "safety_result": result, "accepted": passed,
                         "action": "removed" if passed else "restored"})
        if passed:
            accepted = proposed
    minimal_spans = [item["source_s"] for item in accepted["retained_passages"]]
    aggressive = deepcopy(accepted)
    aggressive_candidates = []
    for candidate in candidates:
        if candidate["classification"] != "compressible" or candidate["confidence"] != "medium":
            continue
        try:
            aggressive = apply_removal(aggressive, candidate["removable_source_s"], segments)
        except ValueError:
            continue
        aggressive_candidates.append(candidate["unit_id"])
    return {"version": "context_minimality_v1", "source_only": True, "gold_artifacts_read": False,
            "input_plan": str(plan_path), "input_plan_sha256": sha256(plan_path),
            "source_asr": str(asr_path), "source_asr_sha256": sha256(asr_path),
            "story_id": doc.get("story_id"), "retained_units": units,
            "compression_candidates": candidates, "safety_revalidation": attempts,
            "variants": {
                "safe_full": {"retained_source_spans": original_spans,
                              "planned_duration_s": duration(original_spans), "safety_status": "safe"},
                "minimal_context": {"retained_source_spans": minimal_spans,
                                    "planned_duration_s": duration(minimal_spans),
                                    "removed_candidate_units": [a["unit_id"] for a in attempts if a["accepted"]],
                                    "safety_status": "safe"},
                "aggressive_candidate": {"retained_source_spans": [p["source_s"] for p in aggressive["retained_passages"]],
                                         "planned_duration_s": duration([p["source_s"] for p in aggressive["retained_passages"]]),
                                         "shortened_candidate_units": aggressive_candidates,
                                         "safety_status": "not_revalidated", "review_only": True}}}
