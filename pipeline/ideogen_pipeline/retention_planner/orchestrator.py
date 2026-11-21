"""Opt-in, source-only bridge from one selected candidate to a planner decision.

The packaged validated guards and decision rules remain the authorities.
No dataset plan, Gold edit, or media artifact is read during planning.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path

from ..file_hash import sha256_file as _hash
from typing import Any

from .adapters import planner_decision_from_artifact
from . import context_minimality_v1 as context_module
from . import opening_self_containment_v1 as opening_module
from . import planner_safety_pass_v1 as safety_module
from . import variant_decision_planner_v1 as decision_module
from .contracts import PlannerDecision, PlannerInput, PlannerPlan, PlannerVariant
from .input_adapter import planner_input_from_job_candidate

VERSION = "experimental_planner_orchestrator_v1"
_ROLES = ("hook", "context", "proof_example", "payoff", "ending")


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")




def _source_only(value: Any, label: str) -> None:
    serialized = json.dumps(value, ensure_ascii=False).lower().replace("\\", "/")
    if any(term in serialized for term in ("/gold/", "manual_short", "gold_evaluation", "human_correction")):
        raise ValueError(f"{label} contains Gold/manual edit information")


def _source_units(planner_input: PlannerInput) -> list[dict[str, Any]]:
    ref = planner_input.provenance.get("source_analysis_ref")
    if not ref:
        return []
    path = Path(ref)
    _source_only(str(path), "source analysis reference")
    envelope = _read(path)
    if envelope.get("stage") not in {"source_analysis","clipping_evidence"}:
        raise ValueError("source analysis reference is not a source_analysis checkpoint")
    units = envelope.get("data", {}).get("story_semantics", {}).get("semantic_units") or []
    # Selection also references optional context *before* the chosen window.
    # Preserve that reference in PlannerInput, but never extend the base plan.
    included = planner_input.provenance.get("candidate_role_refs", {}).get("semantic_unit_ids")
    wanted = set(included if included is not None else planner_input.semantic_unit_refs)
    return sorted((unit for unit in units if unit.get("semantic_unit_id") in wanted),
                  key=lambda unit: (unit["start_ms"], unit["end_ms"]))


def _base_plan(planner_input: PlannerInput, units: list[dict]) -> tuple[PlannerPlan, dict]:
    start, end = planner_input.story_source_range
    role_refs = planner_input.provenance.get("candidate_role_refs") or {}
    roles: dict[str, list[dict]] = {role: [] for role in _ROLES}
    anchors = []
    for unit in units:
        uid = unit["semantic_unit_id"]
        source_s = [unit["start_ms"] / 1000, unit["end_ms"] / 1000]
        if source_s[0] < start - .001 or source_s[1] > end + .001:
            raise ValueError("candidate semantic unit lies outside selected source range")
        primary = unit.get("primary_story_role")
        if uid == role_refs.get("hook_unit_id") or primary == "hook":
            role = "hook"
        elif uid in role_refs.get("payoff_reveal_unit_ids", []) or primary in {"payoff", "reveal"}:
            role = "payoff"
        elif primary in {"ending", "conclusion"}:
            role = "ending"
        elif primary in {"proof", "example", "evidence"}:
            role = "proof_example"
        elif uid in role_refs.get("setup_context_unit_ids", []) or primary in {"context", "setup"}:
            role = "context"
        else:
            continue
        passage = {"source_s": source_s, "semantic_unit_id": uid, "source_semantic_role": primary}
        roles[role].append(passage)
        anchors.append({"source_s": source_s, "semantic_unit_id": uid,
                        "role": "proof" if role == "proof_example" else role})
    plan_id = f"{planner_input.source_id}:{planner_input.story_id}:compressed"
    canonical = PlannerPlan(
        schema_version=PlannerPlan.VERSION, plan_id=plan_id,
        source_id=planner_input.source_id, story_id=planner_input.story_id,
        source_story_range=[start, end], retained_source_spans=[[start, end]],
        removal_candidates=[], reorder_candidates=[], story_roles=roles,
        planned_duration_s=round(end - start, 3), safety={"status": "unreported"},
        provenance={"input_adapter_version": planner_input.provenance.get("adapter_version"),
                    "candidate_id": planner_input.provenance.get("candidate_id"),
                    "gold_artifacts_read": False},
    )
    # This envelope is the input schema accepted by the unchanged Safety Pass,
    # Context Minimality, and Variant Decision modules.
    raw = {
        "schema_version": "retention_planner_experiment_v1", "story_id": planner_input.story_id,
        "source_only": True, "gold_artifacts_read": False,
        "source_story_window": {"dataset": planner_input.source_id, "source_s": [start, end]},
        "source_semantic_timeline": {"role_anchor_units": anchors},
        "generation_inputs": {"source_asr": planner_input.source_asr_path},
        "plans": [{
            "variant": "compressed", "source_story_window": {"dataset": planner_input.source_id,
                                                          "source_s": [start, end]},
            "retained_passages": [{"span_id": "safe_full_01", "source_order": 1,
                                   "source_s": [start, end]}],
            "removal_candidates": [], "reorder_candidates": [],
            "hook_candidate": roles["hook"][0] if roles["hook"] else None,
            "context_passages": roles["context"],
            "proof_example_passages": roles["proof_example"],
            "payoff_ending_passages": [*({**item, "role": "payoff"} for item in roles["payoff"]),
                                       *({**item, "role": "ending"} for item in roles["ending"])],
            "estimated_final_duration_s": canonical.planned_duration_s,
        }],
    }
    return canonical, raw


def _opening_proposal(raw: dict, units: list[dict], segments: list[dict], safety_module: Any) -> bool:
    """Expose one later source beat to the existing opening/causal review."""
    opening = opening_module
    plan = raw["plans"][0]
    first, end = plan["retained_passages"][0]["source_s"]
    for unit in units:
        entry = unit["start_ms"] / 1000
        finish = unit["end_ms"] / 1000
        if entry <= first + .05 or finish > end + .001:
            continue
        text = safety_module.speech(segments, entry, finish)
        beat = opening.beat_type(text)
        opening_check = opening.assess_opening(text, safety_module.speech(segments, finish, end))
        if not beat or opening_check["classification"] != "self_contained":
            continue
        setup = []
        for segment in segments:
            left, right = max(first, segment["start"]), min(entry, segment["end"])
            if right - left <= .05:
                continue
            setup_text = safety_module.speech([segment], left, right)
            if setup_text:
                setup.append({"source_s": [left, right], "text": setup_text,
                              **opening.classify_setup(setup_text, text)})
        if not setup:
            continue
        choice = {"source_s": [entry, finish], "text": text, "beat_type": beat,
                  "opening_check": opening_check,
                  "optional_variant_choice": {"retained_source_spans": [[entry, end]],
                                              "estimated_final_duration_s": round(end - entry, 3),
                                              "automatically_applied": False}}
        plan["opening_self_containment_v1"] = {
            "setup_passages_before_reviewed_entry": setup,
            "later_entry_variant_candidates": [choice],
            "automatic_plan_change": False,
        }
        return True
    return False


def _review(safety_module: Any, input_path: Path, asr_path: Path, output_path: Path) -> dict:
    reviewed, report = safety_module.inspect(input_path, asr_path)
    # The guard records wall-clock review time; omit that metadata from frozen
    # artifacts so identical source inputs yield identical content and hashes.
    reviewed.get("generation_inputs", {}).pop("planner_safety_reviewed_at_utc", None)
    _write(output_path, reviewed)
    return report


def _variant(parent: PlannerPlan, name: str, path: Path, raw: dict,
             status: str, differences: list[dict] | None = None) -> PlannerVariant:
    plan = raw["plans"][0]
    spans = [item["source_s"] for item in plan["retained_passages"]]
    return PlannerVariant(
        schema_version=PlannerVariant.VERSION, variant_id=f"{parent.plan_id}:{name}",
        variant_type=name, parent_plan_id=parent.plan_id,
        retained_source_spans=spans, removal_differences=differences or [],
        reorder_differences=[], planned_duration_s=plan["estimated_final_duration_s"],
        safety_status=status, uncertainty=[] if status == "safe" else ["Safety review abstained."],
        provenance={"input_artifact": str(path), "input_sha256": _hash(path),
                    "gold_artifacts_read": False},
    )


def run_experimental_planner(planner_input: PlannerInput, *, output_dir: str | Path) -> PlannerDecision:
    """Review one source candidate; never select clips, transcribe, or render."""
    if not isinstance(planner_input, PlannerInput):
        raise TypeError("planner_input must be a canonical PlannerInput")
    _source_only(planner_input.to_dict(), "PlannerInput")
    output_dir = Path(output_dir).resolve()
    _source_only(str(output_dir), "output directory")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"output directory must be empty: {output_dir}")
    asr_path = Path(planner_input.source_asr_path)
    if not asr_path.is_file():
        raise FileNotFoundError(f"required source ASR is missing: {asr_path}")
    asr = _read(asr_path)
    if not isinstance(asr.get("data", {}).get("segments"), list) or not asr["data"]["segments"]:
        raise ValueError("required source ASR has no segments")
    units = _source_units(planner_input)
    canonical, raw = _base_plan(planner_input, units)
    opening_proposed = _opening_proposal(raw, units, asr["data"]["segments"], safety_module)
    output_dir.mkdir(parents=True, exist_ok=True)
    input_path = output_dir / "planner_input.json"
    base_path = output_dir / "base_plan.json"
    guard_input_path = output_dir / "base_plan.guard_input.json"
    _write(input_path, planner_input.to_dict())
    _write(base_path, canonical.to_dict())
    _write(guard_input_path, raw)
    manifest = {"orchestrator_version": VERSION,
                "candidate_id": planner_input.provenance.get("candidate_id"),
                "source_id": planner_input.source_id, "story_id": planner_input.story_id,
                "input_hashes": {"planner_input": _hash(input_path), "source_asr": _hash(asr_path),
                                 "base_plan": _hash(base_path)},
                "stages_executed": ["base_plan", "planner_safety_pass_v1"],
                "stages_skipped": [], "variants_produced": [], "errors_or_abstentions": [],
                "gold_artifacts_read": False, "output_artifacts": {}}
    safety_path = output_dir / "safety" / "safe_full.json"
    report = _review(safety_module, guard_input_path, asr_path, safety_path)
    if opening_proposed:
        manifest["stages_executed"].extend(["opening_self_containment_v1",
                                            "causal_setup_preservation_v1"])
    if report["gate_decision"] != "safe":
        manifest["errors_or_abstentions"].append(f"safe_full safety: {report['gate_decision']}")
    safe_path = output_dir / "variants" / "safe_full.json"
    _write(safe_path, _read(safety_path))
    safe_variant = _variant(canonical, "safe_full", safe_path, _read(safe_path), report["gate_decision"])
    _write(output_dir / "variants" / "safe_full.contract.json", safe_variant.to_dict())
    manifest["variants_produced"].append("safe_full")
    specs = [("safe_full", safe_path)]
    context_path = None
    context = None
    if report["gate_decision"] == "safe":
        context_path = output_dir / "context_minimality.json"
        context = context_module.analyze(safety_path)
        _write(context_path, context)
        manifest["stages_executed"].append("context_minimality_v1")
        proposed = context["variants"]["minimal_context"]
        current = context["variants"]["safe_full"]
        if proposed["retained_source_spans"] != current["retained_source_spans"]:
            minimal_raw = deepcopy(_read(safety_path))
            minimal_plan = minimal_raw["plans"][0]
            # Recreate only the cuts accepted and frozen by Context Minimality.
            accepted_ids = set(proposed["removed_candidate_units"])
            for candidate in context["compression_candidates"]:
                if candidate["unit_id"] in accepted_ids:
                    minimal_plan = context_module.apply_removal(
                        minimal_plan, candidate["removable_source_s"], asr["data"]["segments"])
            if [item["source_s"] for item in minimal_plan["retained_passages"]] != proposed["retained_source_spans"]:
                raise ValueError("minimal-context reconstruction differs from frozen candidate")
            minimal_raw["plans"][0] = minimal_plan
            proposal_path = output_dir / "variants" / "minimal_context.proposed.json"
            _write(proposal_path, minimal_raw)
            reviewed_path = output_dir / "safety" / "minimal_context.json"
            minimal_report = _review(safety_module, proposal_path, asr_path, reviewed_path)
            minimal_path = output_dir / "variants" / "minimal_context.json"
            _write(minimal_path, _read(reviewed_path))
            specs.append(("minimal_context", minimal_path))
            differences = [{"source_s": item["removable_source_s"], "classification": item["classification"]}
                           for item in context["compression_candidates"] if item["unit_id"] in accepted_ids]
            minimal_variant = _variant(canonical, "minimal_context", minimal_path,
                                       _read(minimal_path), minimal_report["gate_decision"], differences)
            _write(output_dir / "variants" / "minimal_context.contract.json", minimal_variant.to_dict())
            manifest["variants_produced"].append("minimal_context")
            manifest["stages_executed"].append("minimal_context_safety_review")
            if minimal_report["gate_decision"] != "safe":
                manifest["errors_or_abstentions"].append(
                    f"minimal_context safety: {minimal_report['gate_decision']}")
        else:
            manifest["stages_skipped"].append("minimal_context: no accepted high-confidence cut")
    else:
        manifest["stages_skipped"].append("context_minimality: safe_full not safe")
    alternate_review = report.get("alternate_opening_decision") if opening_proposed else None
    optional_setup = (decision_module.optional_ranges(context) if context else [])
    alternate_removed = ([canonical.source_story_range[0], alternate_review["source_s"][0]]
                         if alternate_review else None)
    if (alternate_review and alternate_review["decision"] == "safe" and
            decision_module.subtract([alternate_removed], optional_setup)):
        manifest["stages_skipped"].append(
            "alternate_opening: removed lead-in lacks optional-context evidence")
        alternate_review = None
    if alternate_review:
        candidate_spans = alternate_review["retained_source_spans_if_selected"]
        alternate_raw = deepcopy(_read(safety_path))
        alternate_plan = alternate_raw["plans"][0]
        alternate_plan["retained_passages"] = [{"span_id": "alternate_opening_01", "source_order": 1,
                                                 "source_s": candidate_spans[0]}]
        alternate_plan["estimated_final_duration_s"] = round(
            sum(right - left for left, right in candidate_spans), 3)
        proposed_path = output_dir / "variants" / "alternate_opening.proposed.json"
        _write(proposed_path, alternate_raw)
        reviewed_path = output_dir / "safety" / "alternate_opening.json"
        alternate_gate = _review(safety_module, proposed_path, asr_path, reviewed_path)
        alternate_path = output_dir / "variants" / "alternate_opening.json"
        _write(alternate_path, _read(reviewed_path))
        status = (alternate_review["decision"] if alternate_gate["gate_decision"] == "safe"
                  else alternate_gate["gate_decision"])
        alternate_variant = _variant(canonical, "alternate_opening", alternate_path,
                                     _read(alternate_path), status,
                                     [{"source_s": [canonical.source_story_range[0],
                                                    candidate_spans[0][0]], "classification": "opening_setup"}])
        _write(output_dir / "variants" / "alternate_opening.contract.json", alternate_variant.to_dict())
        specs.append(("alternate_opening", alternate_path))
        manifest["variants_produced"].append("alternate_opening")
        manifest["stages_executed"].append("alternate_opening_safety_review")
        if status != "safe":
            manifest["errors_or_abstentions"].append(f"alternate_opening: {status}")
    else:
        manifest["stages_skipped"].append("alternate_opening: no supported later entry")
    decision_artifact = decision_module.decide(planner_input.story_id, specs, context_path)
    decision_path = output_dir / "variant_decision.experiment.json"
    _write(decision_path, decision_artifact)
    manifest["stages_executed"].append("variant_decision_planner_v1")
    primary = [item for item in decision_artifact["variants"]
               if item.get("review_status") == "primary_review_candidate"]
    if len(primary) != 1:
        manifest["errors_or_abstentions"].append("no single safe primary review candidate")
        _write(output_dir / "run_manifest.json", manifest)
        raise ValueError("planner abstained: no single safe primary review candidate")
    decision = planner_decision_from_artifact(decision_path)
    _write(output_dir / "decision.json", decision.to_dict())
    manifest["final_decision"] = {"selected_variant_id": decision.selected_variant_id,
                                  "review_status": decision.review_status,
                                  "selected_safety_status": decision.selected_safety_status,
                                  "fallback_variant_id": decision.fallback_variant_id}
    manifest["output_artifacts"] = {"planner_input": str(input_path), "base_plan": str(base_path),
                                    "safe_full": str(safe_path), "context": str(context_path) if context_path else None,
                                    "decision": str(output_dir / "decision.json")}
    _write(output_dir / "run_manifest.json", manifest)
    return decision


def run_from_selected_candidate(candidate: dict, *, job_dir: str | Path,
                                output_dir: str | Path) -> PlannerDecision:
    """Thin opt-in boundary: selected ScoreStage candidate -> PlannerInput."""
    return run_experimental_planner(planner_input_from_job_candidate(candidate, job_dir),
                                    output_dir=output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Opt-in source-only planner experiment")
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    score = _read(args.job_dir / "score.json")
    selected = [item for item in score.get("data", {}).get("clips", [])
                if item.get("candidate_id") == args.candidate_id]
    if len(selected) != 1:
        parser.error("candidate ID must identify one selected score.json clip")
    decision = run_from_selected_candidate(selected[0], job_dir=args.job_dir,
                                           output_dir=args.output_dir)
    print(json.dumps(decision.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
