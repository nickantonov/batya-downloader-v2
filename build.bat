@echo off
echo === Batya Downloader v4.0 Build ===
echo.

echo [1/4] Install dependencies...
pip install -r requirements.txt

echo [2/4] Build EXE...
python -m PyInstaller batya_downloader.spec --clean --noconfirm

echo [3/4] Build complete.
echo [4/4] Output: dist\BatyaDownloader\BatyaDownloader.exe
echo.
pause
