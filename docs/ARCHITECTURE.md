# Архитектура — Батя Downloader v2.0

## Обзор

```
┌─────────────────────────────────────────────────────────────┐
│                        main.py                              │
│  ┌──────────────────┐        ┌───────────────────────────┐  │
│  │ Flask (daemon)   │◄──────►│ pywebview (Edge WebView2) │  │
│  │ backend/app.py   │  HTTP  │ frameless окно + JS API   │  │
│  └────────┬─────────┘  SSE   └─────────────┬─────────────┘  │
│           │                                │ Win32 API      │
│           ▼                                ▼                │
│  backend/downloader.py            drag / resize / clipboard │
│  yt-dlp + ffmpeg + self_heal                                │
└─────────────────────────────────────────────────────────────┘
```

- **Python 3.12**, **Flask**, **SSE**, **pywebview 5.x** (Edge WebView2), **Tailwind CSS** (CDN), **yt-dlp**, **Pillow**, **PyInstaller**, **Inno Setup**.
- Платформа: Windows 10/11 x64.
- Запуск из исходников: `python main.py`.

---

## main.py

### Запуск

1. `_make_ico()` — генерирует `logo.ico` из `logo.png` через Pillow (если иконки нет; при отсутствии Pillow — тихо пропускает).
2. `_find_free_port()` — случайный свободный порт 10000–49151.
3. Flask запускается в daemon-потоке (`_start_server`), `_wait_for_server` ждёт готовности.
4. `webview.create_window(..., frameless=True, easy_drag=False, js_api=Api())`.
5. `_on_shown` → `_fit_to_work_area` → `_enable_native_resize_frame`.
6. `webview.start(gui="edgechromium", debug=False, private_mode=False)`.

### Api (window.pywebview.api.*)

| Метод | Назначение |
| --- | --- |
| `start_window_drag(screen_x, screen_y)` | Перетаскивание окна: polling `GetCursorPos` + `SetWindowPos` (16 мс) |
| `start_resize(edge, screen_x, screen_y)` | Изменение размера за 8 сторон/углов (8 мс), минимум 640×360 |
| `start_drag()` | Legacy через `WM_NCLBUTTONDOWN` (не используется) |
| `minimize()` | `ShowWindow(SW_MINIMIZE)` |
| `toggle_maximize()` | Сравнение с work area через `MonitorInfo`, `SetWindowPos` |
| `choose_folder(initial_dir)` | Системный диалог выбора папки (`create_file_dialog(FOLDER_DIALOG)`) |
| `get_clipboard()` | WinAPI `OpenClipboard/GetClipboardData(CF_UNICODETEXT)` |
| `open_folder(path)` | `subprocess.Popen(["explorer", path])` |
| `close()` | `_kill_process_tree()` — `taskkill /F /T /PID <свой PID>` + `os._exit(0)` |

### WinAPI-детали

- `_window_hwnd()` — `EnumWindows` + `GetWindowThreadProcessId` по PID, приоритет окну с «Батя»/«Batya» в заголовке.
- `_fit_to_work_area(hwnd)` — `MonitorFromWindow` + `GetMonitorInfoW`, окно до 1440×900 (не больше work area − 40 px), центрирование.
- `_enable_native_resize_frame(hwnd)` — убирает `WS_THICKFRAME` (белая рамка), включает тёмный DWM-режим, ставит иконку окна.
- `_kill_process_tree()` — при закрытии окна/API принудительно завершает дерево процессов, чтобы не оставались `ffmpeg`/WebView2.

### Важные ограничения (не нарушать)

1. Не использовать `navigator.clipboard` — вызывает permission dialog в WebView2.
2. Не использовать `WS_THICKFRAME` — белая рамка; resize только через JS-handles.
3. Не использовать `ShowWindow(SW_MAXIMIZE)` — не работает без `WS_THICKFRAME`.
4. `initTitleBar()`/`initAutoPaste()` — только после `pywebviewready`.
5. Не использовать `os.startfile` — в потоках pywebview ненадёжен.
6. При изменении JS/CSS/HTML обновлять cache-busting `?v=N`.
7. При `GlobalLock` — `ctypes.cast(ptr, ctypes.c_wchar_p)` и корректные `argtypes/restype`.

---

## backend/app.py — Flask API и SSE

### Эндпоинты

| Метод | Путь | Описание |
| --- | --- | --- |
| GET | `/` | `frontend/index.html` |
| GET | `/<path>` | Статика фронтенда |
| GET | `/api/events` | SSE-поток (`queue.Queue` maxsize 256, keepalive 30 с) |
| POST | `/api/detect` | Определение платформы и проверка блокировки по URL |
| POST | `/api/analyze` | `get_video_info(url)` + платформа |
| POST | `/api/download` | Создать задачу и **сразу** запустить |
| POST | `/api/queue/add` | Создать задачу в статусе `queued` (без запуска) |
| POST | `/api/queue/start` | Запустить задачу из очереди (`{task_id}`) |
| POST | `/api/queue/start-all` | Запустить все `queued` задачи |
| POST | `/api/queue/remove` | Удалить задачу из очереди (активную — с отменой) |
| POST | `/api/cancel` | Отменить задачу |
| GET | `/api/queue` | Все задачи (без внутреннего `cancel`) |
| GET | `/api/qualities` | Список качеств (`QUALITY_FORMATS`) |
| GET | `/api/home` | Домашняя папка и `Downloads` |
| POST | `/api/open-folder` | Открыть папку в Проводнике (fallback на `Downloads`) |
| GET | `/api/history` | История загрузок |
| POST | `/api/history/remove` | Удалить запись истории (`{id}`) |
| POST | `/api/history/clear` | Очистить историю |
| GET | `/api/version` | Текущая/последняя версия yt-dlp, флаг `outdated` |
| POST | `/api/self-heal` | Обновление yt-dlp с рассылкой `heal_status` |

### Особенности

- `after_request`: `Permissions-Policy: clipboard-read=(), clipboard-write=()`, CORS-заголовки.
- `_broadcast(msg)` — fan-out JSON по всем SSE-очередям, удаляет мёртвых клиентов.
- `_task_callbacks()` — единые колбэки задач: проверяют, что задача не удалена (`get_task` is not None), `on_done` добавляет запись в историю и рассылает `done`, `on_error` рассылает `error`.
- История: `%USERPROFILE%\.batya_downloader\history.json`, не более 200 записей, дедупликация по `id`, запись атомарно под `_history_lock`.
- Ошибки анализа очищаются от ANSI-последовательностей и обрезаются до 300 символов.

---

## backend/downloader.py — движок загрузки

### Константы

```python
YT_CLIENT_FALLBACKS = ["android", "android_vr", "tv_embedded", "default"]
QUALITY_FORMATS = {
    "4k":    "bestvideo[height<=2160][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=2160]+bestaudio/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best",
    "720p":  "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best",
    "480p":  "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best",
    "mp3":   "bestaudio/best",
    "best":  "bestvideo+bestaudio/best",
}
```

### Жизненный цикл задачи

`_create_task` → статус `queued` → `start_download`/`enqueue_download` → `_launch_task` (ставит `downloading` под локом и стартует daemon-поток `_download_worker`).

- Колбэки `(on_progress, on_done, on_error)` хранятся в `_callbacks[task_id]`.
- `start_task(task_id)` запускает только задачи в статусе `queued` (защита от двойного запуска).
- `start_all_queued()` запускает все `queued` задачи.
- `remove_download(task_id)` помечает задачу `removed`, взводит `cancel`, удаляет из `_tasks`/`_callbacks`; колбэки в app.py не рассылают события для удалённых задач.
- `cancel_download(task_id)` взводит `cancel` и ставит `cancelled`; прогресс-хук при следующем вызове бросает `cancelled`.

### Поток `_download_worker`

1. Проверка `cancel/removed`, создание `output_dir`, снимок списка файлов папки (`before_files`).
2. `progress_hook`: `downloading` — прогресс/скорость/ETA + `on_progress`; `finished` — прогресс 100 % + `on_progress` (**статус `done` не ставится**).
3. `postprocessor_hook`: обновляет `filename` по `filepath`/`filename` постпроцессора.
4. YouTube → `_try_with_clients` с перебором `YT_CLIENT_FALLBACKS`:
   - если ошибка не `_retryable_error` — цикл прерывается;
   - `requested format is not available`, `403`, `network`, `bot` и т.п. — считаются retryable и ведут к следующему клиенту;
   - если последняя ошибка `_healable_error` → `_try_heal` (обновление yt-dlp и повтор);
   - иначе retry-проход по всем клиентам через 4 с;
   - при успехе — `_finish_task` после возврата.
5. Не-YouTube → прямой `ydl.download([url])`; при retryable-ошибке через 4 с повтор, затем `_try_heal`.
6. `mark_done()`: `_pick_output_file(output_dir, before_files)` выбирает самый свежий новый файл (корректное итоговое имя после склейки/конвертации), затем `_finish_task` → `status="done"`, `progress=1.0`, `speed="Завершено"`, `on_done`.
7. `_fail_task`: `status="error"`, `error=<человекочитаемый текст>`, `on_error`; для отменённых задач — no-op.

### Ошибки

- `_retryable_error`, `_healable_error` — наборы подстрок.
- `_human_error`: очистка ANSI; маппинг DRM, 403/Forbidden, No video formats, Requested format is not available, sign in, network/connection, Unable to download; иначе обрезка до 200 символов; пустое → «Неизвестная ошибка».

### ffmpeg

- `_ffmpeg_path()`: в frozen-режиме — `sys._MEIPASS/ffmpeg.exe` только если файл существует; в исходниках — `<repo>/bin/ffmpeg.exe` при наличии; иначе `None` (yt-dlp ищет ffmpeg в `PATH`).
- В `ydl_opts` путь передаётся как `ffmpeg_location = dirname(ffmpeg.exe)`.
- В сборку `ffmpeg.exe` и `ffprobe.exe` включаются как `binaries` в PyInstaller spec.

---

## backend/platforms.py

- `PLATFORMS` — словарь доменов и метаданных (название, иконка, цвет, категория).
- `BLOCKED_DOMAINS` — заблокированные площадки (VK, OK, Rutube, Dzen, Yandex, Mail.ru и др.); записи с `/` (например `yandex.ru/video`) сверяются с `host+path`.
- `_parse_url(url)` — нормализация: схема по умолчанию `https://`, lowercase, удаление ведущего `www.` (без бага `lstrip`).
- `detect_platform(url)` — специальный случай YouTube Shorts, затем точное совпадение домена или поддомена (`host == domain or host.endswith("." + domain)`).
- `is_blocked(url)` — точное/поддоменное совпадение или префикс `host+path` для путей.
- `is_valid_url(url)` — `http(s)://`, `www.` или `domain.tld`.

---

## backend/self_heal.py

- `current_version()` — версия установленного `yt_dlp` (или `"0.0.0"`).
- `get_latest_version()` — `https://pypi.org/pypi/yt-dlp/json`.
- `compare(current, latest)` — числовое сравнение версий.
- `is_outdated()` — `compare < 0`.
- `_wheel_url(version)` — URL `.whl` из `https://pypi.org/pypi/yt-dlp/<ver>/json` (список `urls`).
- `update_yt_dlp(status_cb)` — скачивание wheel во `%USERPROFILE%\.batya_downloader\`, распаковка `yt_dlp/` в `yt_dlp_live`, `activate()`: сброс `sys.modules["yt_dlp*"]`, `sys.path.insert(0, pkg_dir)`, импорт live-версии.
- `_try_heal` импортирует `from backend import self_heal`.

---

## backend/applog.py

Простое потокобезопасное файловое логирование в `%USERPROFILE%\.batya_downloader\batya.log` (ротация при > 2 МБ в `batya.log.1`). Пишутся: `MAIN` (запуск/закрытие), `START`, `CLIENT_FAIL`, `ERROR`, `HEAL_START/OK/FAIL`, `DONE`, `FAIL` с сырыми сообщениями yt-dlp.

---

## frontend/js/app.js

- `DOMContentLoaded`: `loadHome`, `loadSettings`, рендер сервисов/иконок, `connectSSE`, `checkQueue`, `checkVersion`; `initTitleBar`/`initAutoPaste` после `pywebviewready`.
- **SSE** (`/api/events`): `progress` → `updateTask`; `done` → `updateTask` + автооткрытие папки (если `auto_open !== false`, конфиг `batya_config`) + обновление истории на странице «История»; `error` → `handleTaskError` (красный прогресс, тост с текстом, обновление статистики); `heal_status` → статус в настройках/футере.
- **Очередь**: `startDownload` (`POST /api/download`), `addToQueue` (`POST /api/queue/add`), `startTask` (`/api/queue/start`), `startAllQueued` (`/api/queue/start-all`), `cancelTask` (`/api/cancel`), `removeTask` (`/api/queue/remove`). Строки таблиц используют `data-task-id` (без дублирующихся `id`), `renderQueueRow` обновляет существующую строку в любом `tbody`.
- **История**: `GET /api/history`, `/api/history/remove`, `/api/history/clear` (без localStorage).
- **Папка**: `pickFolder()` → `window.pywebview.api.choose_folder(initial)`; поля пути редактируемы, сохраняются в `batya_config.output_dir`.
- **Буфер обмена**: только `api.get_clipboard()`; автоподстановка ссылки + тост «Обнаружена ссылка».
- **Drag/resize**: mousedown на заголовке → `start_window_drag`; 8 handles → `start_resize`.
- Cache-busting: `<script src="js/app.js?v=11">`, favicon `?v=3`, logo `?v=1`.

---

## Тесты

`python -m pytest tests -q` — 69 тестов, сеть не требуется (кроме `current_version`):

| Файл | Что проверяет |
| --- | --- |
| `tests/test_main.py` | структура проекта, `_make_ico` (PIL guard, генерация/кэш/отсутствие Pillow/PNG), `Api.choose_folder()` без окна |
| `tests/test_platforms.py` | `detect_platform`, `is_blocked`, `is_valid_url`, регрессии `wix.com`/`wink.rt.ru`/`likee.com` |
| `tests/test_downloader.py` | `QUALITY_FORMATS`, `_is_youtube`, retryable/healable, `_human_error`, очередь (`enqueue`/`start_task`/`start_all_queued`/`remove_download`/`cancel`), `_ffmpeg_path` в frozen, `_pick_output_file`, `_finish_task`/`_fail_task` |
| `tests/test_app.py` | Flask API через `test_client`: detect/analyze/download/queue*/cancel/history*/open-folder/version, заголовки, `applog` |
| `tests/test_self_heal.py` | `compare`, `current_version`, `_wheel_url` (мок urllib), `update_yt_dlp` без сети |

---

## Сборка

- `batya_downloader.spec`:
  - `datas`: `frontend/`, `backend/`, `logo.ico`;
  - `binaries`: `ffmpeg.exe`, `ffprobe.exe` из `C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin` (если есть);
  - `hiddenimports`: `flask`, `yt_dlp`, `yt_dlp.extractor`, `backend.self_heal`, `webview`, `PIL.Image`;
  - `icon='logo.ico'`, `version='version_info.txt'` (метаданные EXE: Borodachamba Studio / GPLv3);
  - `console=False`, `COLLECT` в `dist\BatyaDownloader\`.
- Установщик: `installer/installer.iss` (Inno Setup 7, per-user установка `PrivilegesRequired=lowest`, `%LOCALAPPDATA%\Programs\BatyaDownloader`, русский/английский языки, ярлык на рабочем столе опционально, деинсталлятор). Выход: `dist\BatyaDownloader_Setup_v2.0.exe`.
- Автосборка: `build.bat`.

---

## Безопасность и приватность

- Сервер слушает только `127.0.0.1` на случайном порту.
- Нет телеметрии; сеть используется только для yt-dlp и обновления yt-dlp с PyPI.
- История и логи — локальные файлы в `%USERPROFILE%\.batya_downloader\`.
