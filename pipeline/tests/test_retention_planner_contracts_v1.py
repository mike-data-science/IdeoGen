"""Focused contract checks against the frozen planner experiment artifacts."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from ideogen_pipeline.retention_planner.adapters import (
    planner_decision_from_artifact,
    planner_input_from_safety_plan,
    planner_plan_from_safety_plan,
    planner_variant_from_context,
    planner_variant_from_opening,
    render_route_from_artifact,
)
from ideogen_pipeline.retention_planner.contracts import (
    PlannerDecision, PlannerInput, PlannerPlan, PlannerVariant, RenderRoute,
)


ROOT = Path(__file__).resolve().parents[2] / "gold/retention_planner_v1"


def _paths(story):
    paths = (ROOT / f"{story}_plan_safety_v1.json",
             ROOT / "context_minimality" / f"{story}_context_minimality_v1.json",
             ROOT / "variant_decisions" / f"{story}_variant_decision_v1.json")
    if not all(path.exists() for path in paths):
        pytest.skip("local frozen planner artifacts are unavailable")
    asr_path = Path(json.loads(paths[0].read_text())["generation_inputs"]["source_asr"])
    if not asr_path.exists():
        pytest.skip("local source ASR cache is unavailable")
    return paths


def _sample_records():
    source = PlannerInput("planner_input_v1", "source", "source.mp4", "asr.json", "story", [1, 4], [], {})
    plan = PlannerPlan("planner_plan_v1", "source:story:compressed", "source", "story", [1, 4], [[1, 3]],
                       [], [], {role: [] for role in ("hook", "context", "proof_example", "payoff", "ending")},
                       2, {"status": "safe"}, {})
    variant = PlannerVariant("planner_variant_v1", "source:story:compressed:safe_full", "safe_full",
                             plan.plan_id, [[1, 3]], [], [], 2, "safe", [], {})
    decision = PlannerDecision("planner_decision_v1", "story:decision_v1", "story", variant.variant_id,
                               "plan.json", "plan-hash", "safe", variant.variant_id, "plan.json", "plan-hash",
                               "primary_review_candidate", "Saved source-only decision", [], {"safe_full": "plan-hash"}, {})
    route = RenderRoute("render_route_v1", "story:safe_full:route_v1", "decision.json", "decision-hash",
                        variant.variant_id, "plan.json", "plan-hash", variant.variant_id, "plan.json", "plan-hash",
                        {"gate_decision": "safe"}, "timeline.json", "render.mp4", "validation.json", "rendered", {})
    return source, plan, variant, decision, route


def test_planner_input_valid_and_invalid():
    valid = _sample_records()[0]
    assert valid.source_id == "source" and valid.source_media_path == "source.mp4"
    with pytest.raises(ValueError, match="planner_input_v1"):
        replace(valid, schema_version="future_version")
    with pytest.raises(ValueError, match="source_media_path"):
        replace(valid, source_media_path="")
    with pytest.raises(ValueError, match="Gold/manual"):
        replace(valid, provenance={"manual_short_data": {"words": []}})


def test_planner_plan_span_validation():
    valid = _sample_records()[1]
    assert valid.source_story_range == [1, 4]
    with pytest.raises(ValueError, match="ordered and nonoverlapping"):
        replace(valid, retained_source_spans=[[2, 3], [1, 2]])
    with pytest.raises(ValueError, match="invalid source timestamps"):
        replace(valid, retained_source_spans=[[-1, 1]])
    with pytest.raises(ValueError, match="disagrees"):
        replace(valid, planned_duration_s=valid.planned_duration_s + 1)


def test_variant_known_types():
    valid = _sample_records()[2]
    assert valid.safety_status == "safe"
    with pytest.raises(ValueError, match="variant_type"):
        replace(valid, variant_type="viral_cut")


def test_decision_requires_selected_variant():
    valid = _sample_records()[3]
    assert valid.selected_variant_id.endswith(":safe_full")
    with pytest.raises(ValueError, match="selected_variant_id"):
        replace(valid, selected_variant_id="")
    with pytest.raises(ValueError, match="review_status"):
        replace(valid, review_status="winner")


def test_render_route_preserves_fallback():
    route = _sample_records()[4]
    assert route.fallback_variant_id.endswith(":safe_full")
    assert route.fallback_plan_path == "plan.json"
    assert route.pre_render_safety["gate_decision"] == "safe"
    with pytest.raises(ValueError, match="fallback metadata"):
        replace(route, fallback_plan_hash=None)


def test_deterministic_round_trip_all_contracts():
    records = _sample_records()
    for item in records:
        serialized = json.loads(json.dumps(item.to_dict(), sort_keys=True))
        restored = type(item).from_dict(serialized)
        assert restored.to_dict() == serialized
        assert json.dumps(restored.to_dict(), sort_keys=True) == json.dumps(serialized, sort_keys=True)


@pytest.mark.parametrize("story,source,selected", [
    ("lacy", "Lacyv1", "minimal_context"),
    ("boxer", "Boxerv1", "alternate_opening"),
    ("anton", "Antonv1", "safe_full"),
])
def test_frozen_story_adapters_preserve_identity_spans_duration_and_decision(story, source, selected):
    safety_path, context_path, decision_path = _paths(story)
    source_input = planner_input_from_safety_plan(safety_path)
    plan = planner_plan_from_safety_plan(safety_path)
    variant = planner_variant_from_context(context_path, "safe_full")
    decision = planner_decision_from_artifact(decision_path)
    raw_plan = next(item for item in json.loads(safety_path.read_text())["plans"]
                    if item["variant"] == "compressed")
    assert (source_input.source_id, plan.source_id, plan.story_id) == (source, source, story)
    assert plan.retained_source_spans == [item["source_s"] for item in raw_plan["retained_passages"]]
    assert plan.planned_duration_s == raw_plan["estimated_final_duration_s"]
    assert variant.retained_source_spans == plan.retained_source_spans
    assert decision.selected_variant_id.endswith(f":{selected}")
    assert decision.selected_safety_status == "safe"
    assert decision.fallback_variant_id.endswith(":safe_full")
    assert decision.fallback_plan_hash
    if selected == "minimal_context":
        selected_variant = planner_variant_from_context(context_path, selected)
    elif selected == "alternate_opening":
        selected_variant = planner_variant_from_opening(ROOT / f"{story}_plan_opening_alt_v1.json", safety_path)
    else:
        selected_variant = variant
    frozen_record = next(item for item in json.loads(decision_path.read_text())["variants"]
                         if item["variant"] == selected)
    assert selected_variant.variant_id == decision.selected_variant_id
    assert selected_variant.retained_source_spans == frozen_record["spans"]
    assert selected_variant.planned_duration_s == frozen_record["duration_s"]
    # Legacy safety artifacts lack an aggregate status; canonicalization keeps
    # that absence visible while retaining the saved opening/cut decisions.
    assert plan.safety["status"] == "unreported"
    assert plan.safety["current_opening_decision"] == "safe"


def test_lacy_and_boxer_opening_statuses_are_preserved():
    lacy_safety, _, _ = _paths("lacy")
    boxer_safety, _, _ = _paths("boxer")
    lacy = planner_variant_from_opening(ROOT / "lacy_plan_opening_alt_v1.json", lacy_safety)
    boxer = planner_variant_from_opening(ROOT / "boxer_plan_opening_alt_v1.json", boxer_safety)
    assert lacy.safety_status == "variant_only"
    assert boxer.safety_status == "safe"
    for story, expected in (("lacy", "minimal_context"), ("boxer", "alternate_opening")):
        route_path = ROOT / "routed_renders" / f"{story}_primary_v1.route.json"
        if not route_path.exists():
            pytest.skip("local routed render metadata is unavailable")
        route = render_route_from_artifact(route_path)
        assert route.selected_variant_id.endswith(f":{expected}")
        assert route.fallback_variant_id.endswith(":safe_full")
