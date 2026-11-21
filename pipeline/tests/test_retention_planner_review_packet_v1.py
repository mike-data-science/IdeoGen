"""Focused checks for the read-only experimental render review packet."""

import json
from pathlib import Path

import pytest
from PIL import Image

from ideogen_pipeline.retention_planner import review_packet as module
from ideogen_pipeline.retention_planner.render_sidecar import run_render_sidecar
from test_planner_render_sidecar_v1 import mocked_renderer, planner_run
from test_selected_candidate_input_adapter_v1 import selected_job


@pytest.fixture
def routed(planner_run, mocked_renderer, monkeypatch, tmp_path):
    job, decision, _ = planner_run
    folder = tmp_path / "render"
    run_render_sidecar(decision_path=decision, job_dir=job, output_dir=folder)
    monkeypatch.setattr(module, "_probe", lambda _: {"format": {"duration": "6.0"}, "streams": [
        {"codec_type": "video", "duration": "6.0", "width": 1080, "height": 1920},
        {"codec_type": "audio", "duration": "5.99"}]})
    monkeypatch.setattr(module, "_audio_level", lambda _: {"decoded": True, "non_silent": True,
                                                              "mean_db": -20.0, "max_db": -1.0})

    def frame(_, at, output):
        Image.new("RGB", (36, 64), "blue").save(output)
        return {"path": str(output), "near_black_fraction": 0.0}

    monkeypatch.setattr(module, "_frame", frame)
    return folder


def build(routed, output):
    return module.build_review_packet(route_path=routed / "render_route.json",
                                      timeline_path=routed / "edit_timeline.json",
                                      validation_path=routed / "render_validation.json",
                                      mp4_path=routed / "render.mp4", output_dir=output)


def test_valid_render_creates_packet_and_contact_sheet(routed, tmp_path):
    packet = build(routed, tmp_path / "packet")
    assert packet["review_status"] == "pending_review"
    assert (tmp_path / "packet/review_packet.json").is_file()
    assert (tmp_path / "packet/review_packet.md").is_file()
    assert (tmp_path / "packet/review_contact_sheet.jpg").is_file()
    assert len(list((tmp_path / "packet/review_frames").glob("*.jpg"))) == 3


def test_zero_cut_moments():
    assert [x["kind"] for x in module.review_moments(6, [[1000, 7000]])] == ["opening", "middle", "ending"]


def test_multi_cut_moments():
    moments = module.review_moments(8, [[0, 2000], [3000, 5000], [6000, 10000]])
    assert [(x["kind"], x["timestamp_s"]) for x in moments] == [
        ("opening", 0.5), ("edit_join", 2.0), ("edit_join", 4.0), ("ending", 7.5)]


def test_missing_mp4(routed, tmp_path):
    (routed / "render.mp4").unlink()
    with pytest.raises(FileNotFoundError):
        build(routed, tmp_path / "packet")


def test_invalid_render_route(routed, tmp_path):
    route = routed / "render_route.json"
    data = json.loads(route.read_text())
    data["schema_version"] = "wrong"
    route.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="RenderRoute requires"):
        build(routed, tmp_path / "packet")


def test_objective_checks(routed, tmp_path):
    checks = build(routed, tmp_path / "packet")["technical_checks"]
    assert checks["video_stream"] and checks["audio_stream"] and checks["audio"]["non_silent"]
    assert checks["captions_evidence"] and checks["retained_spans_match_timeline"]


@pytest.mark.parametrize("status", sorted(module.REVIEW_STATES))
def test_review_statuses(status):
    assert module.validate_review_decision({"status": status, "issues": []})["status"] == status


def test_invalid_review_status():
    with pytest.raises(ValueError, match="review status"):
        module.validate_review_decision({"status": "scored", "issues": []})


@pytest.mark.parametrize("category", sorted(module.ISSUE_CATEGORIES))
def test_issue_categories(category):
    response = {"status": "needs_fix", "issues": [{"category": category, "timestamp_s": 1.0, "note": "check"}]}
    assert module.validate_review_decision(response) == response


def test_unknown_issue_category():
    with pytest.raises(ValueError, match="issue category"):
        module.validate_review_decision({"status": "needs_fix", "issues": [{"category": "quality"}]})


def test_no_media_mutation(routed, tmp_path):
    original = (routed / "render.mp4").read_bytes()
    build(routed, tmp_path / "packet")
    assert (routed / "render.mp4").read_bytes() == original


def test_no_evaluation_data_leak(routed, tmp_path):
    output = tmp_path / "packet"
    build(routed, output)
    for path in list(output.glob("*.json")) + list(output.glob("*.md")):
        content = path.read_text().lower()
        assert "/gold/" not in content and "manual_short" not in content


def test_output_exists_and_hash_mismatch(routed, tmp_path):
    build(routed, tmp_path / "packet")
    with pytest.raises(FileExistsError):
        build(routed, tmp_path / "packet")
    route = routed / "render_route.json"
    data = json.loads(route.read_text())
    data["decision_hash"] = "0" * 64
    route.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="hash mismatch"):
        build(routed, tmp_path / "other")
