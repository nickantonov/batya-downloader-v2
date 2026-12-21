"""Простое файловое логирование для диагностики (в т.ч. в frozen EXE)."""
import os
import time
import threading

_LOCK = threading.Lock()
_MAX_SIZE = 2 * 1024 * 1024


def log_path():
    return os.path.join(os.path.expanduser("~"), ".batya_downloader", "batya.log")


def log(msg):
    try:
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with _LOCK:
            try:
                if os.path.getsize(path) > _MAX_SIZE:
                    os.replace(path, path + ".1")
            except OSError:
                pass
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except Exception:
        pass
