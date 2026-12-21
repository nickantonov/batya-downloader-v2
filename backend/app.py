import os
import sys
import json
import time
import subprocess
import platform
import threading
import queue
from flask import Flask, send_from_directory, request, jsonify, Response

from backend.platforms import detect_platform, is_blocked, is_valid_url, POPULAR_SERVICES, AUDIO_SERVICES
from backend.downloader import (
    get_video_info, start_download, enqueue_download, start_task, start_all_queued,
    cancel_download, remove_download, get_task, get_all_tasks, QUALITY_FORMATS,
)
from backend import self_heal

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR)

_sse_clients = []
_sse_lock = threading.Lock()

_history_lock = threading.Lock()


def _history_file():
    return os.path.join(os.path.expanduser("~"), ".batya_downloader", "history.json")


def _load_history():
    try:
        with open(_history_file(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_history(items):
    try:
        path = _history_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _add_history(task):
    if task.get("status") != "done":
        return
    with _history_lock:
        items = _load_history()
        if any(h.get("id") == task.get("id") for h in items):
            return
        items.insert(0, {
            "id": task.get("id"),
            "url": task.get("url"),
            "filename": task.get("filename") or "",
            "quality": task.get("quality"),
            "output_dir": task.get("output_dir") or "",
            "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        del items[200:]
        _save_history(items)


def _broadcast(msg: dict):
    """Отправляет сообщение всем SSE клиентам."""
    try:
        data = json.dumps(msg, ensure_ascii=False, default=str)
    except Exception:
        return
    with _sse_lock:
        dead = []
        for q in _sse_clients:
            try:
                q.put_nowait(data)
            except Exception:
                dead.append(q)
        for q in dead:
            _sse_clients.remove(q)


@app.after_request
def after_request(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Permissions-Policy"] = "clipboard-read=(), clipboard-write=()"
    return response


@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(FRONTEND_DIR, filename)


@app.route("/api/events")
def api_events():
    q = queue.Queue(maxsize=256)
    with _sse_lock:
        _sse_clients.append(q)

    def generate():
        try:
            while True:
                try:
                    data = q.get(timeout=30)
                    yield f"data: {data}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        except GeneratorExit:
            pass
        finally:
            with _sse_lock:
                if q in _sse_clients:
                    _sse_clients.remove(q)

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/detect", methods=["POST", "OPTIONS"])
def api_detect():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL pustoy"}), 400
    if not is_valid_url(url):
        return jsonify({"error": "Некорректная ссылка"}), 400
    blocked, reason = is_blocked(url)
    if blocked:
        return jsonify({"error": reason, "blocked": True}), 400
    platform = detect_platform(url)
    return jsonify({"platform": platform})


@app.route("/api/analyze", methods=["POST", "OPTIONS"])
def api_analyze():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL pustoy"}), 400
    if not is_valid_url(url):
        return jsonify({"error": "Некорректная ссылка"}), 400
    blocked, reason = is_blocked(url)
    if blocked:
        return jsonify({"error": reason, "blocked": True}), 400
    try:
        info = get_video_info(url)
        platform = detect_platform(url)
        info["platform"] = platform
        return jsonify(info)
    except Exception as e:
        import re
        msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e))[:300]
        return jsonify({"error": msg}), 500


def _task_callbacks():
    def on_progress(task):
        if get_task(task["id"]) is None:
            return
        _broadcast({"type": "progress", "task": {k: v for k, v in task.items() if k != "cancel"}})

    def on_done(task):
        if get_task(task["id"]) is None:
            return
        _add_history(task)
        _broadcast({"type": "done", "task": {k: v for k, v in task.items() if k != "cancel"}})

    def on_error(task, msg):
        if get_task(task["id"]) is None:
            return
        _broadcast({"type": "error", "task_id": task["id"], "error": msg})

    return on_progress, on_done, on_error


def _read_download_payload():
    data = request.get_json(force=True)
    url = data.get("url", "").strip()
    quality = data.get("quality", "1080p")
    output_dir = data.get("output_dir") or os.path.join(os.path.expanduser("~"), "Downloads")
    if quality not in QUALITY_FORMATS:
        quality = "1080p"
    return url, quality, output_dir


@app.route("/api/download", methods=["POST", "OPTIONS"])
def api_download():
    if request.method == "OPTIONS":
        return "", 204
    url, quality, output_dir = _read_download_payload()
    if not url:
        return jsonify({"error": "URL pustoy"}), 400
    on_progress, on_done, on_error = _task_callbacks()
    task_id = start_download(
        url, output_dir, quality,
        on_progress=on_progress,
        on_done=on_done,
        on_error=on_error,
    )
    task = get_task(task_id)
    return jsonify({"task_id": task_id, "task": task})


@app.route("/api/queue/add", methods=["POST", "OPTIONS"])
def api_queue_add():
    if request.method == "OPTIONS":
        return "", 204
    url, quality, output_dir = _read_download_payload()
    if not url:
        return jsonify({"error": "URL pustoy"}), 400
    on_progress, on_done, on_error = _task_callbacks()
    task_id = enqueue_download(
        url, output_dir, quality,
        on_progress=on_progress,
        on_done=on_done,
        on_error=on_error,
    )
    return jsonify({"task_id": task_id, "task": get_task(task_id)})


@app.route("/api/queue/start", methods=["POST", "OPTIONS"])
def api_queue_start():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    task_id = data.get("task_id", "")
    ok = start_task(task_id)
    return jsonify({"ok": ok, "task": get_task(task_id)})


@app.route("/api/queue/start-all", methods=["POST", "OPTIONS"])
def api_queue_start_all():
    if request.method == "OPTIONS":
        return "", 204
    started = start_all_queued()
    return jsonify({"ok": True, "started": started})


@app.route("/api/queue/remove", methods=["POST", "OPTIONS"])
def api_queue_remove():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    task_id = data.get("task_id", "")
    return jsonify({"ok": remove_download(task_id)})


@app.route("/api/history")
def api_history():
    with _history_lock:
        return jsonify(_load_history())


@app.route("/api/history/remove", methods=["POST", "OPTIONS"])
def api_history_remove():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    item_id = data.get("id", "")
    with _history_lock:
        items = [h for h in _load_history() if h.get("id") != item_id]
        _save_history(items)
    return jsonify({"ok": True})


@app.route("/api/history/clear", methods=["POST", "OPTIONS"])
def api_history_clear():
    if request.method == "OPTIONS":
        return "", 204
    with _history_lock:
        _save_history([])
    return jsonify({"ok": True})


@app.route("/api/cancel", methods=["POST", "OPTIONS"])
def api_cancel():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True)
    task_id = data.get("task_id", "")
    ok = cancel_download(task_id)
    return jsonify({"ok": ok})


@app.route("/api/queue")
def api_queue():
    return jsonify(get_all_tasks())


@app.route("/api/qualities")
def api_qualities():
    return jsonify(list(QUALITY_FORMATS.keys()))


@app.route("/api/home")
def api_home():
    return jsonify({"home": os.path.expanduser("~"), "downloads": os.path.join(os.path.expanduser("~"), "Downloads")})


@app.route("/api/open-folder", methods=["POST"])
def api_open_folder():
    data = request.get_json(force=True)
    path = data.get("path", os.path.expanduser("~/Downloads"))
    if not path or not os.path.isdir(path):
        path = os.path.expanduser("~/Downloads")
    try:
        if platform.system() == "Windows":
            subprocess.Popen(["explorer", path])
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/version")
def api_version():
    cur = self_heal.current_version()
    latest = self_heal.get_latest_version()
    return jsonify({"current": cur, "latest": latest, "outdated": self_heal.compare(cur, latest) < 0 if latest else False})


@app.route("/api/self-heal", methods=["POST"])
def api_self_heal():
    _broadcast({"type": "heal_status", "status": "updating", "message": "Обновляю yt-dlp..."})
    def status_cb(msg):
        _broadcast({"type": "heal_status", "status": "updating", "message": msg})
    try:
        new_ver = self_heal.update_yt_dlp(status_cb=status_cb)
        if new_ver:
            _broadcast({"type": "heal_status", "status": "done", "message": f"yt-dlp обновлён до {new_ver}"})
            return jsonify({"ok": True, "version": new_ver})
        else:
            _broadcast({"type": "heal_status", "status": "error", "message": "Не удалось обновить"})
            return jsonify({"ok": False, "error": "update failed"}), 500
    except Exception as e:
        _broadcast({"type": "heal_status", "status": "error", "message": str(e)})
        return jsonify({"ok": False, "error": str(e)}), 500
