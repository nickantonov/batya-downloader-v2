# Batya Downloader v2.0
# Copyright (c) 2026 Borodachamba Studio by Nick Antonov.
# Licensed under the GNU General Public License v3. See LICENSE.

import sys
import os
import time
import threading
import subprocess
import ctypes
import ctypes.wintypes
import socket
import random
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

PORT = 5000

# ── Win32 constants ─────────────────────────────────────────────────────────
_IS_WIN = True
_GWL_STYLE = -16
_WS_THICKFRAME = 0x00040000
_WS_MINIMIZEBOX = 0x00020000
_WS_MAXIMIZEBOX = 0x00010000
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_SWP_FRAMECHANGED = 0x0020
_SWP_SHOWWINDOW = 0x0040
_WM_NCLBUTTONDOWN = 0x00A1
_HTCAPTION = 2
_SW_MINIMIZE = 6
_SW_MAXIMIZE = 3
_SW_RESTORE = 9

LOGO_ICO = Path(__file__).parent / "logo.ico"
LOGO_PNG = Path(__file__).parent / "logo.png"

hwnd_ref = [None]
window_ref = [None]


def _log(msg):
    print(f"[Batya] {msg}", flush=True)
    try:
        from backend.applog import log as _flog
        _flog(f"MAIN {msg}")
    except Exception:
        pass


def _kill_process_tree():
    """Принудительно завершает процесс вместе с дочерними (ffmpeg, webview и т.д.)."""
    _log("Завершение процесса...")
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(os.getpid())],
            capture_output=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass
    os._exit(0)


def _window_hwnd():
    """Находит HWND окна текущего процесса."""
    import os as _os
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_proc_type = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc_type, ctypes.wintypes.LPARAM]
    user32.EnumWindows.restype = ctypes.wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
    user32.IsWindowVisible.argtypes = [ctypes.wintypes.HWND]
    user32.IsWindowVisible.restype = ctypes.wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int

    current_pid = _os.getpid()
    candidates = []

    @enum_proc_type
    def collect_window(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        window_pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
        if window_pid.value != current_pid:
            return True
        title_length = user32.GetWindowTextLengthW(hwnd)
        title_buffer = ctypes.create_unicode_buffer(max(1, title_length + 1))
        user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
        candidates.append((int(hwnd), title_buffer.value))
        return True

    user32.EnumWindows(collect_window, 0)
    for hwnd, title in candidates:
        if "Батя" in title or "Batya" in title:
            return hwnd
    return candidates[0][0] if candidates else None


def _set_window_icon(hwnd):
    """Устанавливает иконку окна."""
    if not LOGO_ICO.exists():
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.LoadImageW.argtypes = [ctypes.wintypes.HINSTANCE, ctypes.wintypes.LPCWSTR, ctypes.wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.wintypes.UINT]
        user32.LoadImageW.restype = ctypes.wintypes.HANDLE
        user32.SendMessageW.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.UINT, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]
        user32.SendMessageW.restype = ctypes.c_ssize_t

        load_flags = 0x00000010  # LR_LOADFROMFILE
        big_icon = user32.LoadImageW(None, str(LOGO_ICO), 1, user32.GetSystemMetrics(11), user32.GetSystemMetrics(12), load_flags)
        small_icon = user32.LoadImageW(None, str(LOGO_ICO), 1, user32.GetSystemMetrics(49), user32.GetSystemMetrics(50), load_flags)
        if big_icon and small_icon:
            user32.SendMessageW(hwnd, 0x0080, 1, int(big_icon))  # WM_SETICON, ICON_BIG
            user32.SendMessageW(hwnd, 0x0080, 0, int(small_icon))  # WM_SETICON, ICON_SMALL
            _log(f"Иконка установлена: hwnd={hwnd:#x}")
    except Exception as e:
        _log(f"Ошибка установки иконки: {e}")


def _fit_to_work_area(hwnd):
    """Центрирует окно и подгоняет размер под рабочую область монитора."""
    user32 = ctypes.windll.user32

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT),
                    ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

    monitor = user32.MonitorFromWindow(hwnd, 2)
    if not monitor:
        return
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return

    work = info.rcWork
    ww = int(work.right - work.left)
    wh = int(work.bottom - work.top)

    w = min(1440, ww - 40)
    h = min(900, wh - 40)
    x = int(work.left + (ww - w) // 2)
    y = int(work.top + (wh - h) // 2)

    user32.SetWindowPos(hwnd, None, x, y, w, h, _SWP_NOZORDER | _SWP_SHOWWINDOW)
    _log(f"Work area: {ww}x{wh}, window: ({x},{y}) {w}x{h}")


def _enable_native_resize_frame(hwnd):
    """Убирает белую рамку (WS_THICKFRAME) и включает dark mode для DWM."""
    try:
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, _GWL_STYLE)
        new_style = style & ~_WS_THICKFRAME
        if new_style != style:
            user32.SetWindowLongW(hwnd, _GWL_STYLE, new_style)
            user32.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                _SWP_NOSIZE | _SWP_NOMOVE | _SWP_FRAMECHANGED | _SWP_NOZORDER | _SWP_NOACTIVATE)

        try:
            dwmapi = ctypes.windll.dwmapi
            dark_mode = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode))
        except Exception:
            pass

        _set_window_icon(hwnd)
        _log("Frameless window: no border, JS resize handles")
    except Exception as e:
        _log(f"Ошибка: {e}")


class Api:
    """API для фронтенда через window.pywebview.api.*"""

    def start_drag(self):
        """Legacy drag через WM_NCLBUTTONDOWN."""
        hwnd = _window_hwnd()
        if hwnd:
            ctypes.windll.user32.ReleaseCapture()
            ctypes.windll.user32.SendMessageW(hwnd, _WM_NCLBUTTONDOWN, _HTCAPTION, 0)

    def start_window_drag(self, screen_x, screen_y):
        """Перемещение окна через polling loop (как в Textoscope V2)."""
        hwnd = _window_hwnd()
        if not hwnd:
            return False

        user32 = ctypes.windll.user32

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        rect = RECT()
        point = POINT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        if not user32.GetCursorPos(ctypes.byref(point)):
            return False
        if not user32.GetAsyncKeyState(0x01) & 0x8000:
            return False
        start_x = int(point.x)
        start_y = int(point.y)
        origin_left = int(rect.left)
        origin_top = int(rect.top)

        def drag_loop():
            current = POINT()
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                if not user32.GetCursorPos(ctypes.byref(current)):
                    break
                dx = int(current.x) - start_x
                dy = int(current.y) - start_y
                user32.SetWindowPos(hwnd, None,
                    origin_left + dx, origin_top + dy, 0, 0,
                    _SWP_NOSIZE | _SWP_NOZORDER | _SWP_NOACTIVATE)
                time.sleep(0.016)

        threading.Thread(target=drag_loop, daemon=True).start()
        return True

    def start_resize(self, edge, screen_x, screen_y):
        """Resize окна через polling loop."""
        hwnd = _window_hwnd()
        if not hwnd:
            return False

        user32 = ctypes.windll.user32

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        rect = RECT()
        cursor = POINT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        if not user32.GetCursorPos(ctypes.byref(cursor)):
            return False
        origin = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
        pointer_origin = (int(cursor.x), int(cursor.y))

        def resize_loop():
            point = POINT()
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                if not user32.GetCursorPos(ctypes.byref(point)):
                    break
                dx = int(point.x) - pointer_origin[0]
                dy = int(point.y) - pointer_origin[1]
                left, top, right, bottom = origin
                if "left" in edge:
                    left = min(left + dx, right - 640)
                if "right" in edge:
                    right = max(right + dx, left + 640)
                if "top" in edge:
                    top = min(top + dy, bottom - 360)
                if "bottom" in edge:
                    bottom = max(bottom + dy, top + 360)
                user32.SetWindowPos(hwnd, None, left, top,
                    right - left, bottom - top, _SWP_NOZORDER | _SWP_NOACTIVATE)
                time.sleep(0.008)

        threading.Thread(target=resize_loop, daemon=True).start()
        return True

    def minimize(self):
        hwnd = _window_hwnd()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, _SW_MINIMIZE)

    def toggle_maximize(self):
        hwnd = _window_hwnd()
        if not hwnd:
            return False
        user32 = ctypes.windll.user32

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT),
                        ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

        current = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(current)):
            return False

        cw = int(current.right - current.left)
        ch = int(current.bottom - current.top)

        monitor = user32.MonitorFromWindow(hwnd, 2)
        if not monitor:
            return False
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return False

        ww = int(info.rcWork.right - info.rcWork.left)
        wh = int(info.rcWork.bottom - info.rcWork.top)

        if cw >= ww - 16 and ch >= wh - 16:
            nw = max(640, round(ww * 0.70))
            nh = max(360, round(wh * 0.70))
            nx = int(info.rcWork.left + (ww - nw) // 2)
            ny = int(info.rcWork.top + (wh - nh) // 2)
            user32.SetWindowPos(hwnd, None, nx, ny, nw, nh, _SWP_NOZORDER | _SWP_SHOWWINDOW)
            _log(f"restore: ({nx},{ny}) {nw}x{nh}")
        else:
            user32.SetWindowPos(hwnd, None,
                int(info.rcWork.left), int(info.rcWork.top), ww, wh,
                _SWP_NOZORDER | _SWP_SHOWWINDOW)
            _log(f"maximize: {ww}x{wh}")
        return True

    def choose_folder(self, initial_dir=None):
        """Открывает системный диалог выбора папки через pywebview."""
        win = window_ref[0]
        if not win:
            return None
        try:
            import webview
            directory = initial_dir if initial_dir and os.path.isdir(initial_dir) else os.path.join(os.path.expanduser("~"), "Downloads")
            if not os.path.isdir(directory):
                directory = os.path.expanduser("~")
            result = win.create_file_dialog(
                webview.FOLDER_DIALOG,
                directory=directory,
                allow_multiple=False,
            )
            if result:
                return result[0] if isinstance(result, (list, tuple)) else str(result)
        except Exception as e:
            _log(f"Ошибка выбора папки: {e}")
        return None

    def close(self):
        _log("close() вызван из JS")
        _kill_process_tree()

    def get_clipboard(self):
        """Читает текст из буфера обмена через WinAPI (без запроса разрешения)."""
        try:
            CF_UNICODETEXT = 13
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            user32.OpenClipboard.restype = ctypes.wintypes.BOOL
            user32.CloseClipboard.restype = ctypes.wintypes.BOOL
            user32.IsClipboardFormatAvailable.restype = ctypes.wintypes.BOOL
            user32.GetClipboardData.argtypes = [ctypes.wintypes.UINT]
            user32.GetClipboardData.restype = ctypes.wintypes.HANDLE
            kernel32.GlobalLock.argtypes = [ctypes.wintypes.HANDLE]
            kernel32.GlobalLock.restype = ctypes.c_void_p
            kernel32.GlobalUnlock.argtypes = [ctypes.wintypes.HANDLE]
            kernel32.GlobalUnlock.restype = ctypes.wintypes.BOOL
            if not user32.OpenClipboard(0):
                return ""
            try:
                if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
                    return ""
                h_data = user32.GetClipboardData(CF_UNICODETEXT)
                if not h_data:
                    return ""
                p_data = kernel32.GlobalLock(h_data)
                if not p_data:
                    return ""
                try:
                    text = ctypes.cast(p_data, ctypes.c_wchar_p).value or ""
                finally:
                    kernel32.GlobalUnlock(h_data)
                return text
            finally:
                user32.CloseClipboard()
        except Exception:
            return ""

    def open_folder(self, path):
        """Открывает папку в проводнике."""
        _log(f"open_folder called: path={path!r}")
        if not path or not os.path.isdir(path):
            _log(f"Path not found, fallback to Downloads")
            path = os.path.expanduser("~/Downloads")
        try:
            subprocess.Popen(["explorer", path])
            _log(f"open_folder OK: {path}")
        except Exception as e:
            _log(f"Ошибка открытия папки: {e}")


def _make_ico():
    """Генерирует logo.ico из logo.png через Pillow."""
    if LOGO_ICO.exists():
        return LOGO_ICO
    if not LOGO_PNG.exists():
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        img = Image.open(LOGO_PNG).convert("RGBA")
        sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        img.save(str(LOGO_ICO), format="ICO", sizes=sizes)
        _log(f"logo.ico сгенерирован")
        return LOGO_ICO
    except Exception as e:
        _log(f"Ошибка генерации ico: {e}")
        return None


def _find_free_port():
    for _ in range(100):
        port = random.randint(10000, 49151)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return PORT


def _start_server(port):
    from backend.app import app
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


def _wait_for_server(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def main():
    _log("Batya Downloader v2.0 запускается...")

    _make_ico()

    port = _find_free_port()
    url = f"http://127.0.0.1:{port}"

    _log(f"Запуск Flask на {url}...")
    server_thread = threading.Thread(target=_start_server, args=(port,), daemon=True)
    server_thread.start()

    if not _wait_for_server(port):
        _log("ERROR: Flask не запустился вовремя")
        sys.exit(1)

    _log("Flask готов")

    try:
        import webview

        window = webview.create_window(
            "Батя Downloader v2.0",
            url,
            width=1440,
            height=900,
            frameless=True,
            resizable=True,
            min_size=(900, 600),
            background_color="#0a0e1a",
            transparent=False,
            shadow=False,
            text_select=False,
            easy_drag=False,
            js_api=Api(),
        )
        window_ref[0] = window

        def _on_shown():
            hwnd = _window_hwnd()
            if hwnd:
                hwnd_ref[0] = hwnd
                _fit_to_work_area(hwnd)
                _enable_native_resize_frame(hwnd)
                _log(f"Окно готово: hwnd={hwnd:#x}")

        def _on_closed():
            _log("Окно закрыто, выход...")
            _kill_process_tree()

        window.events.shown += _on_shown
        window.events.closed += _on_closed

        _log("Запуск pywebview...")
        webview.start(gui="edgechromium", debug=False, private_mode=False)
        _log("pywebview завершён")
        _kill_process_tree()

    except Exception as e:
        _log(f"Ошибка pywebview: {e}")
        _log(f"URL: {url}")
        _log("Откройте браузер вручную")
        import webbrowser
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
