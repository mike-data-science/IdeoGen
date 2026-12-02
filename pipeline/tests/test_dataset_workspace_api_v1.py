"""Visual ingest endpoints use Dataset Factory, with small synthetic bytes only."""

import json
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from ideogen_pipeline.dataset_factory.registry import DatasetRegistry


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    from backend import dataset_api
    monkeypatch.setenv('IDEOGEN_HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('IDEOGEN_DATASET_ALLOW_UI_BACKUP', '0')
    reg = DatasetRegistry(tmp_path / "registry")
    monkeypatch.setattr(dataset_api, "registry", lambda: reg)
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.media.probe_media",
                        lambda _: {"duration_ms": 2000, "has_video": True, "has_audio": True})
    app = FastAPI(); app.include_router(dataset_api.router)
    return TestClient(app), reg


def _create(client):
    response = client.post("/api/dataset/collections", json={"collection_name": "Interview set",
        "source_title": "Creator explains project", "creator_name": "Creator",
        "source_url": "https://example.invalid/original", "notes": "Small batch"})
    assert response.status_code == 201, response.text
    return response.json()["batch_id"]


def _add(client, batch_id, count):
    items = [{"file_index": i, "title": f"Short {i}", "origin": "human", "platform": "instagram_reels",
              "views": i * 10, "likes": i, "saves": i + 1, "creator": {"name": "Creator", "followers": 1000}}
             for i in range(count)]
    files = [("files", (f"short_{i}.mp4", f"short_{i}".encode(), "video/mp4")) for i in range(count)]
    response = client.post(f"/api/dataset/collections/{batch_id}/shorts/bulk",
                           data={"items": json.dumps(items)}, files=files)
    assert response.status_code == 200, response.text
    assert response.json()["accepted"] == count


@pytest.mark.parametrize("count", [3, 7, 14])
def test_visual_create_bulk_metadata_and_dynamic_count(workspace, count):
    client, reg = workspace
    batch_id = _create(client)
    assert client.get(f"/api/dataset/batches/{batch_id}").json()["source"]["media_url"] is None
    uploaded = client.post(f"/api/dataset/collections/{batch_id}/source-upload",
                           files={"file": ("source.mp4", b"source", "video/mp4")})
    assert uploaded.status_code == 200, uploaded.text
    _add(client, batch_id, count)
    view = client.get(f"/api/dataset/batches/{batch_id}").json()
    assert view["manifest"]["collection_name"] == "Interview set"
    assert view["source"]["display_title"] == "Creator explains project"
    assert len(view["shorts"]) == count
    assert view["shorts"][0]["title"] == "Short 0"
    assert view["shorts"][0]["performance"]["saves"] == 1
    assert client.post(f"/api/dataset/collections/{batch_id}/source-upload",
                       files={"file": ("duplicate.mp4", b"other", "video/mp4")}).status_code == 409
    assert not reg.read("shorts")  # registry rows are appended by build, not upload


def test_build_status_partial_and_append_only_review(workspace, monkeypatch):
    client, reg = workspace
    batch_id = _create(client)
    client.post(f"/api/dataset/collections/{batch_id}/source-upload",
                files={"file": ("source.mp4", b"source", "video/mp4")})
    _add(client, batch_id, 2)

    def fake_compare(**kwargs):
        document = {"schema_version": "reverse_edit_analysis_v1", "analysis_id": "test",
            "source_resolution": {"status": "exact_source", "source_id": kwargs["source_id"]},
            "alignment": [{"id": "unresolved", "source_start_ms": None, "source_end_ms": None,
                           "final_start_ms": 0, "final_end_ms": 1000, "decision": "UNKNOWN", "confidence": 0}],
            "removed_ranges": [], "story": {}, "headline": [], "visual_edits": [], "audio_edits": [],
            "captions": {"presence": "unknown"}}
        kwargs["output_path"].write_text(json.dumps(document))
        return {}

    monkeypatch.setattr("ideogen_pipeline.reverse_edit.compare.run_compare", fake_compare)
    started = client.post(f"/api/dataset/batches/{batch_id}/build", json={"generate_asr": False})
    assert started.status_code == 202, started.text
    for _ in range(100):
        status = client.get(f"/api/dataset/batches/{batch_id}/status").json()
        if status["phase"] != "running": break
        time.sleep(.01)
    assert status["phase"] == "finished", status
    assert set(x["status"] for x in status["shorts"].values()) == {"partial"}
    assert status["summary"]["shorts_ingested"] == 2
    assert len(reg.read("examples")) == 2
    assert reg.read("performance")[0]["saves"] == 1
    first, second = reg.read("shorts")
    assert client.post("/api/dataset/reviews", json={"short_id": first["short_id"], "status": "approved"}).status_code == 200
    assert client.post("/api/dataset/reviews", json={"short_id": first["short_id"], "status": "needs_fix"}).status_code == 200
    assert len(reg.read("human_labels")) == 2
    assert client.post("/api/dataset/preferences", json={"short_a_id": first["short_id"],
        "short_b_id": second["short_id"], "outcome": "A>B", "reason_tags": ["stronger_hook"]}).status_code == 200
    assert len(reg.read("preferences")) == 1
    assert client.get("/api/dataset/review-queue").json()["shorts"][0]["review_status"] == "needs_fix"
    assert client.post("/api/dataset/backup").status_code == 403
    assert client.get(f"/api/dataset/batches/existing_{first['source_id']}/status").json()["phase"] == "finished"
    assert client.get(f"/api/dataset/shorts/{first['short_id']}/dna").json()["source_transcript_snippets"] == []
    status_path = reg.root / "batches" / batch_id / "analysis_status_v1.json"
    status_path.unlink()
    assert client.get(f"/api/dataset/batches/{batch_id}/status").json()["phase"] == "finished"
    status_path.write_text(json.dumps({"phase": "running", "stage": "preparing"}))
    assert client.get(f"/api/dataset/batches/{batch_id}/status").json()["phase"] == "interrupted"


def test_status_publish_retries_a_windows_reader_conflict(tmp_path, monkeypatch):
    from backend import dataset_api
    from ideogen_pipeline import atomic_files

    path = tmp_path / "status.json"
    dataset_api._write_status(path, {"phase": "running"})
    real_replace = atomic_files.os.replace
    attempts = []

    def replace_after_reader_closes(source, destination):
        attempts.append(destination)
        if len(attempts) == 1:
            assert json.loads(destination.read_bytes()) == {"phase": "running"}
            error = PermissionError("fixture destination open for reading")
            error.winerror = 5
            raise error
        real_replace(source, destination)

    monkeypatch.setattr(atomic_files.os, "replace", replace_after_reader_closes)
    dataset_api._write_status(path, {"phase": "finished"})
    assert attempts == [path, path]
    assert json.loads(path.read_bytes()) == {"phase": "finished"}
    assert list(tmp_path.iterdir()) == [path]


def test_finished_build_is_not_mistaken_for_interrupted(workspace, monkeypatch):
    from backend import dataset_api

    client, reg = workspace
    batch_id = _create(client)
    path = reg.root / "batches" / batch_id / "analysis_status_v1.json"
    dataset_api._write_status(path, {"phase": "running"})
    acquire = dataset_api.acquire_file_lock

    def acquire_after_completion(stream, **kwargs):
        dataset_api._write_status(path, {"phase": "finished", "label": "Încheiat 🎬"})
        acquire(stream, **kwargs)

    monkeypatch.setattr(dataset_api, "acquire_file_lock", acquire_after_completion)
    assert dataset_api.build_status(batch_id) == {"phase": "finished", "label": "Încheiat 🎬"}


def test_failed_worker_start_releases_collection_lock(workspace, monkeypatch):
    from backend import dataset_api

    client, reg = workspace
    batch_id = _create(client)
    client.post(f"/api/dataset/collections/{batch_id}/source-upload",
                files={"file": ("source.mp4", b"source", "video/mp4")})
    _add(client, batch_id, 1)

    def fail_start(_thread):
        raise RuntimeError("fixture thread startup failure")

    monkeypatch.setattr(dataset_api.threading.Thread, "start", fail_start)
    with pytest.raises(RuntimeError, match="fixture thread startup failure"):
        dataset_api.start_build(batch_id, dataset_api.BuildInput())
    lock_path = reg.root / "batches" / batch_id / "analysis_status_v1.lock"
    with lock_path.open("a+") as lock:
        dataset_api.acquire_file_lock(lock, blocking=False)


def test_url_only_and_missing_local_media(workspace):
    client, reg = workspace
    batch_id = _create(client)
    response = client.post(f"/api/dataset/collections/{batch_id}/shorts/bulk",
                           data={"items": json.dumps([{"title": "Reference only", "url": "https://example.invalid/short"}])})
    assert response.status_code == 200 and response.json()["accepted"] == 1
    assert client.post(f"/api/dataset/batches/{batch_id}/build", json={}).status_code == 400
    client.post(f"/api/dataset/collections/{batch_id}/source-upload",
                files={"file": ("source.mp4", b"source", "video/mp4")})
    assert client.post(f"/api/dataset/batches/{batch_id}/build", json={}).status_code == 400
    assert client.get(f"/api/dataset/batches/{batch_id}").json()["shorts"][0]["media_url"] is None


def test_extensionless_restored_media_gets_browser_video_type(tmp_path):
    from backend.dataset_api import _video_media_type
    mp4 = tmp_path / "hash-only-mp4"
    webm = tmp_path / "hash-only-webm"
    mp4.write_bytes(b"\x00\x00\x00\x18ftypisom")
    webm.write_bytes(b"\x1a\x45\xdf\xa3fixture")
    assert _video_media_type(mp4) == "video/mp4"
    assert _video_media_type(webm) == "video/webm"
