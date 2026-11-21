"""Focused source-only orchestration checks; no media or Gold fixtures."""

import json

import pytest

from ideogen_pipeline.retention_planner.contracts import PlannerDecision
from ideogen_pipeline.retention_planner.input_adapter import planner_input_from_job_candidate
from ideogen_pipeline.retention_planner.orchestrator import (
    run_experimental_planner, run_from_selected_candidate,
)
from test_selected_candidate_input_adapter_v1 import selected_job


def test_selected_candidate_to_canonical_decision(selected_job, tmp_path):
    job_dir, candidate = selected_job
    output = tmp_path / "planner-run"
    decision = run_from_selected_candidate(candidate, job_dir=job_dir, output_dir=output)
    assert isinstance(decision, PlannerDecision)
    assert decision.story_id == candidate["story_id"]
    assert decision.selected_variant_id.endswith(":safe_full")
    assert decision.selected_safety_status == "safe"
    assert decision.fallback_variant_id.endswith(":safe_full")
    assert PlannerDecision.from_dict(json.loads((output / "decision.json").read_text())) == decision
    assert (output / "base_plan.json").exists()
    assert (output / "safety" / "safe_full.json").exists()


def test_no_supported_alternative_yields_safe_full_only(selected_job, tmp_path):
    job_dir, candidate = selected_job
    output = tmp_path / "run"
    run_from_selected_candidate(candidate, job_dir=job_dir, output_dir=output)
    manifest = json.loads((output / "run_manifest.json").read_text())
    assert manifest["variants_produced"] == ["safe_full"]
    assert any("alternate_opening" in item for item in manifest["stages_skipped"])
    assert any("minimal_context" in item for item in manifest["stages_skipped"])


def test_missing_semantic_units_uses_conservative_full_span(selected_job, tmp_path):
    job_dir, candidate = selected_job
    doc = planner_input_from_job_candidate(candidate, job_dir).to_dict()
    doc["semantic_unit_refs"] = []
    doc["provenance"].pop("source_analysis_ref")
    output = tmp_path / "run"
    run_experimental_planner(type(planner_input_from_job_candidate(candidate, job_dir)).from_dict(doc),
                             output_dir=output)
    base = json.loads((output / "base_plan.json").read_text())
    assert base["retained_source_spans"] == [doc["story_source_range"]]
    assert all(not passages for passages in base["story_roles"].values())
    assert json.loads((output / "run_manifest.json").read_text())["variants_produced"] == ["safe_full"]


def test_optional_context_reference_before_window_does_not_expand_plan(selected_job, tmp_path):
    job_dir, candidate = selected_job
    analysis_path = job_dir / "source_analysis.json"
    analysis = json.loads(analysis_path.read_text())
    analysis["data"]["story_semantics"]["semantic_units"].append({
        "semantic_unit_id": "earlier-optional", "start_ms": 0, "end_ms": 1000,
        "primary_story_role": "context"})
    analysis_path.write_text(json.dumps(analysis))
    original = planner_input_from_job_candidate(candidate, job_dir)
    doc = original.to_dict()
    doc["semantic_unit_refs"].append("earlier-optional")
    doc["provenance"]["candidate_role_refs"]["optional_context_unit_ids"].append("earlier-optional")
    output = tmp_path / "run"
    run_experimental_planner(type(original).from_dict(doc), output_dir=output)
    base = json.loads((output / "base_plan.json").read_text())
    assert base["source_story_range"] == original.story_source_range
    assert base["retained_source_spans"] == [original.story_source_range]


def test_missing_required_asr_fails_before_planning(selected_job, tmp_path):
    job_dir, candidate = selected_job
    planner_input = planner_input_from_job_candidate(candidate, job_dir)
    (job_dir / "diarize.json").unlink()
    with pytest.raises(FileNotFoundError, match="source ASR"):
        run_experimental_planner(planner_input, output_dir=tmp_path / "run")
    assert not (tmp_path / "run").exists()


def test_gold_and_manual_inputs_rejected(selected_job, tmp_path):
    job_dir, candidate = selected_job
    planner_input = planner_input_from_job_candidate(candidate, job_dir)
    doc = planner_input.to_dict()
    doc["provenance"]["human_correction"] = "manual_short_01"
    with pytest.raises(ValueError, match="Gold/manual"):
        run_experimental_planner(type(planner_input).from_dict(doc), output_dir=tmp_path / "run")


def test_manifest_and_artifacts_are_stable_at_same_path(selected_job, tmp_path):
    job_dir, candidate = selected_job
    planner_input = planner_input_from_job_candidate(candidate, job_dir)
    output = tmp_path / "run"
    run_experimental_planner(planner_input, output_dir=output)
    first = {str(path.relative_to(output)): path.read_bytes()
             for path in output.rglob("*.json")}
    for path in sorted(output.rglob("*"), reverse=True):
        if path.is_file():
            path.unlink()
        elif path.is_dir():
            path.rmdir()
    run_experimental_planner(planner_input, output_dir=output)
    second = {str(path.relative_to(output)): path.read_bytes()
              for path in output.rglob("*.json")}
    assert first == second


def test_no_gold_or_manual_data_leaks_into_artifacts(selected_job, tmp_path):
    job_dir, candidate = selected_job
    output = tmp_path / "run"
    run_from_selected_candidate(candidate, job_dir=job_dir, output_dir=output)
    for artifact in output.rglob("*.json"):
        text = artifact.read_text().lower()
        assert "/gold/" not in text
        assert "manual_short" not in text
        assert "gold_evaluation" not in text


def test_unselected_candidate_is_rejected(selected_job, tmp_path):
    job_dir, candidate = selected_job
    with pytest.raises(ValueError, match="absent from selected score clips"):
        run_from_selected_candidate({**candidate, "candidate_id": "unselected"},
                                    job_dir=job_dir, output_dir=tmp_path / "run")


def test_unsafe_base_is_not_promoted_to_primary(selected_job, tmp_path):
    job_dir, candidate = selected_job
    asr_path = job_dir / "diarize.json"
    asr = json.loads(asr_path.read_text())
    asr["data"]["segments"] = [
        {"start": 2.0, "end": 4.0, "words": [
            {"word": "They", "start": 2.0, "end": 2.3},
            {"word": "said", "start": 2.4, "end": 2.7},
            {"word": "something.", "start": 2.8, "end": 3.4}]},
        {"start": 4.2, "end": 13.0, "words": [
            {"word": "The", "start": 4.2, "end": 4.4},
            {"word": "result", "start": 4.5, "end": 4.9},
            {"word": "resolved.", "start": 9.2, "end": 9.8}]},
    ]
    asr_path.write_text(json.dumps(asr))
    output = tmp_path / "run"
    with pytest.raises(ValueError, match="no single safe primary"):
        run_from_selected_candidate(candidate, job_dir=job_dir, output_dir=output)
    manifest = json.loads((output / "run_manifest.json").read_text())
    assert "safe_full safety: reject" in manifest["errors_or_abstentions"]
    assert not (output / "decision.json").exists()


def test_causal_alternate_is_excluded_from_primary(selected_job, tmp_path):
    job_dir, candidate = selected_job
    asr_path = job_dir / "diarize.json"
    asr = json.loads(asr_path.read_text())
    asr["data"]["segments"] = [
        {"start": 2.0, "end": 4.0, "words": [
            {"word": "I", "start": 2.0, "end": 2.2},
            {"word": "was", "start": 2.3, "end": 2.5},
            {"word": "doing", "start": 2.6, "end": 2.8},
            {"word": "a", "start": 2.9, "end": 3.0},
            {"word": "subathon.", "start": 3.1, "end": 3.6}]},
        {"start": 4.2, "end": 9.0, "words": [
            {"word": "Someone", "start": 4.2, "end": 4.6},
            {"word": "came", "start": 4.7, "end": 5.0},
            {"word": "in", "start": 5.1, "end": 5.2},
            {"word": "my", "start": 5.3, "end": 5.5},
            {"word": "chat", "start": 5.6, "end": 5.9},
            {"word": "and", "start": 6.0, "end": 6.2},
            {"word": "offered", "start": 6.3, "end": 6.7},
            {"word": "money.", "start": 6.8, "end": 7.1}]},
        {"start": 9.2, "end": 13.0, "words": [
            {"word": "That", "start": 9.2, "end": 9.5},
            {"word": "ended", "start": 9.6, "end": 9.9},
            {"word": "it.", "start": 10.0, "end": 10.3}]},
    ]
    asr_path.write_text(json.dumps(asr))
    output = tmp_path / "run"
    decision = run_from_selected_candidate(candidate, job_dir=job_dir, output_dir=output)
    artifact = json.loads((output / "variant_decision.experiment.json").read_text())
    alternate = next(item for item in artifact["variants"] if item["variant"] == "alternate_opening")
    assert alternate["eligibility"]["status"] != "safe"
    assert decision.selected_variant_id.endswith(":safe_full")
