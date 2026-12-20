# Start VoxLoom API + web with a consistent proxy target.
# Usage (from repo root):  powershell -File scripts/dev-up.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $root "services\api"
$venvPython = Join-Path $apiDir ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Write-Error "Missing $venvPython — create the venv and pip install -r requirements.txt first."
}

# Prefer 8010; fall back to 8011 if Windows holds a ghost listener on 8010.
function Test-PortFree([int]$Port) {
  $inUse = netstat -ano | Select-String ":$Port\s+.*LISTENING"
  return -not [bool]$inUse
}

$apiPort = 8010
if (-not (Test-PortFree 8010)) {
  Write-Warning "Port 8010 is occupied (often a stale Windows listener). Using 8011."
  $apiPort = 8011
}

$env:DATABASE_URL = $env:DATABASE_URL
if (-not $env:DATABASE_URL) {
  $env:DATABASE_URL = "postgresql+psycopg://voxloom:voxloom@localhost:5433/voxloom"
}
$env:CORS_ORIGINS = "http://localhost:3010"
$env:APP_ENV = "development"
$env:DEMO_WORKSPACE_ENABLED = "false"
$env:VOXLOOM_API_PROXY_ORIGIN = "http://127.0.0.1:$apiPort"

# Persist proxy for Next.js
$webEnv = Join-Path $root "apps\web\.env.local"
@"
NEXT_PUBLIC_API_URL=/api
VOXLOOM_API_PROXY_ORIGIN=http://127.0.0.1:$apiPort
NEXT_PUBLIC_SESSION_COOKIE=voxloom_session
"@ | Set-Content -Path $webEnv -Encoding utf8

Write-Host "API -> http://127.0.0.1:$apiPort"
Write-Host "Web -> http://localhost:3010  (proxy $env:VOXLOOM_API_PROXY_ORIGIN)"
Write-Host "Login: owner@example.com / owner-change-me"

Start-Process -FilePath $venvPython -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","$apiPort") -WorkingDirectory $apiDir
Start-Sleep -Seconds 2
Set-Location $root
pnpm --filter @voxloom/web dev
