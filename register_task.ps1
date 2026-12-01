# Registers the daily Windows scheduled task. Run once: powershell -ExecutionPolicy Bypass -File register_task.ps1
param([string]$At = "17:00")

$script = Join-Path $PSScriptRoot "run_daily.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable: if the PC was asleep or off at the scheduled time, run as soon as it is back.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "Datafied daily post" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Builds, checks and publishes the daily @thedatafied post" -Force | Out-Null
Write-Output "Scheduled 'Datafied daily post' every day at $At."
