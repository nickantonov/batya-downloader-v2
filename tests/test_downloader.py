"""Тесты для backend/downloader.py (без сети)."""
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from backend import downloader as dl  # noqa: E402


def test_quality_formats_keys():
    assert set(dl.QUALITY_FORMATS) == {"4k", "1080p", "720p", "480p", "mp3", "best"}
    assert "bestvideo" in dl.QUALITY_FORMATS["1080p"]


def test_is_youtube():
    assert dl._is_youtube("https://www.youtube.com/watch?v=1")
    assert dl._is_youtube("https://youtu.be/abc")
    assert dl._is_youtube("https://music.youtube.com/watch?v=1")
    assert not dl._is_youtube("https://vimeo.com/1")


def test_retryable_error():
    assert dl._retryable_error("HTTP Error 403: Forbidden")
    assert dl._retryable_error("network timeout")
    assert dl._retryable_error("ERROR: Requested format is not available")
    assert not dl._retryable_error("unsupported URL")


def test_human_error_format_unavailable():
    msg = dl._human_error("ERROR: [youtube] abc: Requested format is not available")
    assert "Формат недоступен" in msg


def test_healable_error():
    assert dl._healable_error("incomplete yt-dlp")
    assert dl._healable_error("No video formats found")
    assert not dl._healable_error("network timeout")


def test_human_error_drm():
    msg = dl._human_error("\x1b[31mERROR: DRM protected content\x1b[0m")
    assert "DRM" in msg
    assert "\x1b" not in msg


def test_human_error_mappings():
    assert "заблокировал" in dl._human_error("HTTP Error 403")
    assert "недоступно" in dl._human_error("No video formats found")
    assert "авторизации" in dl._human_error("Please sign in")
    assert "сети" in dl._human_error("Connection reset")
    assert "другое качество" in dl._human_error("Unable to download video")


def test_human_error_fallback_truncated():
    assert dl._human_error("x" * 500) == "x" * 200
    assert dl._human_error("") == "Неизвестная ошибка"


def test_start_download_without_ytdlp(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    events = []
    task_id = dl.start_download(
        "https://example.com/v",
        str(tmp_path),
        "1080p",
        on_error=lambda t, m: events.append(m),
    )
    deadline = time.time() + 3
    task = dl.get_task(task_id)
    while task["status"] != "error" and time.time() < deadline:
        time.sleep(0.02)
        task = dl.get_task(task_id)
    assert task["status"] == "error"
    assert "cancel" not in task
    assert events and "yt-dlp" in events[0]


def test_cancel_unknown_task():
    assert dl.cancel_download("no-such-id") is False


def test_cancel_existing_task(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    task_id = dl.start_download(
        "https://example.com/v",
        str(tmp_path),
        "720p",
    )
    assert dl.cancel_download(task_id) is True
    assert dl.get_task(task_id)["status"] == "cancelled"


def test_enqueue_does_not_start(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    task_id = dl.enqueue_download("https://example.com/q", str(tmp_path), "1080p")
    time.sleep(0.1)
    assert dl.get_task(task_id)["status"] == "queued"
    assert dl.start_task(task_id) is True
    deadline = time.time() + 3
    task = dl.get_task(task_id)
    while task["status"] not in ("error", "done") and time.time() < deadline:
        time.sleep(0.02)
        task = dl.get_task(task_id)
    assert task["status"] == "error"
    assert dl.start_task(task_id) is False


def test_cancel_queued_task(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    task_id = dl.enqueue_download("https://example.com/q2", str(tmp_path), "720p")
    assert dl.cancel_download(task_id) is True
    assert dl.get_task(task_id)["status"] == "cancelled"
    assert dl.start_task(task_id) is False


def test_start_all_queued(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    a = dl.enqueue_download("https://example.com/a", str(tmp_path), "720p")
    b = dl.enqueue_download("https://example.com/b", str(tmp_path), "720p")
    started = dl.start_all_queued()
    assert set(started) >= {a, b}
    deadline = time.time() + 3
    while time.time() < deadline:
        if dl.get_task(a)["status"] == "error" and dl.get_task(b)["status"] == "error":
            break
        time.sleep(0.02)
    assert dl.get_task(a)["status"] == "error"
    assert dl.get_task(b)["status"] == "error"


def test_remove_queued_task(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    task_id = dl.enqueue_download("https://example.com/rm", str(tmp_path), "720p")
    assert dl.remove_download(task_id) is True
    assert dl.get_task(task_id) is None
    assert dl.start_task(task_id) is False
    assert dl.remove_download(task_id) is False


def test_removed_task_not_in_all_tasks(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    task_id = dl.enqueue_download("https://example.com/rm2", str(tmp_path), "720p")
    dl.remove_download(task_id)
    assert all(t["id"] != task_id for t in dl.get_all_tasks())


def test_ffmpeg_path_frozen_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(dl.sys, "frozen", True, raising=False)
    monkeypatch.setattr(dl.sys, "_MEIPASS", str(tmp_path), raising=False)
    assert dl._ffmpeg_path() is None
    (tmp_path / "ffmpeg.exe").write_bytes(b"")
    assert dl._ffmpeg_path() == str(tmp_path / "ffmpeg.exe")


def test_pick_output_file_returns_newest(tmp_path):
    old = tmp_path / "old.mp4"
    old.write_bytes(b"old")
    before = set(dl.os.listdir(tmp_path))
    new = tmp_path / "new.mp4"
    new.write_bytes(b"new")
    assert dl._pick_output_file(str(tmp_path), before) == str(new)
    assert dl._pick_output_file(str(tmp_path), before, "fallback") == str(new)


def test_finish_and_fail_task():
    done = []
    task = {"id": "t1", "url": "https://example.com/v", "status": "downloading", "progress": 0, "filename": ""}
    dl._finish_task(task, lambda t: done.append(t["id"]))
    assert task["status"] == "done"
    assert task["progress"] == 1.0
    assert task["filename"] == task["url"]
    assert done == ["t1"]

    errors = []
    task2 = {"id": "t2", "status": "downloading"}
    dl._fail_task(task2, "boom", lambda t, m: errors.append(m))
    assert task2["status"] == "error"
    assert task2["error"] == "boom"
    assert errors == ["boom"]

    cancelled = {"id": "t3", "status": "cancelled"}
    dl._fail_task(cancelled, "x", lambda t, m: errors.append(m))
    assert cancelled["status"] == "cancelled"
    assert len(errors) == 1


def test_get_all_tasks_hides_cancel(monkeypatch, tmp_path):
    def boom():
        raise ImportError("no yt_dlp")

    monkeypatch.setattr(dl, "_yt", boom)
    dl.start_download("https://example.com/v2", str(tmp_path), "best")
    tasks = dl.get_all_tasks()
    assert tasks
    assert all("cancel" not in t for t in tasks)
