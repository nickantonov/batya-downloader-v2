"""Тесты для backend/platforms.py."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from backend.platforms import detect_platform, is_blocked, is_valid_url  # noqa: E402


def test_detect_youtube():
    info = detect_platform("https://www.youtube.com/watch?v=abc123")
    assert info["name"] == "YouTube"
    assert info["icon"] == "youtube"


def test_detect_youtube_shorts():
    info = detect_platform("https://www.youtube.com/shorts/abc123")
    assert info["name"] == "YouTube Shorts"


def test_detect_without_scheme():
    info = detect_platform("tiktok.com/@user/video/1")
    assert info["name"] == "TikTok"


def test_detect_likee():
    info = detect_platform("https://likee.com/video/1")
    assert info["name"] == "Likee"


def test_detect_does_not_strip_leading_w():
    info = detect_platform("https://wix.com/site")
    assert info["name"] == "wix.com"


def test_detect_unknown_returns_host():
    info = detect_platform("https://example.org/page")
    assert info["name"] == "example.org"
    assert info["icon"] == "globe"


def test_is_blocked_vk():
    blocked, reason = is_blocked("https://www.vk.com/video-1")
    assert blocked is True
    assert "vk.com" in reason


def test_is_blocked_wink():
    blocked, _ = is_blocked("https://wink.rt.ru/movie/1")
    assert blocked is True


def test_is_blocked_yandex_video_path():
    blocked, _ = is_blocked("https://yandex.ru/video/preview/1")
    assert blocked is True


def test_is_not_blocked_youtube():
    blocked, reason = is_blocked("https://www.youtube.com/watch?v=abc")
    assert blocked is False
    assert reason == ""


def test_is_valid_url():
    assert is_valid_url("https://youtube.com/watch?v=1")
    assert is_valid_url("www.example.com/page")
    assert is_valid_url("example.com")
    assert not is_valid_url("")
    assert not is_valid_url("   ")
    assert not is_valid_url("not a url")
