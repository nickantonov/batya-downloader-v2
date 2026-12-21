import os
import sys
import json
import zipfile
import urllib.request
import importlib

USER_PKG_DIR = os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), ".batya_downloader")


def _live_dir():
    return os.path.join(USER_PKG_DIR, "yt_dlp_live")


def current_version():
    try:
        import yt_dlp.version
        return yt_dlp.version.__version__
    except Exception:
        return "0.0.0"


def get_latest_version():
    try:
        req = urllib.request.Request(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={"User-Agent": "BatyaDownloader/4.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        return data["info"]["version"]
    except Exception:
        return None


def compare(current: str, latest: str) -> int:
    def parse(v):
        return [int(x) for x in v.replace("-", ".").split(".") if x.isdigit()]
    c, l = parse(current), parse(latest)
    for a, b in zip(c, l):
        if a > b:
            return 1
        if a < b:
            return -1
    return len(c) - len(l)


def is_outdated() -> bool:
    cur = current_version()
    lat = get_latest_version()
    if not lat:
        return False
    return compare(cur, lat) < 0


def _wheel_url(version: str):
    """Возвращает URL wheel-файла yt-dlp из PyPI JSON API."""
    try:
        req = urllib.request.Request(
            f"https://pypi.org/pypi/yt-dlp/{version}/json",
            headers={"User-Agent": "BatyaDownloader/4.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        for item in data.get("urls", []):
            if item.get("filename", "").endswith(".whl") and item.get("url"):
                return item["url"]
    except Exception:
        return None
    return None


def update_yt_dlp(status_cb=None):
    lat = get_latest_version()
    if not lat:
        return None

    if status_cb:
        status_cb(f"Скачиваю yt-dlp {lat}...")

    url = _wheel_url(lat)
    if not url:
        return None
    tmp_whl = os.path.join(USER_PKG_DIR, f"yt_dlp-{lat}.whl")

    os.makedirs(USER_PKG_DIR, exist_ok=True)

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BatyaDownloader/4.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(tmp_whl, "wb") as f:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
    except Exception:
        return None

    if status_cb:
        status_cb("Распаковываю...")

    target = _live_dir()
    if os.path.exists(target):
        import shutil
        shutil.rmtree(target, ignore_errors=True)

    try:
        with zipfile.ZipFile(tmp_whl) as zf:
            yt_entries = [e for e in zf.namelist() if e.startswith("yt_dlp/")]
            zf.extractall(target, members=yt_entries)
    except Exception:
        return None
    finally:
        try:
            os.remove(tmp_whl)
        except Exception:
            pass

    if status_cb:
        status_cb("Активирую новую версию...")

    activate(target)

    if status_cb:
        status_cb(f"yt-dlp обновлён до {lat}")

    return lat


def activate(pkg_dir: str):
    live_yt = os.path.join(pkg_dir, "yt_dlp")
    if not os.path.isdir(live_yt):
        return

    for key in list(sys.modules.keys()):
        if key.startswith("yt_dlp"):
            del sys.modules[key]

    if pkg_dir not in sys.path:
        sys.path.insert(0, pkg_dir)

    importlib.import_module("yt_dlp")
