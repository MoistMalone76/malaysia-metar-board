$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$files = @(
    "install-task.cmd",
    "install-task.ps1",
    "malaysia-metar-board.html",
    "notams-my.js",
    "notams-my.json",
    "parse_notam_summary.py",
    "README.md",
    "HOW-TO-USE.md",
    "refresh-notams.cmd"
)
foreach ($f in $files) {
    if (-not (Test-Path (Join-Path $root $f))) { throw "Missing file: $f" }
}

$zipPath = Join-Path $env:TEMP "mmb_build.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath }
Compress-Archive -Path ($files | ForEach-Object { Join-Path $root $_ }) -DestinationPath $zipPath -Force

$bytes = [IO.File]::ReadAllBytes($zipPath)
$b64 = [Convert]::ToBase64String($bytes)

$head = @'
@echo off
setlocal
set "DEFAULT=%USERPROFILE%\MalaysiaMetarBoard"
set /p "TARGET=Install folder [%DEFAULT%]: "
rem Strip quotes first so the empty check below does not break on spaced paths.
set "TARGET=%TARGET:"=%"
if "%TARGET%"=="" set "TARGET=%DEFAULT%"

if not exist "%TARGET%" mkdir "%TARGET%"
if not exist "%TARGET%" (
    echo Could not create folder: %TARGET%
    pause
    exit /b 1
)

set "PAYLOAD=%TEMP%\mmb_payload.zip"
set "INSTALLER=%~f0"

echo Extracting...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $cmd=$env:INSTALLER; $lines=Get-Content -LiteralPath $cmd; $i=[Array]::IndexOf($lines,'::PAYLOAD_START'); if ($i -lt 0) { throw 'payload marker not found' }; $b64=($lines[($i+1)..($lines.Length-1)]) -join ''; [IO.File]::WriteAllBytes($env:PAYLOAD,[Convert]::FromBase64String($b64)); Expand-Archive -Path $env:PAYLOAD -DestinationPath $env:TARGET -Force"
set "EXTRACT_RC=%errorlevel%"
del "%PAYLOAD%" 2>nul
if not "%EXTRACT_RC%"=="0" (
    echo Extraction failed.
    pause
    exit /b 1
)

if not exist "%TARGET%\malaysia-metar-board.html" (
    echo Extraction did not produce expected files.
    pause
    exit /b 1
)

set "PS1=%TARGET%\install-task.ps1"
if exist "%PS1%" (
    echo Registering daily refresh task...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
    if errorlevel 1 (
        echo Task registration failed. You can run install-task.cmd later.
    )
)

where python >nul 2>&1
if errorlevel 1 (
    echo.
    echo NOTE: Python was not found on PATH. The board opens fine,
    echo but the daily NOTAM refresh needs Python installed.
)

echo.
echo Done. Opening the board...
start "" "%TARGET%\malaysia-metar-board.html"
pause
goto :eof
::PAYLOAD_START
'@

$lines = [System.Collections.Generic.List[string]]::new()
for ($i = 0; $i -lt $b64.Length; $i += 76) {
    $len = [Math]::Min(76, $b64.Length - $i)
    $lines.Add($b64.Substring($i, $len))
}
$payload = $lines -join "`r`n"

$head = $head.TrimEnd("`r", "`n") + "`r`n"
$out = $head + $payload + "`r`n"
[IO.File]::WriteAllText((Join-Path $root "MalaysiaMetarBoardInstaller.cmd"), $out, [Text.Encoding]::ASCII)

Remove-Item $zipPath -ErrorAction SilentlyContinue
Write-Output "Built MalaysiaMetarBoardInstaller.cmd"
