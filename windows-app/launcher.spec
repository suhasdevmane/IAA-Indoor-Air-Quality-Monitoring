# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for IAA Server Manager launcher.
Produces a windowed (no-console) onedir build with app icon.
"""

import os

block_cipher = None

# ── Paths ──
SPEC_DIR = os.path.dirname(os.path.abspath(SPECPATH))
ICON_FILE = os.path.join(SPEC_DIR, 'IAA.ico')

# Fall back to no icon if file doesn't exist yet
if not os.path.isfile(ICON_FILE):
    ICON_FILE = None

a = Analysis(
    ['launcher.py'],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=[
        ('static_server.py', '.'),   # Ship alongside launcher.exe
    ],
    hiddenimports=[
        'service_manager',
        'static_server',
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebEngineCore',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'unittest', 'test',
        'numpy', 'scipy', 'matplotlib', 'PIL',
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='IAA Server Manager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,       # Windowed GUI — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON_FILE,
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='IAA-Server-Manager',
)
