$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$logDir = Join-Path $projectRoot "artifacts\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$env:PUBLIC_BASE_URL = "http://127.0.0.1:8001"
$env:LOCAL_ALLOW_REVIEW_MEDIA = "true"

$existing = Get-NetTCPConnection -LocalPort 8001 -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty OwningProcess -Unique
foreach ($processId in $existing) {
  $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
  if ($process -and $process.Path -like "$backendRoot*") {
    Stop-Process -Id $processId -Force
  }
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$logPath = Join-Path $logDir "backend-$timestamp.log"
Set-Location $backendRoot
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --access-log 2>&1 |
  Tee-Object -FilePath $logPath
