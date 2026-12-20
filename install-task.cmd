@echo off
setlocal
cd /d "%~dp0"
echo Registering daily refresh task...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-task.ps1"
if errorlevel 1 (
    echo.
    echo Task registration failed. See the message above.
    pause
    exit /b 1
)
echo.
echo Done.
pause