@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo %date% %time% - Python not found on PATH. >> notam_refresh.log
    echo Python is not installed or not on PATH. The NOTAM refresh cannot run.
    exit /b 1
)

rem Keep this run's output so we can tell "changed" from "no change" before appending to the log.
set "OUT=%TEMP%\mmb_refresh.out"
python parse_notam_summary.py --latest --if-changed > "%OUT%" 2>&1
set "RC=%errorlevel%"
type "%OUT%" >> notam_refresh.log
if not "%RC%"=="0" (
    echo %date% %time% - Refresh failed. >> notam_refresh.log
    del "%OUT%" 2>nul
    exit /b 1
)

rem Open the board only when a new summary was written, not on every silent check.
findstr /c:"No change in the published NOTAMs" "%OUT%" >nul 2>&1
if errorlevel 1 if exist "malaysia-metar-board.html" start "" "malaysia-metar-board.html"
del "%OUT%" 2>nul
