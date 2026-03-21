@echo off
REM ═══════════════════════════════════════════════════════
REM  IAA Server Manager — One-Click Build Pipeline
REM  Compiles Python → .exe, then creates the installer
REM
REM  Prerequisites:
REM    - Python 3.11+ with pip
REM    - PyInstaller:  pip install pyinstaller
REM    - Inno Setup 6: https://jrsoftware.org/isinfo.php
REM    - MariaDB portable in runtime\mariadb\
REM    - Mosquitto portable in runtime\mosquitto\
REM ═══════════════════════════════════════════════════════
echo.
echo  ===================================================
echo   IAA Server Manager — Build Pipeline v3.0.0
echo  ===================================================
echo.

set BASE_DIR=%~dp0
cd /d "%BASE_DIR%"

REM ── Verify prerequisites ──
echo  [0/5] Checking prerequisites...
where pyinstaller >nul 2>&1
if errorlevel 1 (
    echo  ERROR: PyInstaller not found. Run: pip install pyinstaller
    pause
    exit /b 1
)

REM ── Step 1: Generate app icon from logo (if logo exists) ──
echo.
echo  [1/5] Checking for app icon...
if exist "%BASE_DIR%IAA.ico" (
    echo  IAA.ico already exists. Skipping.
) else (
    echo  NOTE: IAA.ico not found.
    echo  To create it, convert your logo.png to .ico format using:
    echo    pip install Pillow
    echo    python -c "from PIL import Image; img=Image.open(r'..\Server Side\mobile-app\static\logo.png' if __import__('os').path.exists(r'..\Server Side\mobile-app\static\logo.png') else r'..\User Apps\RPI App\assets\logo.png'); img.save('IAA.ico', format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
    echo  Or manually place an IAA.ico file here.
    echo.
)

REM ── Step 2: Install Python build dependencies ──
echo  [2/5] Installing build dependencies...
pip install pyinstaller PySide6 >nul 2>&1
if errorlevel 1 (
    echo  WARNING: Could not install some dependencies.
)

REM ── Step 3: PyInstaller — Freeze launcher.py ──
echo.
echo  [3/5] Building launcher.exe with PyInstaller...
pyinstaller launcher.spec --noconfirm --clean
if errorlevel 1 (
    echo  ERROR: PyInstaller [launcher] failed!
    pause
    exit /b 1
)
echo  launcher.exe built successfully.

REM ── Step 4: PyInstaller — Freeze post_install.py ──
echo.
echo  [4/5] Building post_install.exe with PyInstaller...
pyinstaller --onedir --console --name post_install --clean --noconfirm ^
    --icon IAA.ico ^
    --exclude-module tkinter ^
    --exclude-module numpy ^
    --exclude-module PySide6 ^
    post_install.py
if errorlevel 1 (
    echo  ERROR: PyInstaller [post_install] failed!
    pause
    exit /b 1
)
echo  post_install.exe built successfully.

REM ── Step 5: Inno Setup — Create installer ──
echo.
echo  [5/5] Creating installer with Inno Setup...
if not exist "output" mkdir "output"

REM Try common Inno Setup install locations
set ISCC=
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
) else (
    where iscc >nul 2>&1
    if not errorlevel 1 (
        set "ISCC=iscc"
    )
)

if "%ISCC%"=="" (
    echo  WARNING: Inno Setup [ISCC.exe] not found.
    echo  Install from: https://jrsoftware.org/isinfo.php
    echo  Then re-run this script, or compile installer.iss manually.
    echo.
    echo  PyInstaller output is ready in: dist\IAA-Server-Manager\
    pause
    exit /b 0
)

"%ISCC%" installer.iss
if errorlevel 1 (
    echo  ERROR: Inno Setup compilation failed!
    pause
    exit /b 1
)

echo.
echo  ===================================================
echo   BUILD COMPLETE!
echo.
echo   Installer: output\IAA-Server-Manager-Setup-v3.0.0.exe
echo.
echo   Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK
echo  ===================================================
pause
