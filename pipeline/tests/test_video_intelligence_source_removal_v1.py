import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend import video_intelligence_api as api
from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import append_source, latest_sources, url_record


@pytest.fixture
def library(tmp_path, monkeypatch):
    index = tmp_path / "index.json"
    index.write_text(json.dumps(build_index([])))
    intake = tmp_path / "intake.jsonl"
    monkeypatch.setenv("IDEOGEN_SOURCE_IDENTITY_INDEX", str(index))
    monkeypatch.setenv("IDEOGEN_DATASET_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("IDEOGEN_VIDEO_INTELLIGENCE_INTAKE", str(intake))
    monkeypatch.setattr(api.config, "db_path", lambda: tmp_path / "absent.db")
    monkeypatch.setattr(api.config, "jobs_dir", lambda: tmp_path / "jobs")
    api._intakes.clear()
    for suffix in ("first", "second"):
        append_source(intake, url_record({"normalized_url": f"https://www.youtube.com/watch?v={suffix}",
                      "platform": "youtube", "platform_media_id": suffix,
                      "title": suffix, "metadata_status": "unavailable"}))
    app = FastAPI(); app.include_router(api.router)
    return TestClient(app), tmp_path, intake, index


def items(browser):
    return browser.get("/api/video-intelligence/library").json()["items"]


def remove(browser, identity):
    return browser.post(f"/api/video-intelligence/library/{identity}/remove", json={"confirmed": True})


def test_remove_orphan_updates_count_preserves_unrelated_and_snapshot(library):
    browser, root, intake, index = library
    first, second = items(browser)
    index.write_text(json.dumps(api._project_index()))  # Persisted index must not resurrect removed intake.
    check = browser.get(f"/api/video-intelligence/library/{first['identity_id']}/removal-check").json()
    assert check["removable"] and check["classifications"] == ["SAFE_METADATA_ONLY"]
    assert remove(browser, first["identity_id"]).status_code == 200
    assert [item["identity_id"] for item in items(browser)] == [second["identity_id"]]
    assert browser.get("/api/video-intelligence/library").json()["count"] == 1
    assert browser.get(f"/api/video-intelligence/library/{first['identity_id']}").status_code == 404
    assert len(latest_sources(intake)) == 1
    assert len(latest_sources(intake, include_removed=True)) == 2
    assert remove(browser, first["identity_id"]).status_code == 404


def test_learning_project_and_reference_short_source_is_protected(library, monkeypatch):
    browser, _, intake, _ = library
    item = api.library_items()[0]
    item.duration_s = 2979
    item.dataset_source_ids = ["dataset_source"]
    item.short_count = 3
    item.training_example_count = 1
    item.project_ids = ["project"]
    item.edit_timeline_refs = ["artifact:timeline"]
    monkeypatch.setattr(api, "_library_item", lambda _: item)
    before = intake.read_bytes()
    check = api.source_removal_check(item.identity_id)
    assert not check["removable"]
    assert "HAS_LEARNING_DATA" in check["classifications"]
    assert "HAS_LINKED_WORK" in check["classifications"]
    assert "SAFE_METADATA_ONLY" not in check["classifications"]
    assert remove(browser, item.identity_id).status_code == 409
    assert intake.read_bytes() == before


def test_probable_counterpart_is_not_removed(library):
    browser, _, intake, index = library
    row = latest_sources(intake)[0]
    index.write_text(json.dumps(build_index([SourceEvidence(
        "creator_video", "catalog_video", original_url=row["source_url"],
        platform="youtube", platform_media_id=row["platform_media_id"])])))
    original = items(browser)
    target = next(item for item in original if row["source_id"] in item["library_source_ids"])
    partner = next(item for item in original if item["creator_catalog_ids"])
    assert target["identity_state"] == "probable"
    assert remove(browser, target["identity_id"]).status_code == 200
    assert partner["identity_id"] in {item["identity_id"] for item in items(browser)}
    assert len(items(browser)) == len(original) - 1
    assert remove(browser, partner["identity_id"]).status_code == 409


def test_media_and_analysis_sources_are_blocked(library, monkeypatch):
    browser, _, intake, _ = library
    item = api.library_items()[0]
    item.local_media_refs = [str(intake)]
    item.analyzer_job_ids = ["analysis_job"]
    item.source_analysis_available = True
    monkeypatch.setattr(api, "_library_item", lambda _: item)
    check = api.source_removal_check(item.identity_id)
    assert set(check["classifications"]) >= {"HAS_LOCAL_MEDIA", "HAS_ANALYSIS"}
    assert check["local_media"][0]["size_bytes"] == intake.stat().st_size
    assert remove(browser, item.identity_id).status_code == 409


def test_confirmation_rechecks_new_dependencies(library):
    browser, _, intake, _ = library
    item = items(browser)[0]
    identity = item["identity_id"]
    assert browser.get(f"/api/video-intelligence/library/{identity}/removal-check").json()["removable"]
    assert browser.post(f"/api/video-intelligence/library/{identity}/remove", json={}).status_code == 400
    row = next(row for row in latest_sources(intake) if row["source_id"] in item["library_source_ids"])
    append_source(intake, {**row, "media_sha256": "a" * 64, "local_media_ref": "/unavailable/media.mp4"}, upgrade_media=True)
    assert remove(browser, identity).status_code == 409
    assert len(items(browser)) == 2


def test_explicit_readd_reactivates_record(library):
    browser, _, intake, _ = library
    item = items(browser)[0]
    row = next(row for row in latest_sources(intake) if row["source_id"] in item["library_source_ids"])
    assert remove(browser, item["identity_id"]).status_code == 200
    append_source(intake, row)
    assert len(items(browser)) == 2
