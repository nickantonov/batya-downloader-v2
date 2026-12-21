"""Тесты для Batya Downloader v2 — структурные проверки и PIL guard."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import main  # noqa: E402


def test_root_exists():
    assert BASE.is_dir(), "Root directory of batya_downloader_V2 not found"


def test_main_file():
    main_py = BASE / "main.py"
    assert main_py.exists(), "main.py missing"


def test_backend_files():
    backend = BASE / "backend"
    assert backend.is_dir(), "backend directory missing"
    for name in ["app.py", "downloader.py", "__init__.py", "platforms.py", "self_heal.py"]:
        p = backend / name
        assert p.exists(), f"backend/{name} missing"


def test_make_ico_none_when_png_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "LOGO_ICO", tmp_path / "missing.ico")
    monkeypatch.setattr(main, "LOGO_PNG", tmp_path / "missing.png")
    assert main._make_ico() is None


def test_make_ico_existing_ico_short_circuits(monkeypatch, tmp_path):
    ico = tmp_path / "logo.ico"
    ico.write_bytes(b"fake")
    monkeypatch.setattr(main, "LOGO_ICO", ico)
    monkeypatch.setattr(main, "LOGO_PNG", tmp_path / "missing.png")
    assert main._make_ico() == ico


def test_make_ico_none_when_pil_unavailable(monkeypatch, tmp_path):
    png = tmp_path / "logo.png"
    png.write_bytes(b"fake")
    monkeypatch.setattr(main, "LOGO_ICO", tmp_path / "logo.ico")
    monkeypatch.setattr(main, "LOGO_PNG", png)
    monkeypatch.setitem(sys.modules, "PIL", None)
    assert main._make_ico() is None


def test_choose_folder_without_window():
    assert main.Api().choose_folder() is None


def test_make_ico_generates_from_png(monkeypatch, tmp_path):
    from PIL import Image

    png = tmp_path / "logo.png"
    Image.new("RGBA", (16, 16), (255, 0, 0, 255)).save(png)
    ico = tmp_path / "logo.ico"
    monkeypatch.setattr(main, "LOGO_ICO", ico)
    monkeypatch.setattr(main, "LOGO_PNG", png)
    assert main._make_ico() == ico
    assert ico.exists()
