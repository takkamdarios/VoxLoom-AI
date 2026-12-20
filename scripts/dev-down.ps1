# Stop VoxLoom dev processes listening on the web (3010) and API (8010-8013) ports.
# Usage (from repo root):  powershell -File scripts/dev-down.ps1

param(
  [int[]]$Ports = @(3010, 8010, 8011, 8012, 8013)
)

$ErrorActionPreference = "Continue"

function Stop-PortListeners([int[]]$PortList) {
  foreach ($port in $PortList) {
    $conns = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if (-not $conns) { continue }
    # NOTE: never name a variable $pid / $PID — it is read-only in PowerShell.
    $ownerIds = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($ownerId in $ownerIds) {
      # 0 / 4 are the Idle and System pseudo-processes; never touch them.
      if ($ownerId -le 4 -or $ownerId -eq $PID) { continue }
      $proc = Get-Process -Id $ownerId -ErrorAction SilentlyContinue
      if (-not $proc) {
        Write-Warning "Port ${port}: owner pid $ownerId no longer exists (stale listener)."
        continue
      }
      try {
        Stop-Process -Id $ownerId -Force -ErrorAction Stop
        Write-Host "Stopped $($proc.ProcessName) (pid $ownerId) on port $port"
      } catch {
        Write-Warning "Port ${port}: could not stop $($proc.ProcessName) (pid $ownerId): $($_.Exception.Message)"
      }
    }
  }
}

Stop-PortListeners $Ports

Start-Sleep -Milliseconds 500
$remaining = @()
foreach ($port in $Ports) {
  if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) { $remaining += $port }
}
if ($remaining.Count -gt 0) {
  Write-Warning ("Still listening on: " + ($remaining -join ", "))
} else {
  Write-Host "Ports free: $($Ports -join ', ')"
}
