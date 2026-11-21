import json
from pathlib import Path
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.library import LibraryItem, build_library, filter_library


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def write_rows(root, name, values):
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text("".join(json.dumps(value) + "\n" for value in values))


@pytest.fixture
def library_case(tmp_path):
    home = tmp_path / "home"
    jobs_root = home / "jobs"
    registry = tmp_path / "registry"
    jobs_root.mkdir(parents=True)
    conn = sqlite3.connect(home / "db.sqlite3")
    from ideogen_pipeline.jobs.queue import SCHEMA
    conn.executescript(SCHEMA)
    conn.executescript("""
        CREATE TABLE creator_sources (id INTEGER,external_creator_id TEXT,handle TEXT,display_name TEXT);
        CREATE TABLE creator_videos (id INTEGER,title TEXT,thumbnail_url TEXT,platform TEXT,external_video_id TEXT,
            creator_source_id INTEGER,analysis_status TEXT,download_status TEXT,first_seen_at REAL,analysis_job_id TEXT);
        CREATE TABLE analysis_runs (analysis_run_id TEXT,job_id TEXT,status TEXT,created_at REAL,
            completed_at REAL,artifact_path TEXT);
    """)
    conn.executemany("INSERT INTO jobs (id,title,status,created_at,campaign_dir,source_provenance_json,source_type,source,settings_json) VALUES (?,?,?,?,?,?,?,?,?)", [
        (*row, "file", str(jobs_root / row[0] / "media.mp4"), "{}") for row in [
            ("long_job", "Long interview", "done", 100, None, "{}"),
            ("probable_job", "Probable source", "done", 200, None, "{}"),
            ("conflict_job", "Conflict source", "done", 300, None, "{}"),
        ]
    ])
    conn.execute("INSERT INTO creator_sources VALUES (1,'UC123','creator_handle','Creator Name')")
    conn.executemany("INSERT INTO creator_videos VALUES (?,?,?,?,?,?,?,?,?,?)", [
        (1, "Creator interview", "https://example.com/poster.jpg", "youtube", "verified", 1,
         "analyzed", "downloaded", 101, "long_job"),
        (2, "Catalog only", None, "youtube", "unresolved", 1,
         "not_analyzed", "not_downloaded", 50, None),
    ])
    conn.execute("INSERT INTO analysis_runs VALUES ('run_1','long_job','completed',101,102,'analysis_runs/run_1.json')")
    conn.commit(); conn.close()
    media = jobs_root / "long_job" / "media.mp4"
    media.parent.mkdir(); media.write_bytes(b"not real media; projection only")
    write_json(media.parent / "source_analysis.json", {"created_at": 103, "data": {
        "story_semantics": {"units": [1]}, "visual_observations": [1], "audio_intelligence": {"events": [1]}}})
    write_json(media.parent / "diarize.json", {"data": {"segments": []}})
    write_json(media.parent / "clips" / "clip_00.edit_timeline_v1.json", {"source_job_id": "long_job"})
    probable_media = jobs_root / "probable_job" / "media.mp4"
    probable_media.parent.mkdir(); probable_media.write_bytes(b"another file")
    records = [
        SourceEvidence("analyzer_job", "long_job", original_url="https://youtube.com/watch?v=verified",
                       duration_s=241, local_media_ref=str(media), explicit_refs=["creator_video:1"]),
        SourceEvidence("creator_video", "1", original_url="https://youtube.com/shorts/verified",
                       duration_s=241, explicit_refs=["analyzer_job:long_job"]),
        SourceEvidence("creator_video", "2", original_url="https://youtube.com/shorts/unresolved"),
        SourceEvidence("analyzer_job", "probable_job", original_url="https://youtube.com/watch?v=probable",
                       duration_s=30, local_media_ref=str(probable_media)),
        SourceEvidence("dataset_source", "dataset_1", media_sha256="a" * 64,
                       original_url="https://youtube.com/shorts/probable", duration_s=30),
        SourceEvidence("analyzer_job", "conflict_job", media_sha256="b" * 64,
                       original_url="https://example.com/conflict", duration_s=20),
        SourceEvidence("dataset_source", "dataset_2", media_sha256="c" * 64,
                       original_url="https://example.com/conflict", duration_s=20),
    ]
    index = build_index(records)
    write_rows(registry, "sources_v1.jsonl", [
        {"source_id": "dataset_1", "created_at": "2026-10-01T00:00:00+00:00", "artifact_refs": {
            "asr": {"uri": "asr"}, "semantic_timeline": {"uri": "semantic"}},
         "media": {"sha256": "a" * 64, "object_uri": None}},
        {"source_id": "dataset_2", "created_at": "2026-10-02T00:00:00+00:00", "artifact_refs": {},
         "media": {"sha256": "c" * 64, "object_uri": None}},
    ])
    write_rows(registry, "shorts_v1.jsonl", [
        {"source_id": "dataset_1", "short_id": "short_1", "created_at": "2026-10-03T00:00:00+00:00"},
        {"source_id": "dataset_1", "short_id": "short_2", "created_at": "2026-10-04T00:00:00+00:00"},
    ])
    write_rows(registry, "training_examples_v1.jsonl", [{"source_id": "dataset_1", "example_id": "ex_1"}])
    write_rows(registry, "human_labels_v1.jsonl", [{"short_id": "short_1", "label": {"created_at": "2026-10-05T00:00:00+00:00"}}])
    write_rows(registry, "preferences_v1.jsonl", [{"short_a_id": "short_1", "short_b_id": "short_2"}])
    write_rows(registry, "performance_v1.jsonl", [{"short_id": "short_1"}])
    index_path = tmp_path / "index.json"
    write_json(index_path, index)
    items = build_library(index=index, registry_root=registry, jobs_db=home / "db.sqlite3", jobs_root=jobs_root)
    return {"items": items, "home": home, "registry": registry, "index_path": index_path}


def item_for(items, *, job=None, dataset=None, creator=None):
    return next(item for item in items if
                (job is None or job in item.analyzer_job_ids) and
                (dataset is None or dataset in item.dataset_source_ids) and
                (creator is None or creator in item.creator_catalog_ids))


def test_verified_creator_job_projection(library_case):
    item = item_for(library_case["items"], job="long_job", creator="1")
    assert item.identity_state == "verified"
    assert item.match_methods == ["explicit_provenance"]
    assert item.creator == "Creator Name" and item.thumbnail_url
    assert item.latest_analysis_run["analysis_run_id"] == "run_1"
    assert item.transcript_available and item.story_available and item.visual_evidence_available and item.audio_evidence_available
    assert len(item.edit_timeline_refs) == 1 and item.source_job_ids == ["long_job"]
    assert LibraryItem.from_dict(item.to_dict()) == item


def test_probable_link_does_not_collapse_dataset_and_job(library_case):
    items = library_case["items"]
    dataset = item_for(items, dataset="dataset_1")
    job = item_for(items, job="probable_job")
    assert dataset.identity_id != job.identity_id
    assert dataset.identity_state == job.identity_state == "probable"
    assert dataset.match_evidence[0]["status"] == "probable"
    assert job.dataset_source_ids == [] and dataset.analyzer_job_ids == []


def test_unresolved_metadata_only_catalog_record(library_case):
    item = item_for(library_case["items"], creator="2")
    assert item.identity_state == "unresolved" and item.metadata_only
    assert not item.local_available and not item.durable_available
    assert item.analysis_status == "not_analyzed"


def test_conflict_exposes_both_records_without_merging(library_case):
    dataset = item_for(library_case["items"], dataset="dataset_2")
    job = item_for(library_case["items"], job="conflict_job")
    assert dataset.identity_id != job.identity_id
    assert dataset.identity_state == job.identity_state == "conflict"
    assert dataset.match_evidence[0]["method"] == "different_media_sha256"


def test_long_form_source_visible_and_legacy_hidden(library_case):
    item = item_for(library_case["items"], job="long_job")
    assert item.duration_s == 241 and item.long_form and item.legacy_analyzer_hidden
    assert item in filter_library(library_case["items"], long_form=True)


def test_missing_media_still_serializes(library_case):
    item = item_for(library_case["items"], dataset="dataset_2")
    assert item.media_sha256 == "c" * 64
    assert not item.local_available and item.metadata_only
    assert json.loads(json.dumps(item.to_dict()))["identity_id"] == item.identity_id


def test_analyzer_only_source(library_case):
    item = item_for(library_case["items"], job="probable_job")
    assert item.local_available and not item.dataset_source_ids
    assert item.source_title == "Probable source"


def test_dataset_only_counts_without_borrowing_probable_analysis(library_case):
    item = item_for(library_case["items"], dataset="dataset_1")
    assert (item.short_count, item.training_example_count, item.review_count,
            item.preference_count, item.performance_record_count) == (2, 1, 1, 1, 1)
    assert item.analysis_status == "artifact_reference"
    assert item.transcript_available and item.story_available


def test_cross_linked_source_keeps_one_item(library_case):
    item = item_for(library_case["items"], job="long_job")
    assert item.creator_catalog_ids == ["1"]
    assert len([x for x in library_case["items"] if "long_job" in x.analyzer_job_ids]) == 1


def test_deterministic_ordering_and_filters(library_case):
    items = library_case["items"]
    for sort in ("newest", "title", "duration", "analysis_updated", "dataset_activity"):
        assert filter_library(items, sort=sort) == filter_library(list(reversed(items)), sort=sort)
    assert len(filter_library(items, identity_state="probable")) == 2
    assert len(filter_library(items, dataset_available=True)) == 2
    assert len(filter_library(items, media_available=True)) == 2
    assert len(filter_library(items, platform="youtube", creator="Creator Name")) == 2
    assert len(filter_library(items, creator="creator_handle")) == 2
    assert len(filter_library(items, analysis_status="completed")) == 1
    with pytest.raises(ValueError, match="sort"):
        filter_library(items, sort="score")


def test_read_only_api_endpoints(library_case, monkeypatch):
    from backend.video_intelligence_api import router
    monkeypatch.setenv("IDEOGEN_HOME", str(library_case["home"]))
    monkeypatch.setenv("IDEOGEN_DATASET_REGISTRY", str(library_case["registry"]))
    monkeypatch.setenv("IDEOGEN_SOURCE_IDENTITY_INDEX", str(library_case["index_path"]))
    app = FastAPI(); app.include_router(router)
    client = TestClient(app)
    with sqlite3.connect(library_case["home"] / "db.sqlite3") as conn:
        jobs_before = conn.execute("SELECT * FROM jobs ORDER BY id").fetchall()
    response = client.get("/api/video-intelligence/library?identity_state=probable&sort=title")
    assert response.status_code == 200 and response.json()["count"] == 2
    identity_id = response.json()["items"][0]["identity_id"]
    assert client.get(f"/api/video-intelligence/library/{identity_id}").json()["identity_id"] == identity_id
    assert client.get("/api/video-intelligence/library/missing").status_code == 404
    assert client.get("/api/video-intelligence/library?sort=score").status_code == 422
    with sqlite3.connect(library_case["home"] / "db.sqlite3") as conn:
        assert conn.execute("SELECT * FROM jobs ORDER BY id").fetchall() == jobs_before
