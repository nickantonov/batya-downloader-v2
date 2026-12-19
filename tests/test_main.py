"""Тесты для Batya Downloader v2 — основные структурные проверки."""
import os
from pathlib import Path

BASE = Path(r"D:\C DEPLOY\DEPLOY\bata_downloader_V2")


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


if __name__ == "__main__":
    test_root_exists()
    test_main_file()
    test_backend_files()
    print("All structural tests passed.")
