"""Тесты для backend/self_heal.py (без сети)."""
import io
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from backend import self_heal  # noqa: E402


class _FakeResp:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_compare():
    assert self_heal.compare("2026.01.01", "2026.02.01") == -1
    assert self_heal.compare("2026.02.01", "2026.01.01") == 1
    assert self_heal.compare("2026.01.01", "2026.01.01") == 0


def test_current_version_nonempty():
    ver = self_heal.current_version()
    assert isinstance(ver, str) and ver


def test_wheel_url_picks_wheel(monkeypatch):
    payload = {
        "urls": [
            {"filename": "yt_dlp-1.0.tar.gz", "url": "https://example.com/a.tar.gz"},
            {"filename": "yt_dlp-1.0-py3-none-any.whl", "url": "https://example.com/a.whl"},
        ]
    }

    def fake_urlopen(req, timeout=0):
        return _FakeResp(json.dumps(payload).encode())

    monkeypatch.setattr(self_heal.urllib.request, "urlopen", fake_urlopen)
    assert self_heal._wheel_url("1.0") == "https://example.com/a.whl"


def test_wheel_url_none_on_error(monkeypatch):
    def fake_urlopen(req, timeout=0):
        raise OSError("offline")

    monkeypatch.setattr(self_heal.urllib.request, "urlopen", fake_urlopen)
    assert self_heal._wheel_url("1.0") is None


def test_update_returns_none_when_no_latest(monkeypatch):
    monkeypatch.setattr(self_heal, "get_latest_version", lambda: None)
    assert self_heal.update_yt_dlp() is None


def test_update_returns_none_when_no_wheel(monkeypatch):
    monkeypatch.setattr(self_heal, "get_latest_version", lambda: "1.0")
    monkeypatch.setattr(self_heal, "_wheel_url", lambda v: None)
    assert self_heal.update_yt_dlp() is None
