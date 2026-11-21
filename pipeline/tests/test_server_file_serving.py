"""Public file roots, SPA fallbacks and endpoint dispatch without job startup."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.path_safety import file_within, is_relative_file_path


@pytest.mark.parametrize("path", ["../secret", "nested/../../secret", "/etc/passwd", "\\secret", "a\x00b", "", ".", "./"])
def test_unsafe_paths_have_no_file_resolution(tmp_path, path):
    assert not is_relative_file_path(path)
    assert file_within(tmp_path, path) is None


def test_root_aliases_are_supported_but_escaping_file_symlinks_are_not(tmp_path):
    root = tmp_path / "files"
    root.mkdir()
    (root / "clip.mp4").write_bytes(b"clip")
    alias = tmp_path / "root-alias"
    alias.symlink_to(root, target_is_directory=True)
    assert file_within(alias, "clip.mp4") == root / "clip.mp4"
    secret = tmp_path / "secret.txt"
    secret.write_text("private")
    (root / "escape.txt").symlink_to(secret)
    assert file_within(root, "escape.txt") is None
    assert file_within(root, ".") is None


@pytest.fixture
def serving(tmp_path, monkeypatch):
    from backend import server
    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    (repo / "backend").mkdir(parents=True)
    dist = repo / "app" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("SPA shell")
    (dist / "asset.js").write_text("static asset")
    monkeypatch.setattr(server, "_home", lambda: home)
    monkeypatch.setattr(server, "BACKEND_DIR", repo / "backend")
    jobs = {}
    monkeypatch.setattr(server.queue, "get_job", lambda job_id: jobs.get(job_id))
    # Mount only file-serving functions: production startup recovers real jobs.
    app = FastAPI()
    app.add_api_route("/media/{path:path}", server.serve_media)
    app.add_exception_handler(404, server.custom_404_handler)
    return TestClient(app), home, repo, jobs


def test_media_job_and_gold_roots_preserve_existing_delivery(serving, tmp_path):
    client, home, repo, jobs = serving
    (home / "clip.mp4").write_bytes(b"home clip")
    assert client.get("/media/clip.mp4").content == b"home clip"
    (home / "source.mkv").write_bytes(b"cached source")
    assert client.get("/media/source.mkv").content == b"cached source"
    job = tmp_path / "external-job"
    job.mkdir()
    (job / "render.mp4").write_bytes(b"external job clip")
    jobs["j1"] = SimpleNamespace(dir=job)
    assert client.get("/media/jobs/j1/render.mp4").content == b"external job clip"
    archive = tmp_path / "gold-archive"
    archive.mkdir()
    (archive / "reference.mp4").write_bytes(b"reference")
    (repo / "gold").symlink_to(archive, target_is_directory=True)
    assert client.get("/media/gold/reference.mp4").content == b"reference"


def test_missing_media_and_api_stay_404_while_spa_and_assets_work(serving):
    client, _, _, _ = serving
    assert client.get("/media/missing.mp4").status_code == 404
    assert client.get("/api/unknown").status_code == 404
    assert client.get("/asset.js").text == "static asset"
    assert client.get("/dashboard").text == "SPA shell"


@pytest.mark.parametrize("extension,public", [
    (".ass", True), (".cmd", False), (".jpg", True), (".json", True),
    (".mkv", True), (".mp4", True), (".npy", False), (".png", True), (".wav", True),
    (".m4a", True), (".webp", True),
])
def test_job_artifact_extensions_preserve_media_and_reject_internal_files(serving, extension, public):
    """Includes every extension in the real job inventory, plus supported delivery formats."""
    client, home, _, _ = serving
    job = home / "jobs" / "j1"
    job.mkdir(parents=True)
    payload = b"fixture media bytes"
    (job / ("artifact" + extension)).write_bytes(payload)
    response = client.get("/media/jobs/j1/artifact" + extension)
    assert response.status_code == (200 if public else 404)
    if public:
        assert response.content == payload


def test_home_credentials_are_private_while_job_transcripts_remain_public(serving):
    client, home, _, _ = serving
    for name in ("secrets.json", "instagram.json", "db.sqlite3", ".env"):
        (home / name).write_text("private configuration")
        response = client.get("/media/" + name)
        assert response.status_code == 404
        assert "private configuration" not in response.text
    (home / "private-alias.mp4").symlink_to(home / "secrets.json")
    assert client.get("/media/private-alias.mp4").status_code == 404
    job = home / "jobs" / "j1"
    job.mkdir(parents=True)
    (job / "asr.json").write_text('{"segments": []}')
    assert client.get("/media/jobs/j1/asr.json").json() == {"segments": []}


def test_encoded_traversal_and_escaping_symlinks_never_serve_private_bytes(serving, tmp_path):
    client, home, repo, _ = serving
    private = tmp_path / "secret.txt"
    private.write_text("private bytes")
    (home / "escape.txt").symlink_to(private)
    (repo / "app" / "dist" / "escape.txt").symlink_to(private)
    for path in ("/media/..%2Fsecret.txt", "/media/escape.txt", "/..%2Fsecret.txt", "/escape.txt"):
        response = client.get(path)
        assert response.text != "private bytes"
        if path != "/escape.txt":
            assert response.status_code == 404


def test_instagram_overview_has_one_handler_and_keeps_the_calibration_contract(monkeypatch):
    from backend import server
    from ideogen_pipeline.insights import calibration
    matches = [r for r in server.app.routes if getattr(r, "path", None) == "/api/instagram/overview"]
    assert len(matches) == 1
    expected = {"connected": False, "linked": [], "unlinked": []}
    monkeypatch.setattr(calibration, "overview", lambda: expected)
    app = FastAPI()
    app.add_api_route("/overview", matches[0].endpoint)
    assert TestClient(app).get("/overview").json() == expected
