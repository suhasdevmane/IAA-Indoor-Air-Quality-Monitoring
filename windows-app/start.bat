@echo off
REM ═══════════════════════════════════════════════════════
REM  IAA Server Manager — Quick Start
REM  Detects compiled .exe or falls back to Python script
REM ═══════════════════════════════════════════════════════
cd /d "%~dp0"

if exist "IAA Server Manager.exe" (
    echo  Starting IAA Server Manager (compiled)...
    start "" "IAA Server Manager.exe"
) else (
    echo  Starting IAA Server Manager (Python)...
    python launcher.py
)
