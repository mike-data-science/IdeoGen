import json
import sqlite3

import pytest

from ideogen_pipeline import analysis_runs, config
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.video_dna import normalize_video_dna
from ideogen_pipeline.video_intelligence.run_status import project_status


@pytest.fixture
def job(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEOGEN_HOME", str(tmp_path / "home"))
    return queue.create_job("file", str(tmp_path / "fixture.mkv"), "{}", job_mode="research",
                            source_provenance={"video_intelligence_profile": "video_intelligence_analysis_v1"})


def status(job, evidence=None, active=None):
    return project_status("fixture-identity", [job.id], config.db_path(), config.jobs_dir(),
                          evidence or dict.fromkeys(("transcript", "story", "visual", "audio"), "missing"),
                          active or {}, True)


def successful(job, duration=2979.021):
    run = analysis_runs.create_analysis_run(job)
    dna = normalize_video_dna(source={"duration_sec": duration}, transcript={}, speakers={}, scenes={},
                              source_analysis={}, audio={}, performance={}, provenance={}, corrections=[], analysis_run=run)
    result = analysis_runs.complete_analysis_run(job, run["analysis_run_id"], dna)
    queue.set_job_status(job.id, "done")
    return result


def test_never_analyzed(job):
    result = project_status("fixture-identity", [], config.db_path(), config.jobs_dir(),
                            dict.fromkeys(("transcript", "story", "visual", "audio"), "missing"), {}, True)
    assert result["analysis_state"] == "never_analyzed" and result["latest_run"] is None
    assert result["can_analyze"] and not result["has_usable_previous_analysis"]


@pytest.mark.parametrize("state", ["queued", "running"])
def test_active_execution(job, state):
    queue.set_job_status(job.id, "pending" if state == "queued" else state)
    run = analysis_runs.create_analysis_run(job)
    result = status(job, active={job.id: {"stage": "asr", "progress": .3}})
    assert result["analysis_state"] == state and result["current_run"]["analysis_run_id"] == run["analysis_run_id"]
    assert result["current_stage"] == "asr" and not result["can_retry"]


@pytest.mark.parametrize("duration", [42, 2979.021])
def test_success_and_dna_owner_duration_independent(job, duration):
    run = successful(job, duration)
    result = status(job, dict.fromkeys(("transcript", "story", "visual", "audio"), "available"))
    assert result["analysis_state"] == "complete"
    assert result["latest_successful_run"]["analysis_run_id"] == run["analysis_run_id"]
    assert result["dna_run_id"] == run["analysis_run_id"] and result["dna_schema_version"] == 2
    assert result["dna_created_at"] and result["current_run"] is None


def test_success_then_failure_keeps_previous_dna(job):
    first = successful(job)
    second = analysis_runs.create_analysis_run(job)
    analysis_runs.fail_analysis_run(second["analysis_run_id"], "fixture")
    queue.set_job_status(job.id, "failed")
    result = status(job)
    assert result["analysis_state"] == "failed" and result["latest_run"]["analysis_run_id"] == second["analysis_run_id"]
    assert result["latest_successful_run"]["analysis_run_id"] == first["analysis_run_id"]
    assert result["dna_run_id"] == first["analysis_run_id"] and result["has_usable_previous_analysis"]
    assert result["can_retry"]


def test_partial_and_historical_missing_dna(job):
    queue.set_job_status(job.id, "done")
    evidence = {"transcript": "available", "story": "missing", "visual": "unknown", "audio": "missing"}
    result = status(job, evidence)
    assert result["analysis_state"] == "partial" and result["evidence_availability"]["dna"] == "missing"
    evidence = dict.fromkeys(evidence, "available")
    result = status(job, evidence)
    assert result["analysis_state"] == "complete" and result["latest_run"] is None and result["dna_run"] is None


def test_interrupted_run(job):
    queue.set_job_status(job.id, "running")
    run = analysis_runs.create_analysis_run(job)
    result = status(job)
    assert result["analysis_state"] == "interrupted" and result["current_run"] is None
    assert result["latest_run"]["analysis_run_id"] == run["analysis_run_id"] and result["can_retry"]
    assert analysis_runs.get_analysis_run(run["analysis_run_id"])["status"] == "running"


def test_latest_success_can_differ_from_readable_dna_owner(job):
    first = successful(job)
    second = successful(job)
    (job.dir / second["artifact_path"]).write_text("broken")
    result = status(job)
    assert result["latest_successful_run"]["analysis_run_id"] == second["analysis_run_id"]
    assert result["dna_run_id"] == first["analysis_run_id"]
    assert result["evidence_availability"]["dna"] == "available"


def test_ordering_ties_use_run_id_not_filesystem(job):
    first, second = successful(job), successful(job)
    with sqlite3.connect(config.db_path()) as conn:
        conn.execute("UPDATE analysis_runs SET created_at=100 WHERE job_id=?", (job.id,))
    result = status(job)
    assert result["latest_run"]["analysis_run_id"] == max(first["analysis_run_id"], second["analysis_run_id"])


def test_bad_dna_is_unknown_not_available(job):
    run = successful(job)
    path = job.dir / run["artifact_path"]
    envelope = json.loads(path.read_text()); envelope["analysis_run_id"] = "wrong-run"
    path.write_text(json.dumps(envelope))
    assert status(job)["evidence_availability"]["dna"] == "unknown"


def test_failed_optional_stage_does_not_mark_other_missing_evidence_failed(job):
    queue.set_job_status(job.id, "failed")
    with sqlite3.connect(config.db_path()) as conn:
        conn.execute("INSERT INTO stage_runs(job_id,stage,status,schema_version,started_at) VALUES (?, 'events', 'failed',1,100)", (job.id,))
    result = status(job)
    assert result["evidence_availability"]["audio"] == "failed"
    assert result["evidence_availability"]["story"] == "missing"
