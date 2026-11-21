"""OAuth callback must be listening before opening the user's browser."""
import urllib.parse

import httpx

from ideogen_pipeline.insights import instagram


def test_callback_ready_before_browser_and_port_reusable(monkeypatch):
    monkeypatch.setattr(instagram, 'CALLBACK_PORT', 0)
    original_server = instagram.http.server.HTTPServer
    addresses = []

    def server(*args, **kwargs):
        instance = original_server(*args, **kwargs)
        addresses.append(instance.server_address)
        return instance

    monkeypatch.setattr(instagram.http.server, 'HTTPServer', server)

    def approve():
        host, port = addresses[-1]
        # Unrelated requests must not abort the pending authorization.
        wrong = httpx.get(f'http://{host}:{port}/callback?state=wrong&code=bad')
        assert wrong.status_code == 400
        response = httpx.get(f'http://{host}:{port}/callback?state=expected&code=approved')
        assert response.status_code == 200

    for _ in range(2):
        result = instagram._wait_for_callback('expected', timeout_sec=1, on_ready=approve)
        assert result.code == 'approved'
        assert result.error is None


def test_remote_browser_handoff_does_not_open_server_browser(monkeypatch):
    urls = []

    def wait(state, on_ready):
        on_ready()
        assert urllib.parse.parse_qs(urllib.parse.urlparse(urls[0]).query)['state'] == [state]
        return instagram.CallbackResult(error='denied')

    def unexpected_browser(*args):
        raise AssertionError('Server browser must not open')

    monkeypatch.setattr(instagram, '_wait_for_callback', wait)
    monkeypatch.setattr(instagram.webbrowser, 'open', unexpected_browser)
    import pytest
    with pytest.raises(instagram.IgError, match='denied'):
        instagram.connect('app-id', 'secret', open_browser=False, on_authorize=urls.append)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(urls[0]).query)
    assert query['redirect_uri'] == ['http://localhost:8137/callback']
    assert 'secret' not in urls[0]


def test_https_tunnel_redirect(monkeypatch):
    monkeypatch.setenv('IDEOGEN_INSTAGRAM_REDIRECT_URI', 'https://example.ngrok-free.app/callback')
    assert instagram.redirect_uri() == 'https://example.ngrok-free.app/callback'


def test_unsafe_tunnel_redirect_rejected(monkeypatch):
    import pytest
    for address in ('http://example.com/callback', 'https://user:secret@example.com/callback',
                    'https://example.com/other', 'https://example.com/callback?secret=value'):
        monkeypatch.setenv('IDEOGEN_INSTAGRAM_REDIRECT_URI', address)
        with pytest.raises(instagram.IgError):
            instagram.redirect_uri()


def test_tunnel_uri_identical_in_authorization_and_token_exchange(monkeypatch):
    address = 'https://example.ngrok-free.app/callback'
    monkeypatch.setenv('IDEOGEN_INSTAGRAM_REDIRECT_URI', address)
    urls = []

    def wait(state, on_ready):
        on_ready()
        # A configuration change during approval must not change the token request.
        monkeypatch.setenv('IDEOGEN_INSTAGRAM_REDIRECT_URI', 'https://other.example/callback')
        return instagram.CallbackResult(code='test-code')

    class Response:
        status_code = 200
        def __init__(self, data):
            self.data = data
        def json(self):
            return self.data

    def post(url, data, timeout):
        assert data['redirect_uri'] == address
        return Response({'access_token': 'test-short-token'})

    def get(url, params, timeout):
        if url.endswith('/access_token'):
            return Response({'access_token': 'test-long-token'})
        return Response({'user_id': '123', 'username': 'test'})

    monkeypatch.setattr(instagram, '_wait_for_callback', wait)
    monkeypatch.setattr(instagram.httpx, 'post', post)
    monkeypatch.setattr(instagram.httpx, 'get', get)
    monkeypatch.setattr(instagram, 'save_connection', lambda data: None)
    instagram.connect('app', 'test-secret', open_browser=False, on_authorize=urls.append)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(urls[0]).query)
    assert query['redirect_uri'] == [address]
