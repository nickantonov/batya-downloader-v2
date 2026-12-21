# Batya Downloader v2.0 — HANDSOFF

## Статус проекта

**Версия:** v2.0 (первый релиз)
**Стек:** Python 3.12 + Flask + SSE + pywebview (Edge WebView2) + Tailwind CSS
**Платформа:** Windows 10/11 (pywebview + Edge Chromium)
**Запуск:** `python main.py`

### Рабочее
- Flask REST API + SSE для реалтайм обновлений
- pywebview frameless окно (Edge WebView2, `frameless=True`)
- Drag окна через `start_window_drag` polling loop (WinAPI `SetWindowPos`)
- Resize через 8 JS handles + Python polling loop
- Toggle maximize/restore через `MonitorInfo` + `SetWindowPos`
- Clipboard через WinAPI `OpenClipboard/GetClipboardData` (без JS clipboard API)
- Favicon (favicon.ico) + иконка окна (logo.ico)
- Автооткрытие папки после скачивания (SSE done event)
- Автоподхват ссылки из буфера обмена (debounce)
- YouTube client fallback: android → android_vr → tv_embedded → default
- Self-heal: автообновление yt-dlp через pip wheel
- Очистка ANSI escape codes из ошибок
- DRM ошибка — понятное сообщение
- Окно центрируется по work area при старте

### Известные ограничения
- **Spotify** — DRM защита, скачивание невозможно (yt-dlp ограничение)
- **Русские площадки** (VK, OK, Rutube, Dzen) — заблокированы в `BLOCKED_DOMAINS`
- PyInstaller сборка не тестировалась в этой сессии

---

## Архитектура

```
main.py                 — Точка входа: Flask thread + pywebview window + WinAPI Api class
backend/
  app.py                — Flask REST API + SSE (/api/events)
  downloader.py         — yt-dlp engine: client fallbacks, progress hooks, QUALITY_FORMATS
  platforms.py          — PLATFORMS dict (40+), BLOCKED_DOMAINS, detect_platform()
  self_heal.py          — current_version(), get_latest_version(), update_yt_dlp()
frontend/
  index.html            — 4 страницы (Главная, Очередь, История, Настройки), resize handles, title bar
  css/style.css         — Стили: titlebar buttons, resize handles, platform icons
  js/app.js             — Логика: SSE, drag/resize handlers, clipboard, auto-paste, queue, settings
```

---

## main.py — Ключевые компоненты

### WinAPI Api class (`window.pywebview.api.*`)
- `start_drag()` — Legacy drag через `WM_NCLBUTTONDOWN` (не используется, требует `WS_THICKFRAME`)
- `start_window_drag(screen_x, screen_y)` — **Основной drag**: polling loop `GetCursorPos` + `SetWindowPos` (0.016s interval)
- `start_resize(edge, screen_x, screen_y)` — Resize polling loop, 8 направлений (0.008s interval)
- `minimize()` — `ShowWindow(hwnd, SW_MINIMIZE)`
- `toggle_maximize()` — Сравнивает размер окна с work area через `MonitorInfo`, maximize/restore через `SetWindowPos`
- `get_clipboard()` — WinAPI `OpenClipboard` + `GetClipboardData(CF_UNICODETEXT)` + `GlobalLock` + `ctypes.cast(p, c_wchar_p)`
- `open_folder(path)` — `subprocess.Popen(["explorer", path])`
- `close()` — `os._exit(0)`

### Важные Win32 функции
- `_window_hwnd()` — `EnumWindows` + `GetWindowThreadProcessId` по PID, ищет окно с "Батя" в title
- `_fit_to_work_area(hwnd)` — `MonitorFromWindow` + `GetMonitorInfoW`, центрирует и подгоняет размер
- `_enable_native_resize_frame(hwnd)` — Убирает `WS_THICKFRAME`, ставит `DWMWA_USE_IMMERSIVE_DARK_MODE`
- `_set_window_icon(hwnd)` — `LoadImageW` + `SendMessageW(WM_SETICON)`

### Запуск
1. `_make_ico()` — Генерирует logo.ico из logo.png через Pillow
2. `_find_free_port()` — Случайный порт 10000-49151
3. Flask в daemon thread
4. `_wait_for_server()` — Ждёт пока Flask поднимется
5. `webview.create_window(frameless=True, easy_drag=False, js_api=Api())`
6. `_on_shown` → `_fit_to_work_area` → `_enable_native_resize_frame`
7. `webview.start(gui="edgechromium")`

---

## backend/app.py — Flask API

### Эндпоинты
| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/` | index.html |
| GET | `/<path>` | Статика (css/js/ico) |
| GET | `/api/events` | SSE stream (queue.Queue + keepalive 30s) |
| POST | `/api/detect` | Определение платформы по URL |
| POST | `/api/analyze` | Извлечение инфо через yt-dlp (`get_video_info`) |
| POST | `/api/download` | Запуск скачивания (через `start_download`) |
| POST | `/api/cancel` | Отмена задачи |
| GET | `/api/queue` | Все задачи |
| GET | `/api/qualities` | Список доступных качеств |
| GET | `/api/home` | Home dir + Downloads dir |
| POST | `/api/open-folder` | Открыть папку в проводнике |
| GET | `/api/version` | Текущая/последняя версия yt-dlp |
| POST | `/api/self-heal` | Обновление yt-dlp |

### After-request заголовки
- `Permissions-Policy: clipboard-read=(), clipboard-write=()` — Блокирует JS clipboard API
- `Access-Control-Allow-Origin: *`

---

## backend/downloader.py — yt-dlp Engine

### Клиенты YouTube
```python
YT_CLIENT_FALLBACKS = ["android", "android_vr", "tv_embedded", "default"]
```

### Качества
```python
QUALITY_FORMATS = {
    "4k":    "bestvideo[height<=2160]+bestaudio/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best",
    "720p":  "bestvideo[height<=720]+bestaudio/best",
    "480p":  "bestvideo[height<=480]+bestaudio/best",
    "mp3":   "bestaudio/best",
    "best":  "bestvideo+bestaudio/best",
}
```

### Flow скачивания
1. YouTube → `_try_with_clients()` с перебором клиентов
2. Не-YouTube → прямое скачивание + retry при retryable error
3. `progress_hook(finished)` → Ставит `status="done"` + `on_done(task)` (сразу, без ожидания postprocessor)
4. `postprocessor_hook(finished)` → Дополнительно обновляет filename (если ещё не done)
5. При healable error → `_try_heal()` → обновление yt-dlp + повтор

### Важно
- `socket.setdefaulttimeout(30)` — Глобальный таймаут для yt-dlp
- `_ffmpeg_path()` — Ищет ffmpeg в `bin/` или `sys._MEIPASS` (PyInstaller)
- `_human_error()` — Очищает ANSI codes, маппит ошибки на человекочитаемые сообщения

---

## frontend/js/app.js — Ключевые моменты

### pywebview API bridge
```javascript
function getApi() { return window.pywebview?.api; }
```
- `initTitleBar()` и `initAutoPaste()` вызываются **после** `pywebviewready` (не на DOMContentLoaded)
- Все pywebview API вызовы через `getApi()` → возвращает undefined если pywebview не ready

### Drag/Resize
```javascript
// Drag — mousedown на titlebar → api.start_window_drag(e.screenX, e.screenY)
// Resize — mousedown на resize handle → api.start_resize(edge, e.screenX, e.screenY)
// НЕ использовать start_drag() — требует WS_THICKFRAME
```

### Clipboard
```javascript
// ВСЕГДА через Python API: api.get_clipboard()
// НИКОГДА через navigator.clipboard.readText() — вызывает permission dialog
```

### SSE events
```javascript
// progress — обновление прогресса
// done — скачивание завершено, автооткрытие папки
// error — ошибка скачивания
// heal_status — статус обновления yt-dlp
```

### Cache busting
При изменении JS/HTML добавлять `?v=N` к script/link тегам:
```html
<script src="js/app.js?v=7"></script>
```

---

## backend/platforms.py

### Заблокированные площадки
VK, OK, Rutube, Dzen, Yandex, Mail.ru, Smotrim, и другие русские стриминговые сервисы.
Нельзя просто удалить из списка — они не работают через yt-dlp на территории РФ.

### Определение платформы
`detect_platform(url)` — Ищет домен в `PLATFORMS` dict, special case для YouTube Shorts.

---

## backend/self_heal.py

### Хранение
- `~/.batya_downloader/yt_dlp_live/` — Live-версия yt-dlp
- Скачивает `.whl` с PyPI, распаковывает, добавляет в `sys.path`
- `importlib.import_module("yt_dlp")` для hot-reload

---

## Запуск и отладка

```bash
# Запуск
python main.py

# Если pywebview падает — откроется браузер вручную
# Если Flask не стартует — проверь порт и импорты

# Тест API без GUI
python -c "from backend.app import app; app.run(port=5000)"

# Логи идут в stdout: [Batya] ...
```

---

## Что НЕ делать

1. **Не использовать `navigator.clipboard`** — Вызывает permission dialog в Edge WebView2
2. **Не использовать `WS_THICKFRAME`** — Белая рамка, Edge не закрасит через DWM
3. **Не использовать `ShowWindow(SW_MAXIMIZE)`** — Не работает без `WS_THICKFRAME`, использовать `SetWindowPos`
4. **Не вызывать `initTitleBar()` на DOMContentLoaded** — `window.pywebview.api` ещё undefined, ждать `pywebviewready`
5. **Не использовать `os.startfile`** — В потоках pywebview может не работать, использовать `subprocess.Popen(["explorer", path])`
6. **Не забывать cache-busting** — pywebview кэширует JS/CSS файлы
7. **Не добавлять `WS_THICKFRAME`** — Приводит к белой рамке. Все resize через JS handles
8. **Не использовать `ctypes.c_wchar_p(ptr)`** — Для GlobalLock нужно `ctypes.cast(ptr, ctypes.c_wchar_p)` + правильные restype/argtypes

---

## Референсы

Реализация drag/resize/frameless窗体 позаимствована из:
- `E:\sound\backend\main.py` — pywebview frameless, `_track_mouse`, snap-to-maximize
- `E:\Textoscope V2\pruduction2\backend\main.py` — pywebview frameless, `_enable_native_resize_frame`, `_set_native_thickframe`

---

## Commits

```
6efcb99  Batya Downloader v2.0 — pywebview frameless, SSE, drag/resize, clipboard, favicon, auto-open folder, DRM error handling
dd6e8d6  Add HANDSOFF.md — project status: demo
edef0e3  V2: skeleton + PIL guard + tests
```

## Тесты

```bash
python -m pytest tests -q
```

Покрытие: `tests/test_main.py` (структура, PIL guard `_make_ico`),
`tests/test_platforms.py` (detect_platform, is_blocked, is_valid_url),
`tests/test_downloader.py` (_human_error, retry/healable, задачи без сети),
`tests/test_app.py` (Flask API через test_client),
`tests/test_self_heal.py` (compare, _wheel_url, update_yt_dlp без сети).
