"""Opt-in ScoreStage sidecar checks using the repository's Selection v2 shape."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ideogen_pipeline.retention_planner.contracts import PlannerDecision
from ideogen_pipeline.retention_planner.sidecar import run_sidecar
from test_selected_candidate_input_adapter_v1 import selected_job


def _run(selected_job, output):
    job_dir, candidate = selected_job
    return run_sidecar(job_dir=job_dir, candidate_id=candidate["candidate_id"],
                       output_dir=output)


def test_valid_selected_job_writes_canonical_decision_and_manifest(selected_job, tmp_path):
    output = tmp_path / "planner"
    decision = _run(selected_job, output)
    assert isinstance(decision, PlannerDecision)
    assert decision.selected_safety_status == "safe"
    assert decision.selected_variant_id.endswith(":safe_full")
    assert decision.fallback_variant_id.endswith(":safe_full")
    assert PlannerDecision.from_dict(json.loads((output / "decision.json").read_text())) == decision
    for path in ("planner_input.json", "base_plan.json", "variants/safe_full.json",
                 "safety/safe_full.json", "decision.json", "run_manifest.json"):
        assert (output / path).is_file()
    manifest = json.loads((output / "run_manifest.json").read_text())
    sidecar = manifest["sidecar"]
    assert sidecar["status"] == "completed"
    assert sidecar["selected_candidate_id"] == selected_job[1]["candidate_id"]
    assert sidecar["candidate_index"] == 0
    assert sidecar["score_artifact_sha256"]
    assert sidecar["orchestrator_version"] == manifest["orchestrator_version"]


def test_cli_smoke_uses_explicit_candidate_id(selected_job, tmp_path):
    job_dir, candidate = selected_job
    output = tmp_path / "cli-planner"
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    result = subprocess.run(
        [sys.executable, "-m", "ideogen_pipeline.retention_planner.sidecar",
         "--job-dir", str(job_dir), "--candidate-id", candidate["candidate_id"],
         "--output-dir", str(output)], env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert PlannerDecision.from_dict(json.loads(result.stdout)).story_id == candidate["story_id"]
    assert (output / "run_manifest.json").is_file()


def test_candidate_id_not_selected_fails_without_output(selected_job, tmp_path):
    with pytest.raises(ValueError, match="one selected"):
        run_sidecar(job_dir=selected_job[0], candidate_id="not-selected",
                    output_dir=tmp_path / "run")
    assert not (tmp_path / "run").exists()


def test_missing_score_fails_without_output(selected_job, tmp_path):
    job_dir, candidate = selected_job
    (job_dir / "score.json").unlink()
    with pytest.raises(FileNotFoundError, match="score.json"):
        run_sidecar(job_dir=job_dir, candidate_id=candidate["candidate_id"],
                    output_dir=tmp_path / "run")
    assert not (tmp_path / "run").exists()


def test_missing_diarize_fails_without_regeneration(selected_job, tmp_path):
    job_dir, candidate = selected_job
    (job_dir / "diarize.json").unlink()
    with pytest.raises(FileNotFoundError, match="diarize.json"):
        run_sidecar(job_dir=job_dir, candidate_id=candidate["candidate_id"],
                    output_dir=tmp_path / "run")
    assert not (tmp_path / "run").exists()


def test_existing_output_is_never_overwritten(selected_job, tmp_path):
    output = tmp_path / "run"
    _run(selected_job, output)
    before = (output / "decision.json").read_bytes()
    with pytest.raises(FileExistsError, match="already exists"):
        _run(selected_job, output)
    assert (output / "decision.json").read_bytes() == before


def test_normal_cli_import_does_not_import_experimental_guards():
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    result = subprocess.run(
        [sys.executable, "-c", "import sys; import ideogen_pipeline.cli; "
         "assert 'planner_safety_pass_v1' not in sys.modules; "
         "assert 'context_minimality_v1' not in sys.modules"],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_sidecar_uses_packaged_guard_modules():
    from ideogen_pipeline.retention_planner import orchestrator

    package_dir = Path(orchestrator.__file__).parent
    for module in (orchestrator.safety_module, orchestrator.context_module,
                   orchestrator.decision_module, orchestrator.opening_module):
        assert Path(module.__file__).parent == package_dir


def test_runtime_artifacts_have_no_gold_or_manual_data(selected_job, tmp_path):
    output = tmp_path / "run"
    _run(selected_job, output)
    for artifact in output.rglob("*.json"):
        text = artifact.read_text().lower()
        assert "/gold/" not in text
        assert "manual_short" not in text
        assert "gold_evaluation" not in text


def test_gold_job_path_rejected(selected_job, tmp_path):
    job_dir, candidate = selected_job
    gold_job = tmp_path / "gold" / "job"
    gold_job.mkdir(parents=True)
    with pytest.raises(ValueError, match="Gold/manual"):
        run_sidecar(job_dir=gold_job, candidate_id=candidate["candidate_id"],
                    output_dir=tmp_path / "run")
