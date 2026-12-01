# Registers the Datafied scheduled task. Run once: powershell -ExecutionPolicy Bypass -File register_task.ps1
# Triggers: the two post times (see SLOTS in datafied/pipeline.py) and every logon, so a post missed
# during a restart goes out when the PC is back (run_daily.ps1 skips it if it is more than 4 hours late).
param([string]$Morning = "09:00", [string]$Evening = "21:00")

$script = Join-Path $PSScriptRoot "run_daily.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$triggers = @(
    (New-ScheduledTaskTrigger -Daily -At $Morning),
    (New-ScheduledTaskTrigger -Daily -At $Evening),
    (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME")
)
$triggers[2].Delay = "PT2M"  # give the network a moment after logon
# StartWhenAvailable: run as soon as possible after a missed start. WakeToRun: wake the PC from sleep.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "Datafied posts" -Action $action -Trigger $triggers -Settings $settings `
    -Description "Builds, checks and publishes the @thedatafied posts at $Morning and $Evening" -Force | Out-Null
Unregister-ScheduledTask -TaskName "Datafied daily post" -Confirm:$false -ErrorAction SilentlyContinue
Write-Output "Scheduled 'Datafied posts' at $Morning and $Evening, plus a catch-up check at every logon."
