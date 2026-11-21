import hashlib
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend import video_intelligence_api as api
from ideogen_pipeline import config
from ideogen_pipeline.ingest.normalize import Probe
from ideogen_pipeline.jobs import queue
from ideogen_pipeline.video_intelligence import analysis
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import append_source, upload_record


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("IDEOGEN_HOME", str(tmp_path / "home"))
    index = tmp_path / "index.json"
    index.write_text(json.dumps(build_index([])))
    intake = tmp_path / "intake.jsonl"
    monkeypatch.setenv("IDEOGEN_SOURCE_IDENTITY_INDEX", str(index))
    monkeypatch.setenv("IDEOGEN_DATASET_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("IDEOGEN_VIDEO_INTELLIGENCE_INTAKE", str(intake))
    media = config.home_dir() / "video_intelligence" / "library_media" / "sample.mkv"
    media.parent.mkdir(parents=True)
    media.write_bytes(b"example video")
    digest = hashlib.sha256(media.read_bytes()).hexdigest()
    append_source(intake, upload_record(digest=digest, media_path=media, duration_s=245, title="Long interview"))
    api._analysis_active.clear()
    app = FastAPI(); app.include_router(api.router)
    browser = TestClient(app)
    identity_id = browser.get("/api/video-intelligence/library").json()["items"][0]["identity_id"]
    monkeypatch.setattr("ideogen_pipeline.ingest.normalize.probe",
                        lambda _: Probe(245, 1920, 1080, 30, False, 0, "h264", True))
    return browser, identity_id, media


def post(browser, identity_id):
    return browser.post(f"/api/video-intelligence/library/{identity_id}/analyze")


def linked_job(media, identity_id):
    from ideogen_pipeline.video_intelligence.intake import source_id
    provenance = {"source_ref": f"library_source:{source_id(hashlib.sha256(media.read_bytes()).hexdigest())}",
                  "source_identity_id": identity_id, "video_intelligence_profile": analysis.PROFILE}
    return queue.create_job("file", str(media), json.dumps(config.Settings().to_json()),
                            source_provenance=provenance, job_mode="research")


def complete(job, media):
    rows = {
        "ingest": {"media_path": str(media), "probe": {"duration_sec": 245}},
        "asr": {"segments": [{"text": "hello"}]},
        "diarize": {"segments": [{"text": "hello"}]},
        "events": {},
        "source_analysis": {"story_semantics": {"units": []}, "source_layout": {"mode": "full"}},
    }
    for stage in analysis.stages():
        queue.write_checkpoint(job, stage.name, stage.schema_version, rows[stage.name])
    queue.set_job_status(job.id, "done")


def test_missing_media_rejected(source):
    browser, identity_id, media = source
    media.unlink()
    result = post(browser, identity_id)
    assert result.status_code == 409 and "media is missing" in result.json()["detail"]
    assert queue.list_jobs() == []


def test_completed_compatible_analysis_reused(source):
    browser, identity_id, media = source
    job = linked_job(media, identity_id); complete(job, media)
    queue.set_job_status(job.id, "failed", "unrelated later clipping stage")
    result = post(browser, identity_id)
    assert result.status_code == 202 and result.json()["status"] == "completed"
    assert result.json()["job_id"] == job.id and len(queue.list_jobs()) == 1
    assert result.json()["evidence"]["audio"] is True


def test_duplicate_call_uses_one_job_and_links_identity(source, monkeypatch):
    browser, identity_id, _ = source
    monkeypatch.setattr(api, "_run_library_analysis", lambda _: None)
    first = post(browser, identity_id).json()
    second = post(browser, identity_id).json()
    assert first["job_id"] == second["job_id"] and len(queue.list_jobs()) == 1
    item = browser.get(f"/api/video-intelligence/library/{identity_id}").json()
    assert item["analyzer_job_ids"] == [first["job_id"]]
    job = queue.get_job(first["job_id"])
    assert job.job_mode == "research" and json.loads(job.source_provenance_json)["source_identity_id"] == identity_id
    assert not (job.dir / "score.json").exists() and not list(job.dir.glob("*.mp4"))


def test_profile_is_analysis_only_and_long_form_allowed(source, monkeypatch):
    browser, identity_id, _ = source
    seen = []
    def run(job, stages, progress):
        seen.extend(stage.name for stage in stages)
        queue.set_job_status(job.id, "failed", "fixture")
    monkeypatch.setattr(queue, "run_stages", run)
    result = post(browser, identity_id)
    assert result.status_code == 202 and result.json()["job_id"]
    assert tuple(seen) == analysis.STAGE_NAMES
    assert not ({"candidates", "score", "camera", "render"} & set(seen))


def test_partial_failure_and_interrupted_run_are_honest(source):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    queue.write_checkpoint(job, "asr", 1, {"segments": [{"text": "hello"}]})
    queue.set_job_status(job.id, "failed", "private technical detail")
    status = browser.get(f"/api/video-intelligence/library/{identity_id}/analysis-status").json()
    assert status["status"] == "failed" and status["evidence"]["transcript"]
    assert not status["evidence"]["story"] and "private technical detail" not in status["error_summary"]
    queue.set_job_status(job.id, "running")
    restarted = browser.get(f"/api/video-intelligence/library/{identity_id}/analysis-status").json()
    assert restarted["status"] == "failed" and "interrupted" in restarted["error_summary"]


def test_interrupted_analysis_resumes_same_job(source, monkeypatch):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    queue.set_job_status(job.id, "running")
    monkeypatch.setattr(api, "_run_library_analysis", lambda _: None)
    resumed = post(browser, identity_id).json()
    assert resumed["job_id"] == job.id and len(queue.list_jobs()) == 1


def test_completion_refreshes_library_and_never_creates_project_or_clip(source, monkeypatch):
    browser, identity_id, media = source
    def run(job, stages, progress):
        assert [stage.name for stage in stages] == list(analysis.STAGE_NAMES)
        complete(job, media)
    monkeypatch.setattr(queue, "run_stages", run)
    result = post(browser, identity_id)
    job = queue.get_job(result.json()["job_id"])
    item = browser.get(f"/api/video-intelligence/library/{identity_id}").json()
    assert item["analysis_status"] == "completed" and item["transcript_available"]
    assert not item["story_available"] and not item["visual_evidence_available"]
    assert item["audio_evidence_available"]
    assert item["source_analysis_status"]["analysis_state"] == "partial"
    assert browser.get(f"/api/video-intelligence/library/{identity_id}/analysis-status").json() == item["source_analysis_status"]
    from ideogen_pipeline import analysis_runs
    run = item["latest_analysis_run"]
    assert run["status"] == "completed"
    dna = analysis_runs.read_video_dna(job, run)
    assert dna["source"]["duration_sec"] == 245
    assert dna["provenance"]["analysis_run_id"] == run["analysis_run_id"]
    assert not (job.dir / "score.json").exists() and not (job.dir / "render.json").exists()
    assert not list(job.dir.glob("*.mp4"))
    from backend.studio_jobs import list_project_jobs
    assert list_project_jobs([job]) == []


def test_cached_transcript_prefers_diarization_and_supports_long_form(source, monkeypatch):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    raw = [{"start": 200.125, "end": 203.5, "speaker": "SPEAKER_01", "text": "  Original ASR wording.  "}]
    queue.write_checkpoint(job, "diarize", 2, {"segments": raw})
    queue.write_checkpoint(job, "asr", 1, {"segments": [{"start": 200, "end": 204, "text": "older text"}]})
    queue.write_checkpoint(job, "ingest", 1, {"media_path": str(media)})
    before = (job.dir / "diarize.json").read_bytes()
    monkeypatch.setattr(queue, "run_stages", lambda *_: pytest.fail("Read-only transcript must not run stages"))
    result = browser.get(f"/api/video-intelligence/library/{identity_id}/transcript")
    assert result.status_code == 200
    data = result.json()
    assert data["job_id"] == job.id and data["artifact"] == "diarize"
    assert data["segments"] == [{"start_s": 200.125, "end_s": 203.5, "speaker": "SPEAKER_01", "text": raw[0]["text"]}]
    assert data["media_url"] == "/media/video_intelligence/library_media/sample.mkv"
    assert (job.dir / "diarize.json").read_bytes() == before and len(queue.list_jobs()) == 1


def test_transcript_asr_fallback_missing_and_invalid_timestamps(source):
    browser, identity_id, media = source
    path = f"/api/video-intelligence/library/{identity_id}/transcript"
    assert browser.get(path).json()["segments"] == []
    job = linked_job(media, identity_id)
    (job.dir / "diarize.json").write_text("invalid JSON")
    queue.write_checkpoint(job, "asr", 1, {"segments": [
        {"start": 1.2, "end": 2.5, "text": "Exact cached words"},
        {"start": -1, "end": None, "text": "Untimed words"},
    ]})
    # Corrupt evidence is distinct from absent evidence: do not silently bypass it.
    corrupt = (job.dir / "diarize.json").read_bytes()
    assert browser.get(path).status_code == 503
    assert (job.dir / "diarize.json").read_bytes() == corrupt
    (job.dir / "diarize.json").unlink()  # Missing diarization permits the valid ASR fallback.
    result = browser.get(path).json()
    assert result["artifact"] == "asr" and result["media_url"] is None
    assert result["segments"] == [
        {"start_s": 1.2, "end_s": 2.5, "text": "Exact cached words", "speaker": None},
        {"start_s": None, "end_s": None, "text": "Untimed words", "speaker": None},
    ]
    assert browser.get("/api/video-intelligence/library/not-a-source/transcript").status_code == 404


def test_story_endpoint_preserves_cached_roles_text_and_long_form(source, monkeypatch):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    unit = {"semantic_unit_id": "unit-a", "start_ms": 200125, "end_ms": 203500,
            "transcript": "  Exact source wording.  ", "primary_story_role": "claim",
            "secondary_roles": ["payoff"], "confidence": 0.8,
            "semantic_summary": "Do not replace source wording with this summary"}
    story = {"status": "limited", "semantic_units": [unit],
             "story_segments": [{"story_id": "story-a", "start_ms": 200125, "end_ms": 203500,
                                 "semantic_unit_ids": ["unit-a"], "start_reason": "new_idea"}],
             "hooks": [{"semantic_unit_id": "unit-a", "hook_types": ["spoken"]}],
             "payoff_relationships": [{"setup_unit_ids": ["unit-before"], "payoff_unit_id": "unit-a", "relationship": "setup_to_payoff"}],
             "provenance": {"method": "semantic-story-hybrid-v1"}}
    queue.write_checkpoint(job, "source_analysis", 1, {"story_semantics": story})
    before = (job.dir / "source_analysis.json").read_bytes()
    monkeypatch.setattr(queue, "run_stages", lambda *_: pytest.fail("Story reads must not run analysis"))
    response = browser.get(f"/api/video-intelligence/library/{identity_id}/story")
    assert response.status_code == 200
    result = response.json()
    assert result["artifact"] == "source_analysis.story_semantics" and result["job_id"] == job.id
    assert result["semantic_units"][0]["transcript"] == unit["transcript"]
    assert result["semantic_units"][0]["primary_story_role"] == "claim"
    assert "semantic_summary" not in result["semantic_units"][0]
    assert result["hooks"] == story["hooks"] and result["payoff_relationships"] == story["payoff_relationships"]
    assert result["story_segments"][0]["start_ms"] == 200125 and result["method"] == story["provenance"]["method"]
    assert (job.dir / "source_analysis.json").read_bytes() == before


def test_story_missing_artifact_and_unknown_roles_remain_explicit(source):
    browser, identity_id, media = source
    path = f"/api/video-intelligence/library/{identity_id}/story"
    assert browser.get(path).json()["status"] == "unavailable"
    job = linked_job(media, identity_id)
    (job.dir / "source_analysis.json").write_text("broken JSON")
    assert browser.get(path).status_code == 503
    assert (job.dir / "source_analysis.json").read_text() == "broken JSON"
    (job.dir / "source_analysis.json").unlink()
    assert browser.get(path).json()["semantic_units"] == []
    queue.write_checkpoint(job, "source_analysis", 1, {"story_semantics": {
        "semantic_units": [{"semantic_unit_id": "unknown-unit", "transcript": "Unclassified source text"}],
        "story_segments": None, "hooks": None, "payoff_relationships": None,
    }})
    data = browser.get(path).json()
    assert data["semantic_units"] == [{"semantic_unit_id": "unknown-unit", "transcript": "Unclassified source text"}]
    assert data["story_segments"] == [] and data["hooks"] == [] and data["method"] is None
    assert "primary_story_role" not in data["semantic_units"][0]
    assert browser.get("/api/video-intelligence/library/not-a-source/story").status_code == 404


def test_visual_cached_categories_confidence_and_frame_safety(source, monkeypatch):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    frame = job.dir / "cached.png"
    frame.write_bytes(b"cached frame fixture")
    data = {
        "source_editing": {
            "shots": [{"type": "source_shot", "start_ms": 0, "end_ms": 245000, "confidence": 0.8, "status": "interpreted"}],
            "reframes": [{"type": "source_reframe", "timestamp_ms": 200125, "confidence": 0.4}],
            "zooms": [{"type": "source_zoom", "subtype": "likely_punch_in", "timestamp_ms": 201000, "confidence": 0.25,
                       "evidence": {"classification": "likely_not_confirmed"}}],
        },
        "visual_observations": [{"start": 201.25, "end": 202.25, "type": "face_present", "face_count": 1, "confidence": 0.2,
                                 "frame_path": str(media)}],
        "text_tracks": [{"start": 2.0, "end": 3.0, "text": "  EXACT OCR TEXT  ", "confidence": 0.43, "frame_path": str(frame)},
                        {"start": 3.0, "text": "Other text", "frame_path": "../../outside.png"}],
        "visual_understanding": {"visual_units": [{"visual_type": "uncertain", "start_ms": 200000, "end_ms": 201000, "confidence": 0.1}]},
    }
    queue.write_checkpoint(job, "source_analysis", 1, data)
    queue.write_checkpoint(job, "camera", 1, {"trajectories": {"0": "generated_clip_camera_must_not_be_exposed"}})
    before = (job.dir / "source_analysis.json").read_bytes()
    monkeypatch.setattr(queue, "run_stages", lambda *_: pytest.fail("Visual reads must not execute detectors"))
    response = browser.get(f"/api/video-intelligence/library/{identity_id}/visual")
    assert response.status_code == 200
    result = response.json()
    groups = {group["category"]: group["events"] for group in result["groups"]}
    assert set(groups) == {"Shots", "Framing", "People", "Motion", "Graphics / Text"}
    assert groups["Framing"][0]["start_s"] == 200.125
    assert groups["Motion"][0]["confidence"] == 0.25 and "likely_not_confirmed" in groups["Motion"][0]["description"]
    assert groups["People"][0]["confidence"] == 0.2 and groups["People"][0]["thumbnail_url"] is None
    assert groups["Graphics / Text"][0]["description"] == "  EXACT OCR TEXT  "
    assert groups["Graphics / Text"][0]["thumbnail_url"] == f"/media/jobs/{job.id}/cached.png"
    assert groups["Graphics / Text"][1]["thumbnail_url"] is None
    assert "generated_clip_camera" not in json.dumps(result)
    assert (job.dir / "source_analysis.json").read_bytes() == before


def test_visual_missing_and_scene_only_fallback(source):
    browser, identity_id, media = source
    path = f"/api/video-intelligence/library/{identity_id}/visual"
    assert browser.get(path).json()["groups"] == []
    job = linked_job(media, identity_id)
    (job.dir / "source_analysis.json").write_text("broken JSON")
    (job.dir / "scenes.json").write_text(json.dumps({"data": [0.0, 201.25]}))
    assert browser.get(path).status_code == 503
    assert (job.dir / "source_analysis.json").read_text() == "broken JSON"
    (job.dir / "source_analysis.json").unlink()  # Absent analysis can use cached scenes.
    data = browser.get(path).json()
    assert len(data["groups"]) == 1 and data["groups"][0]["category"] == "Shots"
    assert [row["start_s"] for row in data["groups"][0]["events"]] == [0, 201.25]
    assert all(row["confidence"] is None and row["thumbnail_url"] is None for row in data["groups"][0]["events"])
    assert browser.get("/api/video-intelligence/library/not-a-source/visual").status_code == 404


def test_audio_cached_classes_and_uncertainty_preserved(source, monkeypatch):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    monkeypatch.setattr(queue, "run_stages", lambda *args, **kwargs: pytest.fail("Audio reads must not run stages"))
    cached = {
        "diarize": {"segments": [{"start": 200, "end": 201, "text": "Exact cached words."}],
                    "turns": [{"start": 200, "end": 201, "speaker": 2}]},
        "events": {"raw_audio_observations": [
            {"type": "music", "start": 200, "end": 210, "confidence": .2, "source_detector_labels": ["Music"]},
            {"type": "sfx", "subtype": "whoosh", "start": 205, "end": 206, "confidence": .15}],
            "timeline": [{"type": "pause", "start": 201, "end": 202}]},
        "source_analysis": {"audio_intelligence": {
            "audio_segments": [{"type": "uncertain", "start_ms": 202000, "end_ms": 203000, "confidence": .1}],
            "music_segments": [{"start_ms": 200000, "end_ms": 210000, "presence": "unknown", "energy_trend": "uncertain"}],
            "sfx_events": [{"subtype": "whoosh", "start_ms": 205000, "end_ms": 206000}],
            "dynamics": {"average_rms": .02, "transient_peaks": [{"timestamp_ms": 207000, "flux": .3, "rms": .1}]},
            "ducking_events": [{"type": "probable_ducking", "start_ms": 208000, "end_ms": 209000}]}},
    }
    for name, value in cached.items():
        queue.write_checkpoint(job, name, 1, value)
    before = {path: path.read_bytes() for path in job.dir.glob("*.json")}
    response = browser.get(f"/api/video-intelligence/library/{identity_id}/audio")
    assert response.status_code == 200
    groups = {group["category"]: group["events"] for group in response.json()["groups"]}
    assert set(groups) == {"Speech", "Pauses", "Speakers", "Music", "SFX", "Dynamics"}
    assert groups["Speech"][0]["description"] == "Exact cached words."
    assert groups["Speech"][0]["start_s"] == 200
    assert groups["Music"][0]["evidence_class"] == "detector_output"
    assert groups["Music"][0]["confidence"] == .2
    assert "unknown" in groups["Music"][1]["description"]
    assert groups["Music"][1]["evidence_class"] == "interpreted_label"
    peak = next(row for row in groups["Dynamics"] if row["type"] == "transient_peaks")
    assert peak["start_s"] == 207 and peak["evidence_class"] == "measured_signal"
    assert peak["confidence"] is None
    assert any(row["type"] == "uncertain" for row in groups["Dynamics"])
    assert any(row["type"] == "probable_ducking" for row in groups["Dynamics"])
    assert groups["SFX"][1]["start_s"] == 205
    assert all(path.read_bytes() == content for path, content in before.items())
    assert not (job.dir / "score.json").exists()


def test_audio_missing_and_curves_only_cache(source):
    browser, identity_id, media = source
    url = f"/api/video-intelligence/library/{identity_id}/audio"
    assert browser.get(url).json()["groups"] == []
    job = linked_job(media, identity_id)
    queue.write_checkpoint(job, "curves", 1, {"grid_sec": .1, "rms": [.01, .02], "flux": [.1, .2]})
    result = browser.get(url).json()
    assert result["artifacts"] == ["curves"]
    assert [group["category"] for group in result["groups"]] == ["Dynamics"]
    events = result["groups"][0]["events"]
    assert all(row["evidence_class"] == "measured_signal" for row in events)
    assert all(row["start_s"] is None and row["confidence"] is None for row in events)
    assert "2 samples" in events[0]["description"]
    assert browser.get("/api/video-intelligence/library/missing/audio").status_code == 404


def test_evidence_status_uses_detail_reads_not_artifact_hints(source):
    browser, identity_id, media = source
    job = linked_job(media, identity_id)
    complete(job, media)
    url = f"/api/video-intelligence/library/{identity_id}"
    result = browser.get(url + "/analysis-status").json()
    assert result["status"] == "completed" and result["current_stage"] is None
    assert result["evidence_states"] == {
        "transcript": "available", "story": "not_yet", "visual": "not_yet", "audio": "available"}
    # Empty story/layout hints and an empty events artifact cannot establish content.
    assert browser.get(url + "/story").json()["semantic_units"] == []
    assert browser.get(url + "/visual").json()["groups"] == []
    assert result["evidence"]["story"] is False and result["evidence"]["visual"] is False
    for name in ("diarize", "asr"):
        (job.dir / f"{name}.json").write_text("unreadable json")
    assert browser.get(url + "/transcript").status_code == 503
    result = browser.get(url + "/analysis-status").json()
    assert result["evidence_states"]["transcript"] == "unknown"
    assert result["evidence"]["transcript"] is False


def test_evidence_status_distinguishes_missing_running_and_failed(source, monkeypatch):
    browser, identity_id, media = source
    url = f"/api/video-intelligence/library/{identity_id}/analysis-status"
    assert set(browser.get(url).json()["evidence_states"].values()) == {"not_yet"}
    job = linked_job(media, identity_id)
    queue.set_job_status(job.id, "running")
    api._analysis_active[job.id] = {"stage": "source_analysis", "progress": .5}
    assert set(browser.get(url).json()["evidence_states"].values()) == {"analyzing"}
    api._analysis_active.pop(job.id)
    queue.set_job_status(job.id, "failed", "analysis failed")
    assert set(browser.get(url).json()["evidence_states"].values()) == {"failed"}
    monkeypatch.setattr(api, "library_visual", lambda _: (_ for _ in ()).throw(OSError("read failure")))
    result = browser.get(url).json()
    assert result["evidence_states"]["visual"] == "unknown"
    assert result["evidence"]["visual"] is False


def test_evidence_routes_support_backend_directory_launch():
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(root / "pipeline")}
    code = """
from fastapi import FastAPI
from fastapi.testclient import TestClient
import video_intelligence_api as api
from ideogen_pipeline.video_intelligence.identity import SourceIdentity
api._evidence_identity = lambda _: SourceIdentity(source_id='test', analyzer_job_ids=[], dataset_source_ids=[])
app = FastAPI(); app.include_router(api.router)
client = TestClient(app)
for name in ('transcript', 'story', 'visual', 'audio'):
    response = client.get('/api/video-intelligence/library/test/' + name)
    assert response.status_code == 200, (name, response.text)
"""
    result = subprocess.run([sys.executable, "-c", code], cwd=root / "backend", env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
