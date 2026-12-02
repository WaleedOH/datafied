# Datafied run on this PC, started by Windows Task Scheduler (see register_task.ps1) at each post time
# and at logon, so a post missed during a restart still goes out if it is at most an hour late.
# Manual run for a specific slot: run_daily.ps1 -Date 2026-12-03 -Slot morning
# 1. prepare: data checks, agents, review   2. push slides to GitHub (Instagram downloads them from there)
# 3. publish to Instagram   4. push the publish history
param([string]$Date, [string]$Slot)

$ErrorActionPreference = "Stop"
$Repo = $PSScriptRoot
$Secrets = Join-Path $env:USERPROFILE ".datafied\secrets.json"
New-Item -ItemType Directory -Force (Join-Path $Repo "logs") | Out-Null
$Log = Join-Path $Repo ("logs\" + (Get-Date -Format "yyyy-MM-dd") + ".log")
Start-Transcript -Path $Log -Append | Out-Null

function Push-Changes($message) {
    # Only post artifacts, never code: a run must not publish half-finished edits.
    foreach ($p in "output", "data", "brand/flags") {
        if (Test-Path (Join-Path $Repo $p)) { git -C $Repo add -A -- $p }
    }
    git -C $Repo diff --cached --quiet
    if ($LASTEXITCODE -ne 0) {
        git -C $Repo commit -q -m $message
        git -C $Repo push -q
        if ($LASTEXITCODE -ne 0) { throw "git push failed" }
    }
}

function Invoke-Slot($Date, $Slot) {
    Write-Output "Running $Date $Slot"
    py -m datafied.pipeline prepare $Date $Slot
    $prepared = $LASTEXITCODE
    Push-Changes "Post for $Date $Slot"
    if ($prepared -ne 0) { throw "No post approved (see output\$Date-$Slot\report.json)" }

    $s = Get-Content $Secrets -Raw | ConvertFrom-Json
    $env:IG_ACCESS_TOKEN = $s.IG_ACCESS_TOKEN
    $env:IG_USER_ID = $s.IG_USER_ID
    $env:PUBLIC_BASE_URL = "https://raw.githubusercontent.com/WaleedOH/datafied/main"
    py -m datafied.pipeline publish $Date $Slot
    if ($LASTEXITCODE -ne 0) { throw "Publish failed" }
    Push-Changes "Publish history $Date $Slot"
}

try {
    Set-Location $Repo
    $env:PYTHONIOENCODING = "utf-8"
    git pull -q --ff-only

    if ($Slot) {
        Invoke-Slot $Date $Slot
    } else {
        # Slots are two hours apart. A run that started late (after a restart) can still be busy when the next
        # slot's trigger fires, and Task Scheduler skips that trigger, so check once more before exiting.
        $done = @()
        for ($i = 0; $i -lt 2; $i++) {
            $due = (py -m datafied.pipeline due).Trim()
            if ($due -eq "none" -or $done -contains $due) { break }
            $d, $sl = $due -split " "
            $done += $due
            try { Invoke-Slot $d $sl } catch { Write-Output "FAILED $due : $_" }
        }
        if (-not $done) { Write-Output "Nothing due." }
    }
    Write-Output "Done."
}
catch {
    Write-Output "FAILED: $_"
    exit 1
}
finally {
    Stop-Transcript | Out-Null
}
