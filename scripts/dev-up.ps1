# Start VoxLoom API + web with a consistent proxy target.
# Usage (from repo root):  powershell -File scripts/dev-up.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $root "services\api"
$venvPython = Join-Path $apiDir ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Write-Error "Missing $venvPython - create the venv and pip install -r requirements.txt first."
}

function Test-PortFree([int]$Port) {
  return -not [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

# Always clear stale API listeners first so 8010 is preferred.
& (Join-Path $PSScriptRoot "dev-down.ps1") -Ports @(8010, 8011, 8012, 8013)

# Prefer 8010; only fall back if Windows still holds a ghost listener on it.
$apiPort = 8010
if (-not (Test-PortFree 8010)) {
  $apiPort = (8011..8013 | Where-Object { Test-PortFree $_ } | Select-Object -First 1)
  if (-not $apiPort) { Write-Error "No free API port in 8010-8013. Run scripts/dev-down.ps1 or reboot to clear ghost listeners." }
  Write-Warning "Port 8010 is still occupied (stale Windows listener). Using $apiPort."
}

# Stamp the build revision for /health when git is available.
if (-not $env:APP_BUILD_REVISION -and (Get-Command git -ErrorAction SilentlyContinue)) {
  $rev = (git -C $root rev-parse --short HEAD 2>$null)
  if ($LASTEXITCODE -eq 0 -and $rev) { $env:APP_BUILD_REVISION = "$rev".Trim() }
}

$env:DATABASE_URL = $env:DATABASE_URL
if (-not $env:DATABASE_URL) {
  $env:DATABASE_URL = "postgresql+psycopg://voxloom:voxloom@localhost:5433/voxloom"
}
$env:CORS_ORIGINS = "http://localhost:3010"
$env:APP_ENV = "development"
$env:DEMO_WORKSPACE_ENABLED = "false"
$env:PUBLIC_API_URL = "http://localhost:$apiPort"
$env:VOXLOOM_API_PROXY_ORIGIN = "http://127.0.0.1:$apiPort"

# Persist proxy for Next.js
$webEnv = Join-Path $root "apps\web\.env.local"
@"
NEXT_PUBLIC_API_URL=/api
PUBLIC_API_URL=http://localhost:$apiPort
VOXLOOM_API_PROXY_ORIGIN=http://127.0.0.1:$apiPort
NEXT_PUBLIC_SESSION_COOKIE=voxloom_session
"@ | Set-Content -Path $webEnv -Encoding utf8

Write-Host "API -> http://127.0.0.1:$apiPort"
Write-Host "Web -> http://localhost:3010  (proxy $env:VOXLOOM_API_PROXY_ORIGIN)"
Write-Host "Login: owner@example.com / owner-change-me"

Start-Process -FilePath $venvPython -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","$apiPort") -WorkingDirectory $apiDir

# Wait for the API to answer /health before starting the web app.
$healthUrl = "http://127.0.0.1:$apiPort/health"
$healthy = $false
for ($i = 0; $i -lt 60; $i++) {
  try {
    $res = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 2
    if ($res.StatusCode -eq 200) { $healthy = $true; break }
  } catch {
    # API not up yet - retry.
  }
  Start-Sleep -Milliseconds 500
}
if (-not $healthy) {
  Write-Error "API did not return 200 from $healthUrl within 30s. Check the uvicorn window for errors."
}
Write-Host "API healthy: $healthUrl"

Set-Location $root
pnpm --filter @voxloom/web dev
