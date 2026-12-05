# Registers the Datafied scheduled task. Run once: powershell -ExecutionPolicy Bypass -File register_task.ps1
# Starts a run 45 minutes before each post time listed in data/schedule.json (building and reviewing a post takes
# about 40 minutes; the publisher then waits for the exact time). A logon trigger catches up a post missed during a
# restart (skipped if it is more than 1 hour late). Run again after changing data/schedule.json.
param([string[]]$StartTimes)
$hours = @{ "early" = 7; "morning" = 9; "late-morning" = 11; "lunch" = 13; "afternoon" = 15; "late-afternoon" = 17;
            "evening" = 19; "night" = 21 }
if (-not $StartTimes) {
    $slots = (Get-Content (Join-Path $PSScriptRoot "data\schedule.json") -Raw | ConvertFrom-Json).slots
    $StartTimes = @($slots | ForEach-Object { "{0:D2}:15" -f ($hours[$_] - 1) })
}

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
    -Description "Builds, checks and publishes the @thedatafied posts at the times in data/schedule.json" -Force | Out-Null
Unregister-ScheduledTask -TaskName "Datafied daily post" -Confirm:$false -ErrorAction SilentlyContinue
Write-Output "Scheduled 'Datafied posts' to start at $($StartTimes -join ', '), plus a catch-up check at every logon."
