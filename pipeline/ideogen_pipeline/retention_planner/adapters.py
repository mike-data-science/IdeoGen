"""Read-only adapters for the saved Retention Planner experiment artifacts."""

from __future__ import annotations

import json
from pathlib import Path

from ..file_hash import sha256_file as _hash
from typing import Any

from .contracts import PlannerDecision, PlannerInput, PlannerPlan, PlannerVariant, RenderRoute


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())




def _compressed(doc: dict) -> dict:
    matches = [plan for plan in doc.get("plans", []) if plan.get("variant") == "compressed"]
    if len(matches) != 1:
        raise ValueError("experimental plan must contain exactly one compressed plan")
    return matches[0]


def _identity(doc: dict, plan: dict) -> tuple[str, str, list[float]]:
    window = plan.get("source_story_window") or doc.get("source_story_window") or {}
    source_id = window.get("dataset")
    story_id = doc.get("story_id")
    if not source_id or not story_id:
        raise ValueError("experimental plan lacks source or story identity")
    return source_id, story_id, window["source_s"]


def _plan_id(source_id: str, story_id: str) -> str:
    return f"{source_id}:{story_id}:compressed"


def _subtract(base: list[list[float]], kept: list[list[float]]) -> list[list[float]]:
    missing = []
    for start, end in base:
        pieces = [(start, end)]
        for keep_start, keep_end in kept:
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
        missing.extend([round(left, 3), round(right, 3)] for left, right in pieces if right - left > .015)
    return missing


def planner_input_from_safety_plan(path: str | Path) -> PlannerInput:
    """Adapt an existing source-only envelope; this does not run ASR."""
    path = Path(path).resolve()
    doc = _read(path)
    plan = _compressed(doc)
    source_id, story_id, source_range = _identity(doc, plan)
    asr_path = Path(doc["generation_inputs"]["source_asr"]).resolve()
    asr = _read(asr_path)
    media_path = asr.get("media_fingerprint", {}).get("path")
    if not media_path:
        raise ValueError("source ASR has no media fingerprint path")
    refs = [item["semantic_unit_id"] for item in doc.get("source_semantic_timeline", {}).get("role_anchor_units", [])
            if item.get("semantic_unit_id")]
    return PlannerInput(
        schema_version=PlannerInput.VERSION, source_id=source_id,
        source_media_path=media_path, source_asr_path=str(asr_path),
        story_id=story_id, story_source_range=source_range,
        semantic_unit_refs=list(dict.fromkeys(refs)),
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "source_asr_sha256": _hash(asr_path), "gold_artifacts_read": False},
    )


def planner_plan_from_safety_plan(path: str | Path) -> PlannerPlan:
    path = Path(path).resolve()
    doc = _read(path)
    plan = _compressed(doc)
    source_id, story_id, source_range = _identity(doc, plan)
    report = plan.get("planner_safety_pass_v1")
    if not isinstance(report, dict):
        raise ValueError("input is not a safety-reviewed plan")
    # Older reviewed files contain individual decisions but no aggregate gate.
    # Preserve that absence instead of declaring them safe retroactively.
    safety = {"status": report.get("gate_decision", "unreported"),
              "current_opening_decision": (report.get("current_opening_decision") or {}).get("decision"),
              "alternate_opening_decision": (report.get("alternate_opening_decision") or {}).get("decision"),
              "cut_decisions": [item.get("decision") for item in report.get("cut_decisions", [])],
              "reference": str(path)}
    roles = {"hook": [plan["hook_candidate"]] if plan.get("hook_candidate") else [],
             "context": plan.get("context_passages", []),
             "proof_example": plan.get("proof_example_passages", []),
             "payoff": [item for item in plan.get("payoff_ending_passages", []) if item.get("role") == "payoff"],
             "ending": [item for item in plan.get("payoff_ending_passages", []) if item.get("role") == "ending"]}
    return PlannerPlan(
        schema_version=PlannerPlan.VERSION, plan_id=_plan_id(source_id, story_id),
        source_id=source_id, story_id=story_id, source_story_range=source_range,
        retained_source_spans=[item["source_s"] for item in plan["retained_passages"]],
        removal_candidates=plan.get("removal_candidates", []),
        reorder_candidates=plan.get("reorder_candidates", []), story_roles=roles,
        planned_duration_s=plan["estimated_final_duration_s"], safety=safety,
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "source_asr": doc["generation_inputs"]["source_asr"],
                    "gold_artifacts_read": False},
    )


def planner_variant_from_context(path: str | Path, variant_type: str) -> PlannerVariant:
    path = Path(path).resolve()
    report = _read(path)
    if report.get("source_only") is not True or report.get("gold_artifacts_read") is not False:
        raise ValueError("context report must be source-only")
    candidate = report["variants"][variant_type]
    parent_path = Path(report["input_plan"]).resolve()
    if _hash(parent_path) != report["input_plan_sha256"]:
        raise ValueError("context report parent plan has changed")
    parent = planner_plan_from_safety_plan(parent_path)
    spans = candidate["retained_source_spans"]
    removed = [{"source_s": item, "change": "removed_vs_parent"}
               for item in _subtract(parent.retained_source_spans, spans)]
    uncertainty = ["Review-only compression has not passed Safety Pass."] if candidate.get("review_only") else []
    return PlannerVariant(
        schema_version=PlannerVariant.VERSION, variant_id=f"{parent.plan_id}:{variant_type}",
        variant_type=variant_type, parent_plan_id=parent.plan_id,
        retained_source_spans=spans, removal_differences=removed,
        reorder_differences=[], planned_duration_s=candidate["planned_duration_s"],
        safety_status=candidate["safety_status"], uncertainty=uncertainty,
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "parent_plan": str(parent_path), "parent_plan_sha256": report["input_plan_sha256"],
                    "gold_artifacts_read": False},
    )


def planner_variant_from_opening(path: str | Path, safety_plan_path: str | Path) -> PlannerVariant:
    """The alternate artifact needs its separate saved causal/safety decision."""
    path, safety_plan_path = Path(path).resolve(), Path(safety_plan_path).resolve()
    doc = _read(path)
    plan = _compressed(doc)
    parent = planner_plan_from_safety_plan(safety_plan_path)
    source_id, story_id, _ = _identity(doc, plan)
    if (source_id, story_id) != (parent.source_id, parent.story_id):
        raise ValueError("alternate opening and safety plan describe different stories")
    review = _compressed(_read(safety_plan_path))["planner_safety_pass_v1"].get("alternate_opening_decision")
    if not review or review.get("decision") is None:
        raise ValueError("alternate opening has no saved safety decision")
    spans = [item["source_s"] for item in plan["retained_passages"]]
    if abs(spans[0][0] - review["source_s"][0]) > .02:
        raise ValueError("alternate opening differs from its saved safety decision")
    return PlannerVariant(
        schema_version=PlannerVariant.VERSION, variant_id=f"{parent.plan_id}:alternate_opening",
        variant_type="alternate_opening", parent_plan_id=parent.plan_id,
        retained_source_spans=spans,
        removal_differences=[{"source_s": item, "change": "removed_vs_parent"}
                             for item in _subtract(parent.retained_source_spans, spans)],
        reorder_differences=plan.get("reorder_candidates", []),
        planned_duration_s=plan["estimated_final_duration_s"],
        safety_status=review["decision"],
        uncertainty=[plan["opening_alt_execution"]["uncertainty"]]
        if plan.get("opening_alt_execution", {}).get("uncertainty") else [],
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "safety_artifact": str(safety_plan_path), "safety_sha256": _hash(safety_plan_path),
                    "gold_artifacts_read": False},
    )


def planner_decision_from_artifact(path: str | Path) -> PlannerDecision:
    path = Path(path).resolve()
    doc = _read(path)
    if doc.get("source_only") is not True or doc.get("gold_artifacts_read") is not False:
        raise ValueError("decision artifact must be source-only")
    primary = [item for item in doc["variants"] if item.get("review_status") == "primary_review_candidate"]
    if len(primary) != 1:
        raise ValueError("decision requires exactly one selected primary variant")
    selected = primary[0]
    fallback = next((item for item in doc["variants"] if item["variant"] == doc.get("fallback_variant")), None)
    if fallback is None:
        raise ValueError("decision fallback variant is missing")
    selected_path = Path(selected["path"]).resolve()
    fallback_path = Path(fallback["path"]).resolve()
    if _hash(selected_path) != selected["sha256"] or _hash(fallback_path) != fallback["sha256"]:
        raise ValueError("decision references a changed plan artifact")
    selected_plan = planner_plan_from_safety_plan(selected_path) if selected["variant"] != "alternate_opening" else None
    if selected_plan is None:
        selected_doc = _read(selected_path)
        raw = _compressed(selected_doc)
        source_id, story_id, _ = _identity(selected_doc, raw)
        parent_plan_id = _plan_id(source_id, story_id)
    else:
        parent_plan_id = selected_plan.plan_id
    fallback_plan_id = planner_plan_from_safety_plan(fallback_path).plan_id
    return PlannerDecision(
        schema_version=PlannerDecision.VERSION, decision_id=f"{doc['story_id']}:decision_v1",
        story_id=doc["story_id"], selected_variant_id=f"{parent_plan_id}:{selected['variant']}",
        selected_plan_path=str(selected_path), selected_plan_hash=selected["sha256"],
        selected_safety_status=selected["eligibility"]["status"],
        fallback_variant_id=f"{fallback_plan_id}:{fallback['variant']}",
        fallback_plan_path=str(fallback_path), fallback_plan_hash=fallback["sha256"],
        review_status=selected["review_status"], reason=selected["review_reason"],
        uncertainty=doc.get("uncertainty", []),
        input_hashes={item["variant"]: item["sha256"] for item in doc["input_variants"]},
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "context_report": doc.get("context_report"), "gold_artifacts_read": False},
    )


def render_route_from_artifact(path: str | Path) -> RenderRoute:
    path = Path(path).resolve()
    doc = _read(path)
    if doc.get("gold_artifacts_read") is not False:
        raise ValueError("route artifact must be source-only")
    decision_path = Path(doc["decision_artifact"]).resolve()
    if _hash(decision_path) != doc["decision_sha256"]:
        raise ValueError("route decision artifact has changed")
    decision = planner_decision_from_artifact(decision_path)
    if (str(Path(doc["selected_plan"]).resolve()) != decision.selected_plan_path or
            doc["selected_plan_sha256"] != decision.selected_plan_hash or
            doc["fallback_variant"] not in decision.fallback_variant_id or
            doc["fallback_plan_sha256"] != decision.fallback_plan_hash):
        raise ValueError("route differs from its frozen decision")
    result = doc.get("renderer_result") or {}
    return RenderRoute(
        schema_version=RenderRoute.VERSION,
        route_id=f"{doc['story_id']}:{doc['selected_variant']}:route_v1",
        decision_path=str(decision_path), decision_hash=doc["decision_sha256"],
        selected_variant_id=decision.selected_variant_id,
        selected_plan_path=decision.selected_plan_path, selected_plan_hash=decision.selected_plan_hash,
        fallback_variant_id=decision.fallback_variant_id,
        fallback_plan_path=decision.fallback_plan_path, fallback_plan_hash=decision.fallback_plan_hash,
        pre_render_safety=doc.get("pre_render_safety"),
        timeline_output_path=result.get("timeline"), render_output_path=result.get("mp4"),
        renderer_validation_path=result.get("validation"), status=doc["status"],
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "started_at_utc": doc.get("started_at_utc"),
                    "finished_at_utc": doc.get("finished_at_utc"),
                    "fallback_executed": doc.get("fallback_executed"), "gold_artifacts_read": False},
    )
