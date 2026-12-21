@echo off
echo === Batya Downloader v2.0 Build ===
echo.

echo [1/3] Install dependencies...
pip install -r requirements.txt

echo [2/3] Build portable EXE...
python -m PyInstaller batya_downloader.spec --clean --noconfirm
if errorlevel 1 goto :error

echo [3/3] Build installer...
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
    "%ISCC%" installer\installer.iss
) else (
    echo Inno Setup not found - installer skipped.
)

echo.
echo Portable:  dist\BatyaDownloader\BatyaDownloader.exe
echo Installer: dist\BatyaDownloader_Setup_v2.0.exe
exit /b 0

:error
echo Build failed.
exit /b 1
