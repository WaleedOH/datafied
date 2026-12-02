# Registers the Datafied scheduled task. Run once: powershell -ExecutionPolicy Bypass -File register_task.ps1
# Eight posts a day, every two hours from 07:00 to 21:00 (SLOTS in datafied/pipeline.py). Each run starts 45 minutes
# early because building and reviewing a post takes about 40 minutes; the publisher then waits for the exact time.
# A logon trigger catches up a post missed during a restart (skipped if it is more than 1 hour late).
param([string[]]$StartTimes = @("06:15", "08:15", "10:15", "12:15", "14:15", "16:15", "18:15", "20:15"))

$script = Join-Path $PSScriptRoot "run_daily.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$triggers = @($StartTimes | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ })
$logon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$logon.Delay = "PT2M"  # give the network a moment after logon
$triggers += $logon
# StartWhenAvailable: run as soon as possible after a missed start. WakeToRun: wake the PC from sleep.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "Datafied posts" -Action $action -Trigger $triggers -Settings $settings `
    -Description "Builds, checks and publishes the @thedatafied posts every two hours from 07:00 to 21:00" -Force | Out-Null
Unregister-ScheduledTask -TaskName "Datafied daily post" -Confirm:$false -ErrorAction SilentlyContinue
Write-Output "Scheduled 'Datafied posts' to start at $($StartTimes -join ', '), plus a catch-up check at every logon."
