import json

from fastapi.testclient import TestClient

from backend import server
from ideogen_pipeline.insights import instagram


def test_web_connect_streams_browser_url_then_completion(monkeypatch):
    def connect(app_id, secret, open_browser, on_authorize):
        assert (app_id, secret, open_browser) == ('app', 'private-secret', False)
        on_authorize('https://www.instagram.com/oauth/authorize?state=test')
        return {'username': 'test-user', 'access_token': 'private-token'}

    monkeypatch.setattr(instagram, 'connect', connect)
    response = TestClient(server.app).post('/api/instagram/connect', json={
        'appId': 'app', 'appSecret': 'private-secret',
    })
    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines()]
    assert 'authorization_url' in events[0]
    assert events[1] == {'ok': True, 'username': 'test-user'}
    assert 'private-secret' not in response.text
    assert 'private-token' not in response.text
    routes = [r for r in server.app.routes if getattr(r, 'path', None) == '/api/instagram/connect' and 'POST' in r.methods]
    assert len(routes) == 1


def test_connect_error_does_not_expose_provider_credentials(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('private-secret private-token')

    monkeypatch.setattr(instagram, 'connect', fail)
    response = TestClient(server.app).post('/api/instagram/connect', json={
        'appId': 'app', 'appSecret': 'private-secret',
    })
    assert 'error' in json.loads(response.text)
    assert 'private-secret' not in response.text
    assert 'private-token' not in response.text


def test_missing_credentials_rejected():
    response = TestClient(server.app).post('/api/instagram/connect', json={})
    assert response.status_code == 400


def test_web_sync_route_runs_existing_sync_and_returns_new_media(monkeypatch):
    from ideogen_pipeline.insights import calibration
    monkeypatch.setattr(calibration, 'sync', lambda: {'ok': True, 'new_media': 3})
    response = TestClient(server.app).post('/api/instagram/sync')
    assert response.status_code == 200
    assert response.json() == {'ok': True, 'new_media': 3}
