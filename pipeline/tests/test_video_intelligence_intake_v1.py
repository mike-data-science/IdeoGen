import hashlib
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend import video_intelligence_api as api
from ideogen_pipeline.ingest import ytdlp
from ideogen_pipeline.ingest.normalize import Probe
from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import validate_source_url


@pytest.fixture
def client(tmp_path, monkeypatch):
    index = tmp_path / "index.json"
    index.write_text(json.dumps(build_index([])))
    monkeypatch.setenv("IDEOGEN_SOURCE_IDENTITY_INDEX", str(index))
    monkeypatch.setenv("IDEOGEN_DATASET_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("IDEOGEN_VIDEO_INTELLIGENCE_INTAKE", str(tmp_path / "intake.jsonl"))
    monkeypatch.setattr(api.config, "db_path", lambda: tmp_path / "missing.db")
    monkeypatch.setattr(api.config, "jobs_dir", lambda: tmp_path / "jobs")
    monkeypatch.setattr(api.config, "home_dir", lambda: tmp_path / "home")
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app), tmp_path


def metadata(monkeypatch, *, fail=False):
    def fetch(url, progress, *, allow_cookies=True):
        assert allow_cookies is False
        if fail:
            raise ytdlp.YtDlpError("Public metadata unavailable")
        return ytdlp.UrlMeta("new123", "An interview about editing", 245,
                             url, raw={"uploader": "Studio North", "thumbnail": "https://example.com/poster.jpg"})
    monkeypatch.setattr(ytdlp, "fetch_meta", fetch)


def download(monkeypatch, *, fail=False):
    def run(url, path, progress, *, allow_cookies=True):
        assert allow_cookies is False
        if fail:
            raise ytdlp.YtDlpError("media unavailable")
        path.write_bytes(b"downloaded video bytes")
        progress(.42, "Downloading video")
    monkeypatch.setattr(ytdlp, "download", run)
    monkeypatch.setattr("ideogen_pipeline.ingest.normalize.probe",
                        lambda _: Probe(245, 1920, 1080, 30, False, 0, "h264", True))


def status_for(browser, payload):
    started = browser.post("/api/video-intelligence/sources", json=payload)
    assert started.status_code == 202
    return browser.get(f"/api/video-intelligence/sources/intakes/{started.json()['intake_id']}").json()


def test_public_metadata_preview_never_passes_cookies(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(ytdlp, "ensure_ytdlp", lambda _: tmp_path / "yt-dlp")
    monkeypatch.setattr(ytdlp, "_cookie_args", lambda: ["--cookies", "/secret/cookies.txt"])
    monkeypatch.setattr(ytdlp, "_with_self_update_retry", lambda path, progress, fn: fn())
    monkeypatch.setattr(ytdlp, "_run", lambda path, args, on_line=None: (
        captured.extend(args) or json.dumps({"id": "v", "title": "Public video", "duration": 12})))
    ytdlp.fetch_meta("https://youtu.be/video1", lambda *_: None, allow_cookies=False)
    assert "--cookies" not in captured and "/secret/cookies.txt" not in captured


def test_public_download_never_passes_cookies(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(ytdlp, "ensure_ytdlp", lambda _: tmp_path / "yt-dlp")
    monkeypatch.setattr(ytdlp, "_cookie_args", lambda: ["--cookies", "/secret/cookies.txt"])
    monkeypatch.setattr(ytdlp, "_with_self_update_retry", lambda path, progress, fn: fn())
    monkeypatch.setattr(ytdlp, "_run", lambda path, args, on_line=None: captured.extend(args) or "")
    monkeypatch.setattr("ideogen_pipeline.render.ffmpeg_bin.supports_captions", lambda: True)
    monkeypatch.setattr("ideogen_pipeline.render.ffmpeg_bin.ffmpeg", lambda: "ffmpeg")
    with pytest.raises(ytdlp.YtDlpError, match="no output file"):
        ytdlp.download("https://youtu.be/video1", tmp_path / "video.mkv", lambda *_: None,
                       allow_cookies=False)
    assert "--cookies" not in captured and "/secret/cookies.txt" not in captured


def test_url_validation_rejects_unsafe_and_unrelated_urls():
    for value in ("javascript:alert(1)", "file:///tmp/video.mp4", "http://127.0.0.1/video",
                  "https://youtube.com/channel/example"):
        with pytest.raises(ValueError):
            validate_source_url(value)
    assert validate_source_url("https://youtu.be/new123")[1] == "youtube"
    assert validate_source_url("https://www.tiktok.com/@creator/video/12345")[1] == "tiktok"
    assert validate_source_url("https://www.instagram.com/reel/AbCdE/")[1] == "instagram"


def test_url_download_refreshes_library_without_creating_project(client, monkeypatch):
    browser, root = client
    metadata(monkeypatch); download(monkeypatch)
    frozen_index = (root / "index.json").read_bytes()
    preview = browser.post("/api/video-intelligence/sources/preview", json={"url": "https://youtu.be/new123"})
    assert preview.status_code == 200
    assert preview.json()["title"] == "An interview about editing"
    added = status_for(browser, {"url": "https://youtu.be/new123"})
    assert added["status"] == "saved"
    listing = browser.get("/api/video-intelligence/library").json()
    assert listing["count"] == 1
    assert listing["items"][0]["identity_id"] == added["identity_id"]
    assert listing["items"][0]["local_available"] and not listing["items"][0]["metadata_only"]
    assert listing["items"][0]["duration_s"] == 245 and listing["items"][0]["long_form"]
    assert listing["items"][0]["media_sha256"] == hashlib.sha256(b"downloaded video bytes").hexdigest()
    assert listing["items"][0]["source_title"] == "An interview about editing"
    assert (root / "index.json").read_bytes() == frozen_index
    assert not (root / "missing.db").exists() and not (root / "jobs").exists()
    again = browser.post("/api/video-intelligence/sources", json={"url": "https://youtu.be/new123"})
    assert again.json() == {"status": "already", "identity_id": added["identity_id"]}
    assert len((root / "intake.jsonl").read_text().splitlines()) == 1


def test_verified_existing_source_is_opened_not_duplicated(client, monkeypatch):
    browser, root = client
    monkeypatch.setattr(ytdlp, "fetch_meta", lambda *_, **__: pytest.fail("existing source refetched"))
    existing = build_index([
        SourceEvidence("analyzer_job", "job1", original_url="https://youtu.be/new123",
                       explicit_refs=["creator_video:1"]),
        SourceEvidence("creator_video", "1", original_url="https://youtu.be/new123",
                       explicit_refs=["analyzer_job:job1"]),
    ])
    (root / "index.json").write_text(json.dumps(existing))
    preview = browser.post("/api/video-intelligence/sources/preview", json={"url": "https://youtu.be/new123"}).json()
    assert preview["duplicate"]["state"] == "already"
    result = browser.post("/api/video-intelligence/sources", json={"url": "https://youtu.be/new123"}).json()
    assert result["status"] == "already" and not (root / "intake.jsonl").exists()


def test_probable_source_requires_explicit_separate_add(client, monkeypatch):
    browser, root = client
    metadata(monkeypatch); download(monkeypatch)
    existing = build_index([SourceEvidence("dataset_source", "dataset1", media_sha256="a" * 64,
                                           original_url="https://youtu.be/new123", duration_s=245)])
    (root / "index.json").write_text(json.dumps(existing))
    preview = browser.post("/api/video-intelligence/sources/preview", json={"url": "https://youtu.be/new123"}).json()
    assert preview["duplicate"]["state"] == "possible"
    assert browser.post("/api/video-intelligence/sources", json={"url": "https://youtu.be/new123"}).status_code == 409
    added = status_for(browser, {"url": "https://youtu.be/new123", "allow_probable": True})
    assert added["status"] == "saved"
    items = browser.get("/api/video-intelligence/library").json()["items"]
    assert len(items) == 2 and all(item["identity_state"] == "conflict" for item in items)
    assert items[0]["identity_id"] != items[1]["identity_id"]


def test_metadata_failure_still_allows_download(client, monkeypatch):
    browser, _ = client
    metadata(monkeypatch, fail=True); download(monkeypatch)
    preview = browser.post("/api/video-intelligence/sources/preview", json={"url": "https://youtu.be/new123"}).json()
    assert preview["metadata_status"] == "unavailable"
    assert status_for(browser, {"url": "https://youtu.be/new123"})["status"] == "saved"
    item = browser.get("/api/video-intelligence/library").json()["items"][0]
    assert item["local_available"] and item["platform"] == "youtube"


def test_failed_download_never_creates_record(client, monkeypatch):
    browser, root = client
    metadata(monkeypatch, fail=True); download(monkeypatch, fail=True)
    result = status_for(browser, {"url": "https://youtu.be/new123"})
    assert result["status"] == "failed" and result["error"] == "download_failed"
    assert not (root / "intake.jsonl").exists()


def test_existing_metadata_only_source_is_upgraded(client, monkeypatch):
    browser, root = client
    metadata(monkeypatch); download(monkeypatch)
    from ideogen_pipeline.video_intelligence.intake import append_source, url_record
    preview = browser.post("/api/video-intelligence/sources/preview", json={"url": "https://youtu.be/new123"}).json()
    append_source(root / "intake.jsonl", url_record(preview))
    before = browser.get("/api/video-intelligence/library").json()["items"][0]
    assert before["metadata_only"]
    assert status_for(browser, {"url": "https://youtu.be/new123"})["status"] == "saved"
    after = browser.get("/api/video-intelligence/library").json()["items"][0]
    assert after["identity_id"] == before["identity_id"] and after["local_available"]


def test_downloaded_hash_links_existing_metadata_without_local_media(client, monkeypatch):
    browser, root = client
    metadata(monkeypatch); download(monkeypatch)
    digest = hashlib.sha256(b"downloaded video bytes").hexdigest()
    existing = build_index([SourceEvidence("dataset_source", "dataset1", media_sha256=digest,
                                           original_url="https://youtu.be/other123", duration_s=245)])
    (root / "index.json").write_text(json.dumps(existing))
    result = status_for(browser, {"url": "https://youtu.be/new123"})
    assert result["status"] == "saved"
    items = browser.get("/api/video-intelligence/library").json()["items"]
    assert len(items) == 1 and items[0]["identity_state"] == "verified"
    assert items[0]["dataset_source_ids"] == ["dataset1"] and items[0]["local_available"]


def test_invalid_url_fails_clearly(client):
    browser, _ = client
    response = browser.post("/api/video-intelligence/sources/preview", json={"url": "file:///secret"})
    assert response.status_code == 400 and "http or https" in response.json()["detail"]


def test_upload_adds_media_without_job(client, monkeypatch):
    browser, root = client
    monkeypatch.setattr("ideogen_pipeline.ingest.normalize.probe",
                        lambda _: Probe(12, 1920, 1080, 30, False, 0, "h264", True))
    result = browser.post("/api/video-intelligence/sources/upload",
                          files={"file": ("sample.mp4", b"sample video bytes", "video/mp4")},
                          data={"title": "My source", "creator": "Creator"})
    assert result.status_code == 201 and result.json()["status"] == "added"
    item = browser.get("/api/video-intelligence/library").json()["items"][0]
    assert item["local_available"] and not item["metadata_only"]
    assert item["source_title"] == "My source" and item["creator"] == "Creator"
    assert not (root / "missing.db").exists() and not (root / "jobs").exists()
