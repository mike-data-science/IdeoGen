"""Descriptive, source-only routing of already generated experimental variants.

No Gold input, score, media processing, or plan mutation. Safety Pass is read-only.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ..file_hash import sha256_file as sha256

from .planner_safety_pass_v1 import inspect as safety_inspect
from .planner_safety_pass_v1 import read, select_plan, source_range


ROLES = {"primary_review_candidate", "secondary_review_candidate", "hold_for_review", "reject_from_render"}




def span_duration(spans: list[list[float]]) -> float:
    return round(sum(end - start for start, end in spans), 3)


def covered(target: list[float], spans: list[list[float]], tolerance: float = .02) -> bool:
    return any(start - tolerance <= target[0] and target[1] <= end + tolerance for start, end in spans)


def subtract(base: list[list[float]], retained: list[list[float]]) -> list[list[float]]:
    """Source ranges present in base but absent from retained."""
    remaining = []
    for start, end in base:
        pieces = [(start, end)]
        for keep_start, keep_end in retained:
            next_pieces = []
            for left, right in pieces:
                if keep_end <= left or keep_start >= right:
                    next_pieces.append((left, right))
                else:
                    if keep_start > left:
                        next_pieces.append((left, min(keep_start, right)))
                    if keep_end < right:
                        next_pieces.append((max(keep_end, left), right))
            pieces = next_pieces
        remaining.extend([round(left, 3), round(right, 3)] for left, right in pieces if right - left > .015)
    return remaining


def optional_ranges(report: dict | None) -> list[list[float]]:
    if not report:
        return []
    return [candidate["removable_source_s"] for candidate in report.get("compression_candidates", [])
            if candidate["classification"] in {"redundant", "useful_optional"}
            and candidate.get("removable_source_s")]


def required_ranges(report: dict | None, safety: dict | None) -> list[list[float]]:
    ranges = [unit["source_s"] for unit in (report or {}).get("retained_units", [])
              if unit["classification"] in {"required_core", "required_context"}]
    ranges.extend(item["source_s"] for item in (safety or {}).get("minimum_context_protected", []))
    return ranges


def load_variant(name: str, path: Path) -> dict:
    document = read(path)
    if name == "aggressive_candidate" and "variants" in document and "retained_units" in document:
        variant = document["variants"]["aggressive_candidate"]
        spans = variant["retained_source_spans"]
        return {"variant": name, "path": str(path), "sha256": sha256(path),
                "spans": spans, "duration_s": span_duration(spans), "cuts": None,
                "document": document, "plan": None, "safety": None,
                "candidate_status": variant.get("safety_status", "not_revalidated"),
                "source_asr_sha256": document.get("source_asr_sha256")}
    plan = select_plan(document)
    spans = [list(source_range(item["source_s"], f"{name} retained span"))
             for item in plan.get("retained_passages", [])]
    if not spans or any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        raise ValueError(f"{name}: malformed or unordered retained source spans")
    calculated = span_duration(spans)
    declared = plan.get("estimated_final_duration_s")
    if not isinstance(declared, (int, float)) or not math.isfinite(declared) or abs(calculated - declared) > .015:
        raise ValueError(f"{name}: declared duration disagrees with retained source spans")
    _, safety = safety_inspect(path)
    asr_path = Path(document["generation_inputs"]["source_asr"])
    return {"variant": name, "path": str(path), "sha256": sha256(path),
            "spans": spans, "duration_s": calculated, "cuts": len(plan.get("removal_candidates", [])),
            "document": document, "plan": plan, "safety": safety,
            "candidate_status": safety["gate_decision"], "source_asr_sha256": sha256(asr_path)}


def eligibility(record: dict, baseline: dict | None, context: dict | None) -> dict:
    name, safety, spans = record["variant"], record.get("safety"), record["spans"]
    if not spans or any(start < 0 or end <= start for start, end in spans):
        return {"status": "reject", "reason": "Malformed retained source spans."}
    if name == "aggressive_candidate" and not safety:
        return {"status": "hold", "reason": "Review-only compression has not passed Planner Safety Pass."}
    if not safety:
        return {"status": "hold", "reason": "No current safety review is available."}
    if safety["gate_decision"] == "reject":
        return {"status": "reject", "reason": "Planner Safety Pass rejected the current plan."}
    if safety["gate_decision"] in {"uncertain", "variant_only"}:
        return {"status": "hold", "reason": f"Planner Safety Pass returned {safety['gate_decision']}."}
    checks = safety["current_opening_decision"]["checks"]
    if checks["entity_context"] in {"requires_context", "unsafe_semantic_jump"}:
        return {"status": "reject", "reason": "Unsafe entity or antecedent dependency."}
    if checks["opening_self_containment"] in {"needs_minimal_context", "ambiguous"}:
        return {"status": "hold", "reason": "Opening still needs context or is ambiguous."}
    if any(item["decision"] != "safe" for item in safety["cut_decisions"]):
        return {"status": "hold", "reason": "At least one cut is not fully safe."}
    if baseline:
        required = required_ranges(context, baseline.get("safety"))
        if any(not covered(item, spans) for item in required):
            return {"status": "reject", "reason": "A required core or context unit from the safe baseline is absent."}
        ending = baseline.get("plan", {}).get("payoff_ending_passages", [])
        if any(not covered(item["source_s"], spans) for item in ending if item.get("role") in {"payoff", "ending"}):
            return {"status": "reject", "reason": "Saved payoff or ending passage is absent."}
    if name == "alternate_opening":
        alternative = safety.get("alternate_opening_decision")
        if not alternative:
            return {"status": "hold", "reason": "No saved alternate-opening safety decision matches this variant."}
        if abs(alternative["source_s"][0] - spans[0][0]) > .02:
            return {"status": "hold", "reason": "Saved alternate-opening decision does not match the variant entry."}
        causal = alternative["checks"]["causal_setup"]
        if causal == "required_causal_setup" or alternative["decision"] == "reject":
            return {"status": "reject", "reason": "Required causal context would be removed."}
        if causal == "useful_causal_setup" or alternative["decision"] == "variant_only":
            return {"status": "hold", "reason": "Useful causal setup is lost; opening remains variant-only."}
        if alternative["decision"] != "safe":
            return {"status": "hold", "reason": f"Alternate opening is {alternative['decision']}."}
    if name == "minimal_context":
        if not context or not baseline:
            return {"status": "hold", "reason": "Frozen context-minimality evidence is missing."}
        frozen = context["variants"]["minimal_context"]
        if spans != frozen["retained_source_spans"]:
            return {"status": "reject", "reason": "Ranges differ from the frozen minimal-context variant."}
        if any(not attempt["accepted"] or attempt["safety_result"] != "safe"
               for attempt in context["safety_revalidation"]):
            return {"status": "hold", "reason": "A context cut failed safety revalidation."}
        removed_ids = set(frozen.get("removed_candidate_units", []))
        units = {unit["unit_id"]: unit for unit in context["retained_units"]}
        if any(units[item]["classification"] not in {"useful_optional", "redundant"}
               or units[item]["confidence"] != "high" for item in removed_ids):
            return {"status": "hold", "reason": "Removed material is not high-confidence optional or redundant."}
    if name == "aggressive_candidate":
        if not context:
            return {"status": "hold", "reason": "Frozen compression evidence is missing."}
        frozen = context["variants"]["aggressive_candidate"]
        if spans != frozen["retained_source_spans"]:
            return {"status": "reject", "reason": "Ranges differ from the frozen aggressive candidate."}
        units = {unit["unit_id"]: unit for unit in context["retained_units"]}
        shortened = frozen.get("shortened_candidate_units", [])
        if not shortened or any(units[item]["confidence"] != "high" for item in shortened):
            return {"status": "hold", "reason": "Aggressive compression includes medium-confidence or unproven removal."}
        return {"status": "safe", "reason": "Separately safety revalidated; all aggressive removals have high-confidence evidence."}
    return {"status": "safe", "reason": "Current plan and required context passed source-only safety review."}


def descriptive_features(record: dict, baseline: dict | None, context: dict | None) -> dict:
    spans, safety, plan = record["spans"], record.get("safety"), record.get("plan")
    baseline_spans = baseline["spans"] if baseline else spans
    removed = subtract(baseline_spans, spans)
    units = (context or {}).get("retained_units", [])
    uncertain_ids = [unit["unit_id"] for unit in units if unit["classification"] == "uncertain"
                     and any(min(unit["source_s"][1], end) - max(unit["source_s"][0], start) >
                             .5 * (unit["source_s"][1] - unit["source_s"][0]) for start, end in spans)]
    core = required_ranges(context, baseline.get("safety") if baseline else None)
    reference = (baseline or record).get("plan") or {}
    payoff_ranges = [p["source_s"] for p in reference.get("payoff_ending_passages", []) if p.get("role") == "payoff"]
    ending_ranges = [p["source_s"] for p in reference.get("payoff_ending_passages", []) if p.get("role") == "ending"]
    alternate = safety.get("alternate_opening_decision") if safety else None
    return {"planned_duration_s": record["duration_s"],
            "opening_source_s": spans[0][0] if spans else None,
            "retained_span_count": len(spans), "cut_count": record.get("cuts"),
            "compression_vs_safe_full_s": round((baseline or record)["duration_s"] - record["duration_s"], 3),
            "setup_removed_before_entry_s": round(sum(max(0, min(end, spans[0][0]) - start)
                                                       for start, end in baseline_spans), 3) if spans else None,
            "source_ranges_removed_vs_safe_full": removed,
            "optional_context_removed_s": round(sum(max(0, min(x[1], y[1]) - max(x[0], y[0]))
                                                    for x in removed for y in optional_ranges(context)), 3),
            "semantic_continuity": safety["current_opening_decision"]["checks"]["semantic_continuity"] if safety else "unavailable",
            "entity_context": safety["current_opening_decision"]["checks"]["entity_context"] if safety else "unavailable",
            "causal_context": alternate["checks"]["causal_setup"] if alternate and record["variant"] == "alternate_opening" else "not_applicable",
            "opening_self_containment": safety["current_opening_decision"]["checks"]["opening_self_containment"] if safety else "unavailable",
            "uncertain_unit_count": len(uncertain_ids) if context else None,
            "uncertain_unit_ids": uncertain_ids if context else None,
            "required_context_preserved": all(covered(item, spans) for item in core) if context else None,
            "payoff_preserved": all(covered(item, spans) for item in payoff_ranges) if payoff_ranges else None,
            "ending_preserved": all(covered(item, spans) for item in ending_ranges) if ending_ranges else None}


def dominates(a: dict, b: dict, context: dict | None) -> tuple[bool, str]:
    if a["eligibility"]["status"] != "safe" or b["eligibility"]["status"] != "safe":
        return False, "Dominance requires two fully safe variants."
    af, bf = a["features"], b["features"]
    if af["required_context_preserved"] is False or af["payoff_preserved"] is False or af["ending_preserved"] is False:
        return False, "Candidate loses required context, payoff, or ending."
    if af["uncertain_unit_count"] is not None and bf["uncertain_unit_count"] is not None and af["uncertain_unit_count"] > bf["uncertain_unit_count"]:
        return False, "Candidate introduces more uncertain retained units."
    if af["planned_duration_s"] > bf["planned_duration_s"] + .015:
        return False, "Candidate is longer."
    if subtract(a["spans"], b["spans"]):
        return False, "Candidate adds source material outside the compared variant."
    removed = subtract(b["spans"], a["spans"])
    if not removed:
        return False, "No source material is removed relative to the other variant."
    optional = optional_ranges(context)
    if any(not covered(item, optional, .015) for item in removed):
        return False, "Removed material is not wholly supported as optional or redundant."
    if af["planned_duration_s"] >= bf["planned_duration_s"] - .015 and af["retained_span_count"] >= bf["retained_span_count"]:
        return False, "No duration or structural simplification."
    return True, "Same safety and required passages; only documented optional or redundant source material is removed."


def assign_review_statuses(records: list[dict], comparisons: list[dict]) -> str | None:
    dominated = {comparison["b"] if comparison["relationship"] == f"{comparison['a']}_dominates" else comparison["a"]
                 for comparison in comparisons if comparison["relationship"] != "non_dominant"}
    for record in records:
        status = record["eligibility"]["status"]
        if status == "reject":
            role = "reject_from_render"
        elif status == "hold":
            role = "hold_for_review"
        else:
            role = "secondary_review_candidate" if record["variant"] in dominated else "primary_review_candidate"
        record["review_status"] = role
        record["review_reason"] = (record["eligibility"]["reason"] if status != "safe" else
                                   "A safe variant removes only documented optional material." if role == "primary_review_candidate" and record["variant"] != "safe_full" else
                                   "Safe fallback; a narrower variant dominates it." if role == "secondary_review_candidate" else
                                   "Safe variant with no established dominating alternative.")
    safe = [item for item in records if item["eligibility"]["status"] == "safe"]
    return "safe_full" if any(item["variant"] == "safe_full" for item in safe) else safe[0]["variant"] if safe else None


def decide(story_id: str, specs: list[tuple[str, Path]], context_path: Path | None = None) -> dict:
    if len({name for name, _ in specs}) != len(specs):
        raise ValueError("variant names must be unique")
    context = read(context_path) if context_path else None
    records = []
    for name, path in specs:
        try:
            records.append(load_variant(name, path))
        except (FileNotFoundError, KeyError, TypeError, ValueError) as exc:
            records.append({"variant": name, "path": str(path), "sha256": sha256(path) if path.exists() else None,
                            "spans": [], "duration_s": None, "cuts": None, "plan": None,
                            "safety": None, "load_error": str(exc)})
    baseline = next((item for item in records if item["variant"] == "safe_full" and item.get("safety")), None)
    identity = next((item.get("source_asr_sha256") for item in records if item.get("source_asr_sha256")), None)
    if context and identity and context.get("source_asr_sha256") != identity:
        raise ValueError("context report uses a different source ASR artifact")
    for record in records:
        if (identity and record.get("source_asr_sha256") and
                record["source_asr_sha256"] != identity):
            record["load_error"] = "Variant uses a different source ASR artifact."
        if record.get("load_error"):
            record["eligibility"] = {"status": "reject", "reason": record["load_error"]}
            record["features"] = None
        else:
            record["eligibility"] = eligibility(record, baseline, context)
            record["features"] = descriptive_features(record, baseline, context)
    comparisons = []
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            left_dominates, left_reason = dominates(left, right, context)
            right_dominates, right_reason = dominates(right, left, context)
            comparisons.append({"a": left["variant"], "b": right["variant"],
                                "relationship": (f"{left['variant']}_dominates" if left_dominates else
                                                 f"{right['variant']}_dominates" if right_dominates else "non_dominant"),
                                "reason": left_reason if left_dominates else right_reason if right_dominates else
                                f"A→B: {left_reason} B→A: {right_reason}"})
    fallback = assign_review_statuses(records, comparisons)
    return {"schema_version": "variant_decision_planner_v1", "story_id": story_id,
            "source_only": True, "gold_artifacts_read": False,
            "input_variants": [{"variant": item["variant"], "path": item["path"], "sha256": item["sha256"]}
                               for item in records],
            "context_report": {"path": str(context_path), "sha256": sha256(context_path)} if context_path else None,
            "variants": [{key: value for key, value in item.items() if key not in {"document", "plan", "safety"}}
                         for item in records],
            "pairwise_comparisons": comparisons,
            "fallback_variant": fallback,
            "uncertainty": ["Source-only roles describe review eligibility, not retention or edit quality.",
                            "Unmatched visual/audio presentation and listening naturalness remain outside this decision."]}
