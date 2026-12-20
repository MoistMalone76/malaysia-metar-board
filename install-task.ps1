$ErrorActionPreference = "Stop"

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $dir) { $dir = (Get-Location).Path }
$dir = $dir.TrimEnd("\")

$userId = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute "cmd.exe" `
    -Argument "/c `"$dir\refresh-notams.cmd`"" `
    -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At 06:00
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited

try {
    Register-ScheduledTask -TaskName "MalaysiaMetarBoard-RefreshNotams" `
        -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
} catch {
    Write-Error "Could not register the scheduled task: $($_.Exception.Message)"
    exit 1
}

$task = Get-ScheduledTask -TaskName "MalaysiaMetarBoard-RefreshNotams" -ErrorAction SilentlyContinue
if (-not $task) {
    Write-Error "Task registration reported success but the task was not found."
    exit 1
}

Write-Output "Task installed (no password, no elevation needed)."
Write-Output "Runs daily at 06:00 while you are logged on."
Write-Output "See README for an always-run (S4U) option."