@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo %date% %time% - Python not found on PATH. >> notam_refresh.log
    echo Python is not installed or not on PATH. The NOTAM refresh cannot run.
    exit /b 1
)

python parse_notam_summary.py --latest --if-changed >> notam_refresh.log 2>&1
if errorlevel 1 (
    echo %date% %time% - Refresh failed. >> notam_refresh.log
    exit /b 1
)