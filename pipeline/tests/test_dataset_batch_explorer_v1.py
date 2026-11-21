"""Narrow batch/Explorer checks; fake local media, no ASR/model/long video."""

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from ideogen_pipeline.dataset_factory.batches import add_short, build_batch, create_batch, list_batches
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry


def _fake_compare(**kwargs):
    short = kwargs["short_id"]
    document = {"schema_version": "reverse_edit_analysis_v1", "analysis_id": f"analysis_{short}",
                "source_resolution": {"status": "exact_source", "source_id": kwargs["source_id"]},
                "alignment": [{"id": f"span_{short}", "source_start_ms": 1000, "source_end_ms": 1900,
                               "final_start_ms": 0, "final_end_ms": 900, "decision": "KEEP", "confidence": .9},
                              {"id": f"unknown_{short}", "source_start_ms": None, "source_end_ms": None,
                               "final_start_ms": 900, "final_end_ms": 1000, "decision": "UNKNOWN", "confidence": 0}],
                "removed_ranges": [], "story": {}, "headline": [], "visual_edits": [], "audio_edits": [],
                "captions": {"presence": "unknown"}}
    Path(kwargs["output_path"]).write_text(json.dumps(document))
    return {}


@pytest.mark.parametrize("count", [3, 7, 14])
def test_manifest_dynamic_count_and_build(tmp_path, monkeypatch, count):
    reg = DatasetRegistry(tmp_path / "registry")
    source = tmp_path / "source.mp4"; source.write_bytes(b"source")
    create_batch(reg, batch_id="collection_1", source_id="source_1", source_media=source)
    for i in range(count):
        path = tmp_path / f"short_{i}.mp4"; path.write_bytes(f"short_{i}".encode())
        add_short(reg, batch_id="collection_1", short_id=f"short_{i}", media=path,
                  origin="human", views=i if i == 0 else None)
    assert len(list_batches(reg)[0]["shorts"]) == count
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.media.probe_media", lambda _: {"duration_ms": 2000})
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.compare.run_compare", _fake_compare)
    summary = build_batch(reg, "collection_1")
    assert summary["shorts_ingested"] == count
    assert summary["aligned"] == count
    assert len(reg.read("examples")) == count
    assert reg.read("examples")[0]["source_alignment"]["abstentions"] == ["1_unresolved_final_spans"]
    assert len(reg.read("performance")) == 1
    assert (reg.root / "batches/collection_1/batch_summary.md").is_file()
    assert build_batch(reg, "collection_1")["shorts_ingested"] == count


def test_url_reference_and_missing_media(tmp_path):
    reg = DatasetRegistry(tmp_path / "registry")
    create_batch(reg, batch_id="future", source_id="source_1", source_url="https://example.invalid/source")
    add_short(reg, batch_id="future", short_id="short_1", url="https://example.invalid/short", origin="opus")
    assert list_batches(reg)[0]["shorts"][0]["status"] == "awaiting_local_media"
    with pytest.raises(ValueError): add_short(reg, batch_id="future", short_id="short_2", url="x", origin="invented")
    from backend import dataset_api
    from fastapi.testclient import TestClient
    app = FastAPI(); app.include_router(dataset_api.router)
    original = dataset_api.registry
    dataset_api.registry = lambda: reg
    try:
        response = TestClient(app).get("/api/dataset/batches/future")
        assert response.status_code == 200
        assert response.json()["source"]["media_url"] is None
        assert len(response.json()["shorts"]) == 1
    finally:
        dataset_api.registry = original


def test_source_job_artifacts_reused_only_for_matching_media(tmp_path, monkeypatch):
    reg = DatasetRegistry(tmp_path / "registry")
    source = tmp_path / "source.mp4"; source.write_bytes(b"source")
    job = tmp_path / "job"; job.mkdir()
    (job / "ingest.json").write_text(json.dumps({"data": {"media_path": str(source), "probe": {"fps": 30, "width": 640, "height": 360}}}))
    (job / "asr.json").write_text(json.dumps({"data": {"language": "en", "segments": []}}))
    (job / "source_analysis.json").write_text(json.dumps({"data": {"story_semantics": {"semantic_units": []}}}))
    create_batch(reg, batch_id="batch_1", source_id="source_1", source_media=source)
    short = tmp_path / "short.mp4"; short.write_bytes(b"short")
    add_short(reg, batch_id="batch_1", short_id="short_1", media=short)
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.media.probe_media", lambda _: {"duration_ms": 2000})
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.compare.run_compare", _fake_compare)
    assert build_batch(reg, "batch_1", source_job_dir=job)["shorts_ingested"] == 1
    refs = reg.read("sources")[0]["artifact_refs"]
    assert set(refs) == {"asr", "semantic_timeline"}
    from ideogen_pipeline.dataset_factory.contracts import ArtifactRef
    assert reg.resolve_local_asset(ArtifactRef.from_dict(refs["asr"])) == job / "asr.json"

    other = DatasetRegistry(tmp_path / "other_registry")
    create_batch(other, batch_id="batch_2", source_id="source_2", source_media=source)
    (job / "ingest.json").write_text(json.dumps({"data": {"media_path": str(short)}}))
    with pytest.raises(ValueError, match="do not match"):
        build_batch(other, "batch_2", source_job_dir=job)


def test_explorer_api_append_and_missing_media(tmp_path, monkeypatch):
    from backend import dataset_api
    reg = DatasetRegistry(tmp_path / "registry")
    source = tmp_path / "source.mp4"; source.write_bytes(b"source")
    create_batch(reg, batch_id="collection_1", source_id="source_1", source_media=source)
    for i in range(2):
        path = tmp_path / f"short_{i}.mp4"; path.write_bytes(f"short_{i}".encode())
        add_short(reg, batch_id="collection_1", short_id=f"short_{i}", media=path, origin="human")
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.media.probe_media", lambda _: {"duration_ms": 2000})
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.compare.run_compare", _fake_compare)
    build_batch(reg, "collection_1")
    monkeypatch.setattr(dataset_api, "registry", lambda: reg)
    app = FastAPI(); app.include_router(dataset_api.router)
    client = TestClient(app)
    assert client.get("/api/dataset/home").json()["summary"]["shorts"] == 2
    detail = client.get("/api/dataset/batches/collection_1").json()
    assert len(detail["shorts"]) == 2
    assert client.get("/api/dataset/shorts/short_0/alignment").json()["aligned_spans"][0]["decision"] == "KEEP"
    assert client.get("/api/dataset/shorts/short_0/dna").json()["story_dna"] is not None
    before = len(reg.read("human_labels"))
    assert client.post("/api/dataset/reviews", json={"short_id": "short_0", "status": "approved", "reason_tags": ["better_pacing"]}).status_code == 200
    assert client.post("/api/dataset/reviews", json={"short_id": "short_0", "status": "needs_fix"}).status_code == 200
    assert len(reg.read("human_labels")) == before + 2
    assert client.get("/api/dataset/shorts/short_0").json()["review_status"] == "needs_fix"
    assert client.post("/api/dataset/preferences", json={"short_a_id": "short_0", "short_b_id": "short_1", "outcome": "A>B"}).status_code == 200
    assert len(reg.read("preferences")) == 1
    assert client.post("/api/dataset/preferences", json={"short_a_id": "short_0", "short_b_id": "short_0", "outcome": "A>B"}).status_code == 400
    short = reg.read("shorts")[0]
    source_path = tmp_path / "short_0.mp4"; source_path.unlink()
    assert client.get("/api/dataset/shorts/short_0").json()["media_url"] is None
    assert client.get(f"/api/dataset/media/{short['media']['sha256']}").status_code == 404
