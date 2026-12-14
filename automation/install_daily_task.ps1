# Installs / repairs the daily Windows task for the Harmony SEO pipeline.
#
# Run once from a normal PowerShell window (no admin needed):
#     powershell -ExecutionPolicy Bypass -File .\install_daily_task.ps1
# or double-click INSTALL_AUTOPILOT.bat.
#
# What it fixes:
#   * runs through run_hidden.vbs, so there is no console window that can be
#     closed or Ctrl+C'd - the old task died with 0xC000013A every morning
#   * keeps running on battery and catches up if the machine was off at 11:00
#   * never runs twice at the same time (the pipeline also holds a lock)
#   * daily 11:00, full weekly cycle on Monday (handled inside the pipeline)

param(
    [string]$Time = "11:00",
    [string]$TaskName = "Harmony SEO Daily 11AM"
)

$ErrorActionPreference = "Stop"
$vbs = Join-Path $PSScriptRoot "run_hidden.vbs"
if (-not (Test-Path $vbs)) { throw "Launcher not found: $vbs" }

$when = [datetime]::Today.Add([timespan]::Parse($Time))
$action = New-ScheduledTaskAction -Execute "wscript.exe" `
    -Argument "`"$vbs`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $when
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -RestartCount 2 `
    -RestartInterval (New-TimeSpan -Minutes 15)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Installed '$TaskName' - daily at $Time (hidden, battery-safe)" -ForegroundColor Green
Write-Host "Check it with:"
Write-Host "  Get-ScheduledTaskInfo -TaskName '$TaskName'"
Write-Host "Run it now with:"
Write-Host "  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host ""
Write-Host "Alternative (no Task Scheduler): double-click START_AUTOPILOT.bat"
Write-Host "The two never overlap - the pipeline holds a lock."
