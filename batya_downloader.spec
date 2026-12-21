# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None
base_dir = os.path.dirname(os.path.abspath(SPEC))

FFMPEG_DIR = r'C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin'
ffmpeg_binaries = []
for _name in ('ffmpeg.exe', 'ffprobe.exe'):
    _p = os.path.join(FFMPEG_DIR, _name)
    if os.path.isfile(_p):
        ffmpeg_binaries.append((_p, '.'))

a = Analysis(
    ['main.py'],
    pathex=[base_dir],
    binaries=ffmpeg_binaries,
    datas=[
        ('frontend', 'frontend'),
        ('backend', 'backend'),
        ('logo.ico', '.'),
    ],
    hiddenimports=[
        'flask', 'flask_sock',
        'yt_dlp', 'yt_dlp.extractor',
        'backend.self_heal',
        'webview', 'PIL.Image',
    ],
    # ffmpeg/ffprobe берутся из FFMPEG_DIR (см. выше)
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BatyaDownloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='logo.ico' if os.path.exists(os.path.join(base_dir, 'logo.ico')) else None,
    version='version_info.txt' if os.path.exists(os.path.join(base_dir, 'version_info.txt')) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='BatyaDownloader',
)
