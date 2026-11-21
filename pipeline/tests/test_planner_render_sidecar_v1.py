"""PlannerDecision render routing with only the renderer boundary mocked."""

import hashlib
import json
from pathlib import Path

import pytest

from ideogen_pipeline.render import renderer
from ideogen_pipeline.retention_planner.contracts import PlannerDecision, RenderRoute
from ideogen_pipeline.retention_planner.render_sidecar import run_render_sidecar
from ideogen_pipeline.retention_planner.sidecar import run_sidecar
from test_selected_candidate_input_adapter_v1 import selected_job


@pytest.fixture
def planner_run(selected_job, tmp_path):
    job_dir, candidate = selected_job
    ingest_path = job_dir / "ingest.json"
    ingest = json.loads(ingest_path.read_text())
    ingest["data"]["probe"].update({"width": 640, "height": 360})
    ingest_path.write_text(json.dumps(ingest))
    plan_dir = tmp_path / "planner"
    decision = run_sidecar(job_dir=job_dir, candidate_id=candidate["candidate_id"],
                           output_dir=plan_dir)
    return job_dir, plan_dir / "decision.json", decision


@pytest.fixture
def mocked_renderer(monkeypatch):
    calls = []

    def render(timeline, path, ass_path, fonts_dir, timeout):
        calls.append({"timeline": timeline, "ass_path": ass_path})
        path.write_bytes(b"mock mp4 only; renderer boundary")

    def verify(path, expected_duration):
        return {"ok": True, "duration": expected_duration,
                "video_duration": expected_duration, "audio_duration": expected_duration,
                "av_sync_delta": 0.0, "width": 1080, "height": 1920}

    monkeypatch.setattr(renderer, "render_timeline", render)
    monkeypatch.setattr(renderer, "verify_output", verify)
    return calls


def _route(planner_run, output):
    job_dir, decision_path, _ = planner_run
    return run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                              output_dir=output)


def test_safe_decision_routes_to_timeline_and_renderer(planner_run, mocked_renderer, tmp_path):
    output = tmp_path / "render"
    route = _route(planner_run, output)
    assert isinstance(route, RenderRoute)
    assert route.status == "rendered"
    assert route.pre_render_safety["gate_decision"] == "safe"
    assert route.fallback_variant_id == planner_run[2].fallback_variant_id
    assert route.provenance["fallback_executed"] is False
    assert len(mocked_renderer) == 1
    for name in ("render.mp4", "edit_timeline.json", "render_validation.json", "render_route.json"):
        assert (output / name).is_file()
    timeline = json.loads((output / "edit_timeline.json").read_text())
    assert timeline["schema_version"] == "1.0"
    source_range = json.loads((planner_run[1].parent / "planner_input.json").read_text())["story_source_range"]
    assert timeline["edit_decisions"]["retained_ranges_ms"] == [[round(value * 1000) for value in source_range]]
    assert timeline["tracks"]["captions"][0]["words"]
    assert all(not timeline["tracks"][name] for name in ("broll", "music", "sfx", "headline"))
    assert RenderRoute.from_dict(json.loads((output / "render_route.json").read_text())) == route
    for artifact in output.glob("*.json"):
        assert "/gold/" not in artifact.read_text().lower()
        assert "manual_short" not in artifact.read_text().lower()


def test_noncontiguous_retained_spans_and_cut_reach_timeline(planner_run, mocked_renderer, tmp_path):
    job_dir, decision_path, _ = planner_run
    decision = json.loads(decision_path.read_text())
    plan_path = Path(decision["selected_plan_path"])
    doc = json.loads(plan_path.read_text())
    plan = doc["plans"][0]
    start, end = plan["retained_passages"][0]["source_s"]
    plan["retained_passages"] = [
        {"span_id": "keep_1", "source_order": 1, "source_s": [start, 5.0]},
        {"span_id": "keep_2", "source_order": 2, "source_s": [5.4, end]},
    ]
    plan["removal_candidates"] = [{"candidate_id": "cut_1", "source_s": [5.0, 5.4],
                                    "category": "optional_context", "cut_safety": "safe"}]
    plan["estimated_final_duration_s"] = round(5.0 - start + end - 5.4, 3)
    plan_path.write_text(json.dumps(doc))
    updated_hash = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    decision["selected_plan_hash"] = updated_hash
    decision["fallback_plan_hash"] = updated_hash
    decision["input_hashes"]["safe_full"] = updated_hash
    decision_path.write_text(json.dumps(decision))
    output = tmp_path / "render"
    route = run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                               output_dir=output)
    assert route.status == "rendered"
    timeline = json.loads((output / "edit_timeline.json").read_text())
    assert timeline["edit_decisions"]["retained_ranges_ms"] == [
        [round(start * 1000), 5000], [5400, round(end * 1000)]]
    assert [(item["start"], item["end"]) for item in timeline["edit_decisions"]["removed_ranges"]] == [(5.0, 5.4)]
    validation = json.loads((output / "render_validation.json").read_text())
    assert validation["executed_cut_count"] == 1
    assert len(mocked_renderer) == 1


@pytest.mark.parametrize("status", ["variant_only", "uncertain", "reject"])
def test_non_safe_selected_variant_rejected(planner_run, mocked_renderer, tmp_path, status):
    job_dir, decision_path, _ = planner_run
    doc = json.loads(decision_path.read_text())
    doc["selected_safety_status"] = status
    decision_path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="fully safe primary"):
        run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                           output_dir=tmp_path / "render")
    assert not mocked_renderer


def test_selected_plan_hash_mismatch_rejected(planner_run, mocked_renderer, tmp_path):
    job_dir, decision_path, _ = planner_run
    doc = json.loads(decision_path.read_text())
    doc["selected_plan_hash"] = "0" * 64
    decision_path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="hash differs"):
        run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                           output_dir=tmp_path / "render")
    assert not mocked_renderer


def test_missing_source_media_rejected(planner_run, mocked_renderer, tmp_path):
    job_dir, decision_path, _ = planner_run
    (job_dir / "source.mp4").unlink()
    with pytest.raises(FileNotFoundError, match="source media"):
        run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                           output_dir=tmp_path / "render")
    assert not mocked_renderer


def test_missing_transcript_rejected(planner_run, mocked_renderer, tmp_path):
    job_dir, decision_path, _ = planner_run
    (job_dir / "diarize.json").unlink()
    with pytest.raises(FileNotFoundError, match="source transcript"):
        run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                           output_dir=tmp_path / "render")
    assert not mocked_renderer


def test_safety_failure_aborts_and_preserves_fallback(planner_run, mocked_renderer, tmp_path):
    job_dir, decision_path, _ = planner_run
    doc = json.loads(decision_path.read_text())
    plan_path = Path(doc["selected_plan_path"])
    plan = json.loads(plan_path.read_text())
    selected = plan["plans"][0]
    source_end = selected["retained_passages"][0]["source_s"][1]
    selected["retained_passages"][0]["source_s"] = [4.2, source_end]
    selected["estimated_final_duration_s"] = round(source_end - 4.2, 3)
    plan_path.write_text(json.dumps(plan))
    new_hash = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    doc["selected_plan_hash"] = new_hash
    doc["fallback_plan_hash"] = new_hash
    doc["input_hashes"]["safe_full"] = new_hash
    decision_path.write_text(json.dumps(doc))
    output = tmp_path / "render"
    with pytest.raises(ValueError, match="pre-render Safety Pass is not safe"):
        run_render_sidecar(decision_path=decision_path, job_dir=job_dir,
                           output_dir=output)
    aborted = RenderRoute.from_dict(json.loads((output / "render_route.json").read_text()))
    assert aborted.status == "aborted_before_render"
    assert aborted.fallback_plan_hash == new_hash
    assert aborted.provenance["fallback_executed"] is False
    assert not (output / "render.mp4").exists()
    assert not mocked_renderer


def test_output_already_exists_rejected(planner_run, mocked_renderer, tmp_path):
    output = tmp_path / "render"
    output.mkdir()
    with pytest.raises(FileExistsError, match="already exists"):
        _route(planner_run, output)
    assert not mocked_renderer


def test_renderer_error_records_failed_route_without_fallback_execution(planner_run, monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise RuntimeError("renderer boundary failed")

    monkeypatch.setattr(renderer, "render_timeline", fail)
    output = tmp_path / "render"
    with pytest.raises(RuntimeError, match="renderer boundary failed"):
        _route(planner_run, output)
    failed = RenderRoute.from_dict(json.loads((output / "render_route.json").read_text()))
    assert failed.status == "render_verification_failed"
    assert failed.provenance["fallback_executed"] is False
    assert not (output / "render.mp4").exists()


def test_normal_render_stage_is_not_wired_to_sidecar(planner_run, mocked_renderer, tmp_path):
    source = Path(__file__).resolve().parents[1] / "ideogen_pipeline" / "render" / "stage.py"
    assert "retention_planner.render_sidecar" not in source.read_text()
    assert "run_render_sidecar" not in source.read_text()
    assert not mocked_renderer
