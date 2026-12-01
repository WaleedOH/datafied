# Daily Datafied run on this PC. Started by Windows Task Scheduler (see register_task.ps1).
# 1. prepare: data checks, agents, review   2. push slides to GitHub (Instagram downloads them from there)
# 3. publish to Instagram   4. push the publish history

$ErrorActionPreference = "Stop"
$Repo = $PSScriptRoot
$Secrets = Join-Path $env:USERPROFILE ".datafied\secrets.json"
$Today = Get-Date -Format "yyyy-MM-dd"
New-Item -ItemType Directory -Force (Join-Path $Repo "logs") | Out-Null
$Log = Join-Path $Repo "logs\$Today.log"
Start-Transcript -Path $Log -Append | Out-Null

function Push-Changes($message) {
    git -C $Repo add output data
    git -C $Repo diff --cached --quiet
    if ($LASTEXITCODE -ne 0) {
        git -C $Repo commit -q -m $message
        git -C $Repo push -q
        if ($LASTEXITCODE -ne 0) { throw "git push failed" }
    }
}

try {
    Set-Location $Repo
    $env:PYTHONIOENCODING = "utf-8"
    git pull -q --ff-only

    py -m datafied.pipeline prepare
    $prepared = $LASTEXITCODE
    Push-Changes "Post for $Today"
    if ($prepared -ne 0) { throw "No post approved today (see output\$Today\report.json)" }

    if (Test-Path $Secrets) {
        $s = Get-Content $Secrets -Raw | ConvertFrom-Json
        $env:IG_ACCESS_TOKEN = $s.IG_ACCESS_TOKEN
        $env:IG_USER_ID = $s.IG_USER_ID
        $env:PUBLIC_BASE_URL = "https://raw.githubusercontent.com/WaleedOH/datafied/main"
    }
    py -m datafied.pipeline publish
    if ($LASTEXITCODE -ne 0) { throw "Publish failed" }
    Push-Changes "Publish history $Today"
    Write-Output "Done."
}
catch {
    Write-Output "FAILED: $_"
    exit 1
}
finally {
    Stop-Transcript | Out-Null
}
