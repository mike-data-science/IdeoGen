import sqlite3

import pytest

from backend import video_intelligence_api as api
from backend.analyzer_views import source_video_dna
from ideogen_pipeline import analysis_runs, config
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.video_intelligence.intelligence import dna_summary
from pipeline.tests.test_video_intelligence_analyze_handoff_v1 import source, linked_job, complete


def save_run(job, media):
    complete(job, media)
    run = analysis_runs.create_analysis_run(job)
    dna = source_video_dna(queue.get_job(job.id), run)
    return analysis_runs.complete_analysis_run(job, run["analysis_run_id"], dna)


def get(browser, identity):
    response = browser.get(f"/api/video-intelligence/library/{identity}/intelligence")
    assert response.status_code == 200
    return response.json()


def test_summary_from_real_contract_and_long_form_run(source):
    browser, identity, media = source
    job = linked_job(media, identity)
    saved = save_run(job, media)
    result = get(browser, identity)
    assert result["summary_origin"] == "persisted_dna" and result["summary"]
    assert result["runs"][0]["duration_s"] == 245
    assert result["status"]["dna_run_id"] == saved["analysis_run_id"]
    assert not result["retry_supported"]  # Missing optional coverage does not force completed stages to rerun.
    assert "video_dna" not in result
    assert all(item["value"] == "Unknown" for group in result["summary"] for item in group["items"]
               if item["evidence_class"] == "unknown")


def test_no_dna_but_cached_evidence_is_honest(source):
    browser, identity, media = source
    complete(linked_job(media, identity), media)
    result = get(browser, identity)
    assert result["summary_origin"] == "cached_evidence" and result["summary"]
    assert result["status"]["dna_run"] is None and result["runs"] == []


def test_latest_failure_previous_success_and_safe_stage_summary(source):
    browser, identity, media = source
    job = linked_job(media, identity)
    first = save_run(job, media)
    failed = analysis_runs.create_analysis_run(job)
    analysis_runs.fail_analysis_run(failed["analysis_run_id"], "secret technical subprocess output")
    queue.set_job_status(job.id, "failed")
    with sqlite3.connect(config.db_path()) as conn:
        conn.execute("UPDATE stage_runs SET status='failed' WHERE job_id=? AND stage='source_analysis'", (job.id,))
    result = get(browser, identity)
    assert result["status"]["analysis_state"] == "failed" and result["retry_supported"]
    assert result["status"]["dna_run_id"] == first["analysis_run_id"]
    assert result["status"]["has_usable_previous_analysis"]
    assert result["runs"][0]["failure"]["stage"] == "source_analysis"
    assert "secret" not in str(result)
    assert result["runs"][1]["stage_states"] == []  # Do not ascribe mutable failure to old snapshot.


def test_retry_uses_normal_runner_new_run_preserves_previous_snapshot(source, monkeypatch):
    browser, identity, media = source
    job = linked_job(media, identity)
    first = save_run(job, media)
    original = (job.dir / first["artifact_path"]).read_bytes()
    failed = analysis_runs.create_analysis_run(job)
    analysis_runs.fail_analysis_run(failed["analysis_run_id"], "fixture")
    queue.set_job_status(job.id, "failed")
    calls = []
    def run(job, stages, progress):
        calls.append([stage.name for stage in stages])
        complete(job, media)
    monkeypatch.setattr(queue, "run_stages", run)
    response = browser.post(f"/api/video-intelligence/library/{identity}/retry")
    assert response.status_code == 202
    runs = analysis_runs.list_analysis_runs(job.id)
    assert len(runs) == 3 and runs[0]["status"] == "completed"
    assert runs[0]["analysis_run_id"] != first["analysis_run_id"]
    assert (job.dir / first["artifact_path"]).read_bytes() == original
    assert len(queue.list_jobs()) == 1 and len(calls) == 1
    assert not set(calls[0]) & {"candidates", "score", "render", "camera"}
    assert not (job.dir / "score.json").exists() and not list(job.dir.glob("*.mp4"))


def test_retry_blocked_active_and_completed(source):
    browser, identity, media = source
    job = linked_job(media, identity)
    queue.set_job_status(job.id, "running")
    run = analysis_runs.create_analysis_run(job)
    api._analysis_active[job.id] = {"stage": "asr", "progress": .4}
    projection = get(browser, identity)
    assert projection["status"]["current_run"]["analysis_run_id"] == run["analysis_run_id"]
    assert browser.post(f"/api/video-intelligence/library/{identity}/retry").status_code == 409
    api._analysis_active.clear()
    complete(job, media)
    analysis_runs.mark_analysis_run_unavailable(run["analysis_run_id"], "fixture")
    assert browser.post(f"/api/video-intelligence/library/{identity}/retry").status_code == 409


def test_partial_missing_required_output_can_retry(source, monkeypatch):
    browser, identity, media = source
    job = linked_job(media, identity)
    complete(job, media)
    (job.dir / "source_analysis.json").unlink()
    assert get(browser, identity)["retry_supported"]
    monkeypatch.setattr(api, "_run_library_analysis", lambda _: None)
    assert browser.post(f"/api/video-intelligence/library/{identity}/retry").status_code == 202
    assert get(browser, identity)["status"]["analysis_state"] == "queued"
    assert browser.post(f"/api/video-intelligence/library/{identity}/retry").status_code == 409


def test_history_order_is_canonical(source):
    browser, identity, media = source
    job = linked_job(media, identity)
    save_run(job, media); save_run(job, media)
    with sqlite3.connect(config.db_path()) as conn:
        conn.execute("UPDATE analysis_runs SET created_at=100 WHERE job_id=?", (job.id,))
    result = get(browser, identity)
    assert [run["analysis_run_id"] for run in result["runs"]] == sorted(
        [run["analysis_run_id"] for run in result["runs"]], reverse=True)
    assert result["status"]["latest_run"]["analysis_run_id"] == result["runs"][0]["analysis_run_id"]


def test_summary_keeps_observed_inferred_human_generated_unknown_distinct():
    for source_type, state, expected in [("detector", "raw", "observed"), ("derived", "interpreted", "inferred"),
                                         ("human", "corrected", "human"), ("generated", "raw", "generated"),
                                         ("detector", "unavailable", "unknown")]:
        groups = dna_summary({"speech_story": {"hooks": {"source": source_type, "status": state,
                                                       "value": [1, 2], "confidence": .25}}})
        assert groups[0]["items"][0]["evidence_class"] == expected
        assert groups[0]["items"][0]["confidence"] == .25
    groups = dna_summary({"speech_story": {"hooks": {"source": "derived", "status": "interpreted",
                                                    "value": [{"text": "Original ASR wording."}]}}})
    assert groups[0]["items"][0]["value"] == "1 recorded items · Original ASR wording."
