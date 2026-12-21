"""Тесты для Flask API (backend/app.py) без сети."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import pytest  # noqa: E402

import backend.app as appmod  # noqa: E402


@pytest.fixture
def client():
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def test_index_html(client):
    resp = client.get("/")
    assert resp.status_code == 200


def test_security_headers(client):
    resp = client.get("/api/qualities")
    assert resp.headers["Permissions-Policy"] == "clipboard-read=(), clipboard-write=()"
    assert resp.headers["Access-Control-Allow-Origin"] == "*"


def test_detect_ok(client):
    resp = client.post("/api/detect", json={"url": "https://www.youtube.com/watch?v=1"})
    assert resp.status_code == 200
    assert resp.get_json()["platform"]["name"] == "YouTube"


def test_detect_empty(client):
    resp = client.post("/api/detect", json={"url": "  "})
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "URL pustoy"


def test_detect_invalid(client):
    resp = client.post("/api/detect", json={"url": "not a url"})
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Некорректная ссылка"


def test_detect_blocked(client):
    resp = client.post("/api/detect", json={"url": "https://vk.com/video-1"})
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["blocked"] is True


def test_qualities(client):
    resp = client.get("/api/qualities")
    assert resp.status_code == 200
    assert "1080p" in resp.get_json()
    assert "mp3" in resp.get_json()


def test_home(client):
    resp = client.get("/api/home")
    body = resp.get_json()
    assert "home" in body and "downloads" in body


def test_queue(client):
    resp = client.get("/api/queue")
    assert resp.status_code == 200
    assert isinstance(resp.get_json(), list)


def test_analyze_mocked(client, monkeypatch):
    monkeypatch.setattr(
        appmod,
        "get_video_info",
        lambda url: {"title": "Test video", "formats": []},
    )
    resp = client.post("/api/analyze", json={"url": "https://youtube.com/watch?v=1"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["title"] == "Test video"
    assert body["platform"]["name"] == "YouTube"


def test_analyze_error_strips_ansi(client, monkeypatch):
    def fail(url):
        raise RuntimeError("\x1b[31mboom\x1b[0m")

    monkeypatch.setattr(appmod, "get_video_info", fail)
    resp = client.post("/api/analyze", json={"url": "https://youtube.com/watch?v=1"})
    assert resp.status_code == 500
    assert resp.get_json()["error"] == "boom"


def test_download_mocked(client, monkeypatch):
    captured = {}

    def fake_start(url, output_dir, quality, on_progress=None, on_done=None, on_error=None):
        captured["quality"] = quality
        captured["url"] = url
        return "task-1"

    monkeypatch.setattr(appmod, "start_download", fake_start)
    monkeypatch.setattr(appmod, "get_task", lambda tid: {"id": tid, "status": "queued"})
    resp = client.post(
        "/api/download",
        json={"url": "https://youtube.com/watch?v=1", "quality": "unknown"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["task_id"] == "task-1"
    assert captured["quality"] == "1080p"


def test_download_empty_url(client):
    resp = client.post("/api/download", json={"url": ""})
    assert resp.status_code == 400


def test_queue_add_mocked(client, monkeypatch):
    captured = {}

    def fake_enqueue(url, output_dir, quality, on_progress=None, on_done=None, on_error=None):
        captured["quality"] = quality
        return "q-1"

    monkeypatch.setattr(appmod, "enqueue_download", fake_enqueue)
    monkeypatch.setattr(appmod, "get_task", lambda tid: {"id": tid, "status": "queued"})
    resp = client.post(
        "/api/queue/add",
        json={"url": "https://youtube.com/watch?v=1", "quality": "bad"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["task_id"] == "q-1"
    assert resp.get_json()["task"]["status"] == "queued"
    assert captured["quality"] == "1080p"


def test_queue_add_empty_url(client):
    resp = client.post("/api/queue/add", json={"url": ""})
    assert resp.status_code == 400


def test_queue_start_mocked(client, monkeypatch):
    monkeypatch.setattr(appmod, "start_task", lambda tid: tid == "q-1")
    monkeypatch.setattr(appmod, "get_task", lambda tid: {"id": tid, "status": "downloading"})
    resp = client.post("/api/queue/start", json={"task_id": "q-1"})
    assert resp.get_json()["ok"] is True
    assert resp.get_json()["task"]["status"] == "downloading"
    resp = client.post("/api/queue/start", json={"task_id": "q-2"})
    assert resp.get_json()["ok"] is False


def test_queue_start_all_mocked(client, monkeypatch):
    monkeypatch.setattr(appmod, "start_all_queued", lambda: ["a", "b"])
    resp = client.post("/api/queue/start-all")
    assert resp.get_json() == {"ok": True, "started": ["a", "b"]}


def test_queue_remove_mocked(client, monkeypatch):
    monkeypatch.setattr(appmod, "remove_download", lambda tid: tid == "q-1")
    assert client.post("/api/queue/remove", json={"task_id": "q-1"}).get_json() == {"ok": True}
    assert client.post("/api/queue/remove", json={"task_id": "q-2"}).get_json() == {"ok": False}


def test_history_persisted(client, monkeypatch, tmp_path):
    hist_file = tmp_path / "history.json"
    monkeypatch.setattr(appmod, "_history_file", lambda: str(hist_file))

    task = {
        "id": "h1", "url": "https://youtube.com/watch?v=1", "filename": "C:\\out\\v.mp4",
        "quality": "1080p", "output_dir": "C:\\out", "status": "done",
    }
    appmod._add_history(task)
    appmod._add_history(task)
    items = client.get("/api/history").get_json()
    assert len(items) == 1
    assert items[0]["id"] == "h1"
    assert items[0]["filename"] == "C:\\out\\v.mp4"

    resp = client.post("/api/history/remove", json={"id": "h1"})
    assert resp.get_json() == {"ok": True}
    assert client.get("/api/history").get_json() == []

    appmod._add_history(task)
    client.post("/api/history/clear")
    assert client.get("/api/history").get_json() == []


def test_add_history_ignores_not_done(monkeypatch, tmp_path):
    hist_file = tmp_path / "history.json"
    monkeypatch.setattr(appmod, "_history_file", lambda: str(hist_file))
    appmod._add_history({"id": "x", "url": "u", "status": "downloading"})
    assert not hist_file.exists()


def test_applog_writes(monkeypatch, tmp_path):
    from backend import applog

    log_file = tmp_path / "batya.log"
    monkeypatch.setattr(applog, "log_path", lambda: str(log_file))
    applog.log("hello")
    applog.log("world")
    text = log_file.read_text(encoding="utf-8")
    assert "hello" in text and "world" in text


def test_cancel_mocked(client, monkeypatch):
    monkeypatch.setattr(appmod, "cancel_download", lambda tid: tid == "abc")
    assert client.post("/api/cancel", json={"task_id": "abc"}).get_json() == {"ok": True}
    assert client.post("/api/cancel", json={"task_id": "xyz"}).get_json() == {"ok": False}


def test_open_folder_mocked(client, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(appmod.subprocess, "Popen", lambda args: calls.append(args))
    resp = client.post("/api/open-folder", json={"path": str(tmp_path)})
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}
    assert calls and calls[0][1] == str(tmp_path)


def test_version_mocked(client, monkeypatch):
    monkeypatch.setattr(appmod.self_heal, "current_version", lambda: "2026.01.01")
    monkeypatch.setattr(appmod.self_heal, "get_latest_version", lambda: "2026.02.01")
    resp = client.get("/api/version")
    assert resp.get_json() == {"current": "2026.01.01", "latest": "2026.02.01", "outdated": True}
