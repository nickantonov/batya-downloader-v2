import os
import sys
import time
import uuid
import threading
import json
import socket

from backend.applog import log as _file_log

# Таймаут по умолчанию для сетевых операций (30 сек)
socket.setdefaulttimeout(30)


def _yt():
    """Ленивый импорт yt-dlp (для подмены через self_heal)."""
    import yt_dlp
    return yt_dlp


def _ffmpeg_path():
    if getattr(sys, "frozen", False):
        bundled = os.path.join(sys._MEIPASS, "ffmpeg.exe")
        return bundled if os.path.isfile(bundled) else None
    bin_ff = os.path.join(os.path.dirname(os.path.dirname(__file__)), "bin", "ffmpeg.exe")
    if os.path.isfile(bin_ff):
        return bin_ff
    return None


YT_CLIENT_FALLBACKS = ["android", "android_vr", "tv_embedded", "default"]

QUALITY_FORMATS = {
    "4k":    "bestvideo[height<=2160][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=2160]+bestaudio/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best",
    "720p":  "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best",
    "480p":  "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best",
    "mp3":   "bestaudio/best",
    "best":  "bestvideo+bestaudio/best",
}


def _is_youtube(url: str) -> bool:
    low = url.lower()
    return "youtube.com" in low or "youtu.be" in low


def _retryable_error(msg: str) -> bool:
    low = msg.lower()
    return any(k in low for k in [
        "403", "forbidden", "unable to download", "no video formats",
        "requested format is not available", "format is not available",
        "video unavailable", "sign in", "bot", "network", "connection",
        "urlopen", "http error", "incomplete",
    ])


def _healable_error(msg: str) -> bool:
    low = msg.lower()
    return any(k in low for k in [
        "403", "forbidden", "unable to download", "no video formats",
        "sign in", "bot", "incomplete yt-dlp",
    ])


def _human_error(msg: str) -> str:
    import re
    msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)
    low = msg.lower()
    if "drm" in low:
        return "Этот контент защищён DRM и не может быть скачан."
    if "403" in low or "forbidden" in low:
        return "YouTube заблокировал запрос. Попробуйте позже."
    if "no video formats" in low:
        return "Видео недоступно или является приватным."
    if "requested format is not available" in low or "format is not available" in low:
        return "Формат недоступен для этого видео. Попробуйте другое качество."
    if "sign in" in low:
        return "Видео требует авторизации на платформе."
    if "network" in low or "connection" in low:
        return "Ошибка сети. Проверьте подключение к интернету."
    if "unable to download" in low:
        return "Не удалось скачать. Попробуйте другое качество."
    return msg[:200] if msg else "Неизвестная ошибка"


def get_video_info(url: str) -> dict:
    """Извлекает информацию о видео (название, обложка, длительность, форматы)."""
    yt = _yt()
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }
    if _ffmpeg_path():
        ydl_opts["ffmpeg_location"] = os.path.dirname(_ffmpeg_path())

    with yt.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    formats_list = []
    if "formats" in info:
        seen = set()
        for f in info["formats"]:
            h = f.get("height")
            ext = f.get("ext", "")
            key = f"{h}p_{ext}"
            if h and key not in seen and f.get("vcodec") != "none":
                seen.add(key)
                formats_list.append({
                    "height": h,
                    "ext": ext,
                    "fps": f.get("fps", 30),
                    "vcodec": f.get("vcodec", ""),
                    "acodec": f.get("acodec", ""),
                    "filesize": f.get("filesize") or f.get("filesize_approx"),
                })
    formats_list.sort(key=lambda x: x.get("height", 0), reverse=True)

    audio_only = info.get("acodec") != "none" and info.get("vcodec") == "none"

    return {
        "title": info.get("title", "Unknown"),
        "thumbnail": info.get("thumbnail", ""),
        "duration": info.get("duration", 0),
        "duration_string": info.get("duration_string", ""),
        "uploader": info.get("uploader", ""),
        "view_count": info.get("view_count", 0),
        "like_count": info.get("like_count", 0),
        "upload_date": info.get("upload_date", ""),
        "description": (info.get("description") or "")[:300],
        "formats": formats_list[:20],
        "audio_only": audio_only,
    }


_tasks = {}
_tasks_lock = threading.Lock()
_callbacks = {}


def _create_task(url, output_dir, quality, task_id=None):
    if not task_id:
        task_id = str(uuid.uuid4())[:8]

    cancel_event = threading.Event()
    task = {
        "id": task_id,
        "url": url,
        "output_dir": output_dir,
        "quality": quality,
        "status": "queued",
        "progress": 0,
        "speed": "",
        "eta": "",
        "filename": "",
        "cancel": cancel_event,
    }
    with _tasks_lock:
        _tasks[task_id] = task
    return task_id


def _launch_task(task_id):
    with _tasks_lock:
        task = _tasks.get(task_id)
        if not task or task["status"] != "queued":
            return False
        task["status"] = "downloading"
        on_progress, on_done, on_error = _callbacks.get(task_id, (None, None, None))
    t = threading.Thread(target=_download_worker, args=(task, on_progress, on_done, on_error), daemon=True)
    t.start()
    return True


def start_download(url, output_dir, quality, task_id=None, on_progress=None, on_done=None, on_error=None):
    """Создаёт задачу и сразу запускает скачивание. Возвращает task_id."""
    task_id = _create_task(url, output_dir, quality, task_id)
    _callbacks[task_id] = (on_progress, on_done, on_error)
    _launch_task(task_id)
    return task_id


def enqueue_download(url, output_dir, quality, task_id=None, on_progress=None, on_done=None, on_error=None):
    """Добавляет задачу в очередь без запуска. Возвращает task_id."""
    task_id = _create_task(url, output_dir, quality, task_id)
    _callbacks[task_id] = (on_progress, on_done, on_error)
    return task_id


def start_task(task_id: str) -> bool:
    """Запускает задачу из очереди. Возвращает True, если задача запущена."""
    return _launch_task(task_id)


def start_all_queued() -> list:
    """Запускает все задачи в статусе queued. Возвращает список запущенных id."""
    with _tasks_lock:
        ids = [tid for tid, t in _tasks.items() if t["status"] == "queued"]
    return [tid for tid in ids if _launch_task(tid)]


def cancel_download(task_id: str) -> bool:
    with _tasks_lock:
        task = _tasks.get(task_id)
    if task:
        task["cancel"].set()
        task["status"] = "cancelled"
        return True
    return False


def remove_download(task_id: str) -> bool:
    """Удаляет задачу из очереди (активную — предварительно отменяет)."""
    with _tasks_lock:
        task = _tasks.pop(task_id, None)
    if not task:
        return False
    task["removed"] = True
    task["cancel"].set()
    if task.get("status") not in ("done", "error"):
        task["status"] = "cancelled"
    _callbacks.pop(task_id, None)
    return True


def get_task(task_id: str) -> dict:
    with _tasks_lock:
        t = _tasks.get(task_id)
    if not t:
        return None
    return {k: v for k, v in t.items() if k != "cancel"}


def get_all_tasks() -> list:
    with _tasks_lock:
        return [{k: v for k, v in t.items() if k != "cancel"} for t in _tasks.values()]


def _pick_output_file(output_dir, before_files, current=""):
    try:
        new_files = [
            os.path.join(output_dir, name)
            for name in os.listdir(output_dir)
            if name not in before_files and os.path.isfile(os.path.join(output_dir, name))
        ]
    except Exception:
        new_files = []
    if new_files:
        new_files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return new_files[0]
    return current or ""


def _finish_task(task, on_done):
    if task["status"] in ("done", "cancelled", "error"):
        return
    task["status"] = "done"
    task["progress"] = 1.0
    task["speed"] = "Завершено"
    task["eta"] = ""
    if not task.get("filename"):
        task["filename"] = task["url"]
    _file_log(f"DONE id={task['id']} url={task.get('url')} file={task.get('filename')}")
    if on_done:
        on_done(task)


def _fail_task(task, msg, on_error):
    if task["status"] == "cancelled":
        return
    task["status"] = "error"
    task["error"] = msg
    _file_log(f"FAIL id={task['id']} url={task.get('url')} quality={task.get('quality')} msg={msg}")
    if on_error:
        on_error(task, msg)


def _download_worker(task, on_progress, on_done, on_error):
    url = task["url"]
    output_dir = task["output_dir"]
    quality = task["quality"]
    cancel = task["cancel"]

    if cancel.is_set() or task.get("removed"):
        task["status"] = "cancelled"
        return

    try:
        os.makedirs(output_dir, exist_ok=True)
    except Exception as e:
        print(f"[Batya] Ошибка создания папки: {e}", flush=True)
        _fail_task(task, str(e), on_error)
        return

    before_files = set()
    try:
        before_files = set(os.listdir(output_dir))
    except Exception:
        pass

    task["status"] = "downloading"
    task["progress"] = 0
    if on_progress:
        on_progress(task)

    print(f"[Batya] Начинаю скачивание: {url} | quality={quality} | dir={output_dir}", flush=True)
    _file_log(f"START id={task['id']} url={url} quality={quality} dir={output_dir} frozen={getattr(sys, 'frozen', False)} ffmpeg={_ffmpeg_path()}")

    def progress_hook(d):
        if cancel.is_set() or task.get("removed"):
            raise Exception("cancelled")
        status = d.get("status", "")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            if total > 0:
                pct = downloaded / total
                task["progress"] = round(pct, 3)
            speed = d.get("speed")
            if speed:
                if speed > 1_048_576:
                    task["speed"] = f"{speed / 1_048_576:.1f} MB/s"
                else:
                    task["speed"] = f"{speed / 1024:.0f} KB/s"
            eta = d.get("eta")
            if eta:
                m, s = divmod(int(eta), 60)
                task["eta"] = f"{m:02d}:{s:02d}"
            if on_progress:
                on_progress(task)
        elif status == "finished":
            task["progress"] = 1.0
            if on_progress:
                on_progress(task)

    def postprocessor_hook(d):
        if d.get("status") == "finished" and (d.get("filepath") or d.get("filename")):
            task["filename"] = d.get("filepath") or d.get("filename") or ""

    try:
        yt = _yt()
    except Exception as e:
        print(f"[Batya] yt-dlp не найден: {e}", flush=True)
        _fail_task(task, "yt-dlp не установлен", on_error)
        return

    fmt = QUALITY_FORMATS.get(quality, QUALITY_FORMATS["1080p"])
    is_mp3 = quality == "mp3"

    ydl_opts = {
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "format": fmt,
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "quiet": True,
        "no_warnings": True,
    }

    if is_mp3:
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        ydl_opts["merge_output_format"] = "mp4"

    ffpath = _ffmpeg_path()
    if ffpath:
        ydl_opts["ffmpeg_location"] = os.path.dirname(ffpath)

    def mark_done():
        task["filename"] = _pick_output_file(output_dir, before_files, task.get("filename", ""))
        _finish_task(task, on_done)

    try:
        if _is_youtube(url):
            ok = _try_with_clients(
                yt, url, ydl_opts, cancel, task, on_progress, on_done, on_error,
                output_dir=output_dir, before_files=before_files,
            )
            if ok:
                mark_done()
        else:
            try:
                print(f"[Batya] Скачиваю (не-YouTube): {url}", flush=True)
                with yt.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                print(f"[Batya] Скачивание завершено: {url}", flush=True)
                mark_done()
            except Exception as e:
                msg = str(e)
                print(f"[Batya] Ошибка скачивания: {msg[:200]}", flush=True)
                _file_log(f"ERROR id={task['id']} raw={msg[:800]}")
                if cancel.is_set() or task.get("removed"):
                    task["status"] = "cancelled"
                    return
                if _retryable_error(msg):
                    time.sleep(4)
                    try:
                        with yt.YoutubeDL(ydl_opts) as ydl:
                            ydl.download([url])
                        mark_done()
                    except Exception as e2:
                        if cancel.is_set() or task.get("removed"):
                            task["status"] = "cancelled"
                            return
                        _try_heal(
                            msg, url, ydl_opts, cancel, task, on_progress, on_done, on_error,
                            output_dir=output_dir, before_files=before_files,
                        )
                        return
                else:
                    _fail_task(task, _human_error(msg), on_error)
    except Exception as e:
        print(f"[Batya] Критическая ошибка в worker: {e}", flush=True)
        _fail_task(task, str(e)[:200], on_error)
        return

    if task["status"] not in ("done", "cancelled", "error"):
        mark_done()


def _try_with_clients(yt, url, ydl_opts, cancel, task, on_progress, on_done, on_error,
                      output_dir=None, before_files=None):
    last_msg = ""
    for i, client in enumerate(YT_CLIENT_FALLBACKS):
        if cancel.is_set():
            task["status"] = "cancelled"
            return False
        opts = dict(ydl_opts)
        opts["extractor_args"] = {"youtube": {"player_client": [client]}}
        print(f"[Batya] YouTube: пробуем клиент [{i+1}/{len(YT_CLIENT_FALLBACKS)}]: {client}", flush=True)
        try:
            with yt.YoutubeDL(opts) as ydl:
                ydl.download([url])
            print(f"[Batya] YouTube: успешно через клиент {client}", flush=True)
            return True
        except Exception as e:
            msg = str(e)
            last_msg = msg
            print(f"[Batya] YouTube: клиент {client} не сработал: {msg[:150]}", flush=True)
            _file_log(f"CLIENT_FAIL id={task['id']} client={client} raw={msg[:500]}")
            if not _retryable_error(msg):
                break
            continue

    if cancel.is_set():
        task["status"] = "cancelled"
        return False

    if _healable_error(last_msg):
        print(f"[Batya] YouTube: healable error, пробуем обновить yt-dlp", flush=True)
        _file_log(f"HEAL_START id={task['id']} raw={last_msg[:500]}")
        _try_heal(
            last_msg, url, ydl_opts, cancel, task, on_progress, on_done, on_error,
            output_dir=output_dir, before_files=before_files,
        )
        return False

    if _retryable_error(last_msg):
        print(f"[Batya] YouTube: retry через 4 сек...", flush=True)
        time.sleep(4)
        for i, client in enumerate(YT_CLIENT_FALLBACKS):
            if cancel.is_set():
                task["status"] = "cancelled"
                return False
            opts = dict(ydl_opts)
            opts["extractor_args"] = {"youtube": {"player_client": [client]}}
            print(f"[Batya] YouTube: retry клиент [{i+1}/{len(YT_CLIENT_FALLBACKS)}]: {client}", flush=True)
            try:
                with yt.YoutubeDL(opts) as ydl:
                    ydl.download([url])
                print(f"[Batya] YouTube: retry успешно через {client}", flush=True)
                return True
            except Exception as e2:
                print(f"[Batya] YouTube: retry клиент {client} не сработал: {str(e2)[:100]}", flush=True)
                continue

    print(f"[Batya] YouTube: все клиенты не сработали. Последняя ошибка: {last_msg[:200]}", flush=True)
    _fail_task(task, _human_error(last_msg), on_error)
    return False


def _try_heal(msg, url, ydl_opts, cancel, task, on_progress, on_done, on_error,
              output_dir=None, before_files=None):
    healed = False
    try:
        from backend import self_heal
        if on_progress:
            task["status"] = "healing"
            on_progress(task)
        if self_heal.is_outdated():
            self_heal.update_yt_dlp(lambda m: None)
            for client in YT_CLIENT_FALLBACKS:
                if cancel.is_set() or task.get("removed"):
                    task["status"] = "cancelled"
                    return
                opts = dict(ydl_opts)
                opts["extractor_args"] = {"youtube": {"player_client": [client]}}
                try:
                    with _yt().YoutubeDL(opts) as ydl:
                        ydl.download([url])
                    healed = True
                    break
                except Exception:
                    continue
    except Exception:
        pass

    if healed:
        _file_log(f"HEAL_OK id={task['id']}")
        task["status"] = "downloading"
        if output_dir is not None:
            task["filename"] = _pick_output_file(output_dir, before_files or set(), task.get("filename", ""))
        _finish_task(task, on_done)
        return

    _file_log(f"HEAL_FAIL id={task['id']}")
    _fail_task(task, _human_error(msg), on_error)
