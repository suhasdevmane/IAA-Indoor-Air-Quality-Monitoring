@echo off
REM ═══════════════════════════════════════════════════════
REM  IAA Server Manager — Setup Script (Windows 64-bit)
REM  Downloads and configures portable MariaDB & Mosquitto
REM ═══════════════════════════════════════════════════════
echo.
echo  ═══════════════════════════════════════════════════
echo   IAA Server Manager — Setup v3.0.0
echo  ═══════════════════════════════════════════════════
echo.

set BASE_DIR=%~dp0
set RUNTIME=%BASE_DIR%runtime
set DATA=%BASE_DIR%data

REM ── Create directories ──
if not exist "%RUNTIME%\python" mkdir "%RUNTIME%\python"
if not exist "%RUNTIME%\mariadb" mkdir "%RUNTIME%\mariadb"
if not exist "%RUNTIME%\mosquitto" mkdir "%RUNTIME%\mosquitto"
if not exist "%DATA%\mysql" mkdir "%DATA%\mysql"
if not exist "%DATA%\mosquitto" mkdir "%DATA%\mosquitto"
if not exist "%BASE_DIR%logs" mkdir "%BASE_DIR%logs"

REM ── Step 1: Install Python dependencies ──
echo.
echo  [1/4] Installing Python dependencies for launcher...
pip install -r "%BASE_DIR%requirements.txt"
if errorlevel 1 (
    echo  ERROR: Failed to install launcher dependencies.
    echo  Make sure Python 3.9+ is installed and in PATH.
    pause
    exit /b 1
)

REM ── Step 2: Install backend dependencies ──
echo.
echo  [2/4] Installing backend (FastAPI) dependencies...
pip install -r "%BASE_DIR%..\Server Side\backend\requirements.txt"
if errorlevel 1 (
    echo  ERROR: Failed to install backend dependencies.
    pause
    exit /b 1
)

REM ── Step 3: Download MariaDB Portable ──
echo.
echo  [3/4] MariaDB Portable Setup
if exist "%RUNTIME%\mariadb\bin\mariadbd.exe" (
    echo  MariaDB already installed. Skipping download.
) else (
    echo.
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  MANUAL STEP REQUIRED: Download MariaDB         ║
    echo  ║                                                  ║
    echo  ║  1. Go to: https://mariadb.org/download/         ║
    echo  ║  2. Select: MariaDB 10.11 ^(LTS^)                 ║
    echo  ║  3. OS: Windows, Package: ZIP file, x86_64       ║
    echo  ║  4. Extract contents to:                         ║
    echo  ║     %RUNTIME%\mariadb\                           ║
    echo  ║  5. Verify mariadbd.exe exists at:               ║
    echo  ║     %RUNTIME%\mariadb\bin\mariadbd.exe           ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
)

REM ── Initialize MariaDB data directory ──
if exist "%RUNTIME%\mariadb\bin\mariadb-install-db.exe" (
    if not exist "%DATA%\mysql\mysql" (
        echo  Initializing MariaDB data directory...
        "%RUNTIME%\mariadb\bin\mariadb-install-db.exe" --datadir="%DATA%\mysql" --password=changeme_root_2026
        echo  MariaDB data directory initialized.
    ) else (
        echo  MariaDB data directory already initialized.
    )
)

REM ── Step 4: Download Mosquitto ──
echo.
echo  [4/4] Mosquitto MQTT Broker Setup
if exist "%RUNTIME%\mosquitto\mosquitto.exe" (
    echo  Mosquitto already installed. Skipping download.
) else (
    echo.
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  MANUAL STEP REQUIRED: Download Mosquitto        ║
    echo  ║                                                  ║
    echo  ║  1. Go to: https://mosquitto.org/download/        ║
    echo  ║  2. Download: Windows 64-bit installer            ║
    echo  ║  3. Install OR extract to:                        ║
    echo  ║     %RUNTIME%\mosquitto\                          ║
    echo  ║  4. Verify mosquitto.exe exists at:               ║
    echo  ║     %RUNTIME%\mosquitto\mosquitto.exe             ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
)

REM ── Create database and user ──
if exist "%RUNTIME%\mariadb\bin\mariadb.exe" (
    echo.
    echo  Creating database and user...
    echo  NOTE: Start MariaDB first, then run this SQL:
    echo.
    echo    CREATE DATABASE IF NOT EXISTS iaa_sensor_db;
    echo    CREATE USER IF NOT EXISTS 'iaa_app'@'localhost' IDENTIFIED BY 'changeme_app_2026';
    echo    GRANT ALL PRIVILEGES ON iaa_sensor_db.* TO 'iaa_app'@'localhost';
    echo    FLUSH PRIVILEGES;
    echo.
    echo  Then import the schema:
    echo    mariadb -u root -p iaa_sensor_db ^< "%BASE_DIR%..\Server Side\mysql\init\01-schema.sql"
    echo.
)

echo.
echo  ═══════════════════════════════════════════════════
echo   Setup complete!
echo.
echo   To start the server manager:
echo     python launcher.py
echo   Or double-click: start.bat
echo.
echo   Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK
echo  ═══════════════════════════════════════════════════
pause
