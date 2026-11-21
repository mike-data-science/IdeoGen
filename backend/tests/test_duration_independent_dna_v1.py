import json

import pytest

from backend.analyzer_views import analyzer_detail, analyzer_summary, source_video_dna
from ideogen_pipeline import analysis_runs, config
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.video_dna import TOP_LEVEL_SECTIONS
from ideogen_pipeline.video_intelligence.identity_index import build_index, collect_evidence
from ideogen_pipeline.video_intelligence.library import build_library


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEOGEN_HOME", str(tmp_path / "home"))


def analyzed_source(duration):
    job = queue.create_job("url", "https://www.youtube.com/watch?v=fixture",
                           json.dumps(config.Settings().to_json()), job_mode="research")
    for name, data in {
        "ingest": {"probe": {"duration_sec": duration}},
        "asr": {"segments": [{"start": 1, "end": 2, "text": "Unchanged words"}]},
        "diarize": {"speakers": 1, "segments": []},
        "source_analysis": {"story_semantics": {"units": []}},
    }.items():
        queue.write_checkpoint(job, name, 1, data)
    queue.set_job_status(job.id, "done")
    return queue.get_job(job.id)


@pytest.mark.parametrize("duration", [42, 2979.021])
def test_cached_source_persists_same_contract_and_library_resolves_run(duration, tmp_path):
    job = analyzed_source(duration)
    run = analysis_runs.create_analysis_run(job)
    dna = source_video_dna(job, run)
    assert tuple(dna) == TOP_LEVEL_SECTIONS
    assert dna["source"]["duration_sec"] == duration
    assert dna["provenance"]["analysis_run_id"] == run["analysis_run_id"]
    completed = analysis_runs.complete_analysis_run(job, run["analysis_run_id"], dna)
    assert completed["schema_version"] == 2 and completed["analyzer_version"] == "2.3.0"
    assert analysis_runs.read_video_dna(job, completed) == dna
    assert (analyzer_summary(job) is not None) == (duration <= 180)
    assert (analyzer_detail(job) is not None) == (duration <= 180)
    records = collect_evidence(registry_root=tmp_path / "registry", jobs_db=config.db_path(),
                               jobs_root=config.jobs_dir())
    items = build_library(index=build_index(records), registry_root=tmp_path / "registry",
                          jobs_db=config.db_path(), jobs_root=config.jobs_dir())
    assert len(items) == 1 and items[0].analyzer_job_ids == [job.id]
    assert items[0].latest_analysis_run["analysis_run_id"] == run["analysis_run_id"]
    assert items[0].latest_analysis_run["artifact_path"] == completed["artifact_path"]
    assert items[0].legacy_analyzer_hidden == (duration > 180)
    assert not (job.dir / "score.json").exists() and not (job.dir / "render.json").exists()


def test_repeat_is_idempotent_and_conflicting_snapshot_cannot_replace_it():
    job = analyzed_source(300)
    run = analysis_runs.create_analysis_run(job)
    dna = source_video_dna(job, run)
    completed = analysis_runs.complete_analysis_run(job, run["analysis_run_id"], dna)
    path = job.dir / completed["artifact_path"]
    before = path.read_bytes(), path.stat().st_mtime_ns
    assert analysis_runs.complete_analysis_run(job, run["analysis_run_id"], dna) == completed
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert len(analysis_runs.list_analysis_runs(job.id)) == 1
    changed = json.loads(json.dumps(dna))
    changed["source"]["title"] = "different"
    with pytest.raises(FileExistsError):
        analysis_runs.complete_analysis_run(job, run["analysis_run_id"], changed)
    assert path.read_bytes() == before[0]


def test_new_run_uses_current_evidence_and_later_failure_preserves_older_success():
    job = analyzed_source(300)
    first = analysis_runs.create_analysis_run(job)
    first_dna = source_video_dna(job, first)
    completed = analysis_runs.complete_analysis_run(job, first["analysis_run_id"], first_dna)
    original = (job.dir / completed["artifact_path"]).read_bytes()
    queue.write_checkpoint(job, "asr", 1, {"segments": [{"start": 3, "end": 4, "text": "New words"}]})
    second = analysis_runs.create_analysis_run(job)
    second_dna = source_video_dna(job, second)
    assert second_dna["provenance"]["analysis_run_id"] == second["analysis_run_id"]
    assert second_dna["speech_story"]["transcript"] != first_dna["speech_story"]["transcript"]
    queue.set_job_status(job.id, "failed", "required stage failed")
    assert source_video_dna(queue.get_job(job.id), second) is None
    analysis_runs.fail_analysis_run(second["analysis_run_id"], "required stage failed")
    assert analysis_runs.get_analysis_run(second["analysis_run_id"])["status"] == "failed"
    assert analysis_runs.read_video_dna(job, completed) == first_dna
    assert (job.dir / completed["artifact_path"]).read_bytes() == original
    with pytest.raises(ValueError):
        analysis_runs.complete_analysis_run(job, second["analysis_run_id"], second_dna)


def test_missing_evidence_remains_unavailable_not_complete_by_duration():
    job = analyzed_source(300)
    run = analysis_runs.create_analysis_run(job)
    dna = source_video_dna(job, run)
    assert dna["visual"]["status"] == "unavailable"
    assert dna["uncertainty"]["capabilities"]["music_segmentation"]["status"] == "unavailable"
    (job.dir / "source_analysis.json").unlink()
    assert source_video_dna(job, run) is None


def test_legacy_runner_persists_long_source_without_presentation_gate(monkeypatch):
    from backend import server
    job = analyzed_source(300)
    monkeypatch.setattr(server, "_broadcast_sync", lambda _: None)
    monkeypatch.setattr(queue, "run_stages", lambda *_: {})
    server._run_pipeline_thread(job, stages_to_run=[object()])
    run = analysis_runs.latest_analysis_run(job.id)
    assert run["status"] == "completed"
    assert analysis_runs.read_video_dna(job, run)["source"]["duration_sec"] == 300


@pytest.mark.parametrize("failure", ["missing_output", "stage_exception"])
def test_library_runner_records_failed_required_analysis_without_dna(monkeypatch, failure):
    from backend import video_intelligence_api as api
    job = analyzed_source(300)
    (job.dir / "source_analysis.json").unlink()

    def run(*_):
        if failure == "stage_exception":
            raise RuntimeError("fixture stage failure")

    monkeypatch.setattr(queue, "run_stages", run)
    api._run_library_analysis(job.id)
    record = analysis_runs.latest_analysis_run(job.id)
    assert record["status"] == "failed" and record["artifact_path"] is None
    assert queue.get_job(job.id).status == "failed"
    assert not list(job.dir.glob("analysis_runs/*.json"))
