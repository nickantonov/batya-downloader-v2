<p align="center">
  <img src="docs/logo.png" alt="Батя Downloader" width="180">
</p>

<h1 align="center">Батя Downloader v2.0</h1>

<p align="center">
  <b>Современный загрузчик видео и аудио для Windows</b><br>
  YouTube, TikTok, Instagram, X, Facebook, SoundCloud и ещё 1700+ сайтов
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-green.svg" alt="Лицензия GPLv3"></a>
  <img src="https://img.shields.io/badge/version-2.0.0-blue" alt="Версия 2.0.0">
  <img src="https://img.shields.io/badge/platform-Windows%20x64-lightgrey" alt="Платформа Windows x64">
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/UI-pywebview%20%2B%20WebView2-0891b2" alt="pywebview + WebView2">
</p>

<p align="center">
  <img src="docs/screenshots/home.png" alt="Батя Downloader v2.0 — главный экран" width="880">
</p>

---

## Возможности

- **Скачивание видео и аудио** с YouTube, TikTok, Instagram, X, Facebook, SoundCloud, Vimeo, Twitch и 1700+ других сайтов (на базе `yt-dlp`)
- **Качество на выбор**: 4K, 1080p, 720p, 480p, лучшее доступное качество, MP3 (битрейт 128–320 kbps)
- **Собственное frameless-окно** на pywebview + Edge WebView2: тёмная тема, перетаскивание за заголовок, изменение размера за 8 сторон, кнопки свернуть/развернуть/закрыть
- **Очередь загрузок**: добавление без немедленного старта, запуск отдельной задачи, «Запустить все», отмена и удаление из очереди
- **История загрузок**: сохраняется на диске (`%USERPROFILE%\.batya_downloader\history.json`), доступна после перезапуска
- **Выбор папки сохранения**: системный диалог (pywebview `FOLDER_DIALOG`) или ручной ввод пути
- **Прогресс в реальном времени**: Server-Sent Events — прогресс, скорость, ETA, статусы
- **Буфер обмена**: автоподхват ссылки из буфера и кнопка «Вставить» через WinAPI (без запросов разрешений)
- **Авто-анализ** ссылки: название, обложка, автор, просмотры, лайки, описание
- **Fallback клиентов YouTube**: `android → android_vr → tv_embedded → default` + повторная попытка при retryable-ошибках
- **Self-heal** `yt-dlp`: автоматическое обновление с PyPI при ошибках извлечения + ручная кнопка обновления в настройках
- **Понятные ошибки**: очистка ANSI-кодов, человекочитаемые сообщения (включая DRM), всплывающий тост с текстом ошибки
- **Автооткрытие папки** после завершения загрузки (отключается в настройках)
- **ffmpeg/ffprobe в комплекте** — склейка видео+аудио и конвертация в MP3 работают «из коробки»
- **Портативная сборка и установщик** (Inno Setup)

---

## Скриншоты

| Главная | Очередь |
| :---: | :---: |
| ![Главная](docs/screenshots/home.png) | ![Очередь](docs/screenshots/queue.png) |

| История | Настройки |
| :---: | :---: |
| ![История](docs/screenshots/history.png) | ![Настройки](docs/screenshots/settings.png) |

---

## Установка

### Готовые сборки

Скачайте последний релиз со страницы [Releases](../../releases):

- **Установщик** — `BatyaDownloader_Setup_v2.0.exe` (рекомендуется). Устанавливает программу в `%LOCALAPPDATA%\Programs\BatyaDownloader`, создаёт ярлыки и деинсталлятор.
- **Портативная версия** — `BatyaDownloader_v2.0_portable.zip`. Распакуйте в любую папку и запустите `BatyaDownloader.exe`.

Требования: Windows 10/11 x64 с Microsoft Edge WebView2 Runtime (входит в Windows 11 и современные сборки Windows 10).

### Из исходников

```bash
git clone https://github.com/nickantonov/batya-downloader-v2.git
cd batya-downloader-v2
pip install -r requirements.txt
python main.py
```

Для работы склейки форматов и MP3 нужен `ffmpeg` в `PATH` (в сборках он уже встроен).

---

## Использование

1. Скопируйте ссылку на видео/аудио — программа сама подставит её из буфера или вставьте вручную кнопкой «Вставить».
2. Нажмите «Анализировать» (или дождитесь авто-анализа) — появится информация о ролике.
3. Выберите формат и качество: вкладки «Видео», «Аудио (MP3)», «Лучшее».
4. При необходимости измените папку сохранения кнопкой «Изменить».
5. Нажмите **«СКАЧАТЬ ВЫБРАННОЕ»** или **«Добавить в очередь»**.

Подробнее — в [docs/USAGE.md](docs/USAGE.md).

---

## Сборка

```bat
build.bat
```

или вручную:

```bash
pip install -r requirements.txt
python -m PyInstaller batya_downloader.spec --clean --noconfirm
"%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" installer\installer.iss
```

Результат:

- `dist\BatyaDownloader\BatyaDownloader.exe` — портативная сборка
- `dist\BatyaDownloader_Setup_v2.0.exe` — установщик

---

## Тесты

```bash
python -m pytest tests -q
```

Покрытие: PIL-guard и структура (`tests/test_main.py`), платформы и блокировки (`tests/test_platforms.py`), движок загрузки без сети (`tests/test_downloader.py`), Flask API (`tests/test_app.py`), self-heal (`tests/test_self_heal.py`).

---

## Структура проекта

```
main.py                  Точка входа: Flask-поток + pywebview окно + WinAPI Api
backend/
  app.py                 Flask REST API, SSE, история загрузок
  downloader.py          Движок yt-dlp: fallback клиентов, прогресс, очередь, self-heal
  platforms.py           PLATFORMS (33+), BLOCKED_DOMAINS, detect_platform/is_blocked
  self_heal.py           Обновление yt-dlp с PyPI (live-версия)
  applog.py              Файловый лог диагностики
frontend/
  index.html             Разметка (Главная, Очередь, История, Настройки)
  css/style.css          Стили, frameless-заголовок, resize-handles
  js/app.js              SSE, очередь, история, clipboard, drag/resize
installer/               Inno Setup скрипт и баннеры
docs/                    Документация, скриншоты, логотип
tests/                   pytest-тесты (69 тестов)
HANDSOFF.md              Краткий технический паспорт проекта
```

---

## Документация

- [docs/USAGE.md](docs/USAGE.md) — руководство пользователя
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — архитектура, API, SSE, сборка

---

## Лицензия

© 2026 **Borodachamba Studio** by Nick Antonov.

Проект распространяется под лицензией **GNU General Public License v3.0** — см. [LICENSE](LICENSE).
