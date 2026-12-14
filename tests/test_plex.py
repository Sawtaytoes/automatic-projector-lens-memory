import logging

import requests

from lens_memory.plex import PlexClient

TOKEN = "test-token-abc123"
XML = '<MediaContainer><Video><Media><Part file="/media/Movies/X.mkv"/></Media></Video></MediaContainer>'


class FakeResponse:
    def __init__(self, text=XML, error=None):
        self.text = text
        self._error = error

    def raise_for_status(self):
        if self._error:
            raise self._error


def test_token_is_sent_as_header_not_query(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(requests, "get", fake_get)
    client = PlexClient("https://plex.example.com:32400/", TOKEN)

    assert client.get_media_file_path("123") == "/media/Movies/X.mkv"
    url, kwargs = calls[0]
    assert url == "https://plex.example.com:32400/library/metadata/123"
    assert TOKEN not in url
    assert "params" not in kwargs
    assert kwargs["headers"] == {"X-Plex-Token": TOKEN}


def test_real_request_url_has_no_token(monkeypatch):
    # Build the request the way requests does, without sending it.
    sent = []

    def fake_send(self, request, **kwargs):
        sent.append(request)
        raise requests.ConnectionError(f"Max retries exceeded with url: {request.path_url}")

    monkeypatch.setattr(requests.Session, "send", fake_send)
    client = PlexClient("https://plex.example.com:32400", TOKEN)

    assert client.get_media_file_path("123") is None
    assert TOKEN not in sent[0].url
    assert sent[0].headers["X-Plex-Token"] == TOKEN


def test_failure_log_never_contains_token(monkeypatch, caplog):
    # Even an error message that repeats the token must not reach the log.
    error = requests.HTTPError(f"401 Client Error for url: https://plex/x?X-Plex-Token={TOKEN}")
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: FakeResponse(error=error))
    client = PlexClient("https://plex.example.com:32400", TOKEN)

    with caplog.at_level(logging.DEBUG):
        assert client.get_media_file_path("123") is None

    assert "rating_key=123 failed" in caplog.text
    assert TOKEN not in caplog.text
    assert "<redacted>" in caplog.text
