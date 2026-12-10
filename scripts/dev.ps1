<#
.SYNOPSIS
  Start the DPRS backend (127.0.0.1:8000) and frontend (127.0.0.1:3000) in THIS window.

.DESCRIPTION
  Both processes run as children of this script and share this console, so their logs
  appear here. Press Ctrl+C once to stop BOTH. The script always cleans up the full
  process trees (uv -> python, node -> next workers) with taskkill, so no orphan keeps the ports
  busy. If a previous run was killed abnormally, use scripts\stop.ps1.

  Works on Windows PowerShell 5.1 and PowerShell 7+.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
#>
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$env:NEXT_TELEMETRY_DISABLED = "1"

function Assert-Command([string]$Name, [string]$Hint) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        Write-Host "ERROR: '$Name' tidak ditemukan. $Hint" -ForegroundColor Red
        exit 1
    }
}

function Assert-PortFree([int]$Port) {
    $busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        $procIds = ($busy | Select-Object -ExpandProperty OwningProcess -Unique) -join ", "
        Write-Host "ERROR: port $Port sudah dipakai (PID $procIds). Jika itu DPRS yang tertinggal, jalankan scripts\stop.ps1 (hanya menghentikan proses DPRS). Jika program lain, tutup program itu atau ubah port." -ForegroundColor Red
        exit 1
    }
}

function Stop-Tree($Process) {
    if ($Process -and -not $Process.HasExited) {
        # /T = whole tree (uv -> python, node -> next workers), /F = force
        & taskkill.exe /PID $Process.Id /T /F 2>&1 | Out-Null
    }
}

Assert-Command "uv" "Instal uv: lihat README, bagian Windows."
Assert-Command "node" "Instal Node.js LTS: lihat README, bagian Windows."
if (-not (Test-Path (Join-Path $Backend ".venv"))) {
    Write-Host "ERROR: dependensi backend belum terpasang. Jalankan: cd backend; uv sync" -ForegroundColor Red; exit 1
}
if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    Write-Host "ERROR: dependensi frontend belum terpasang. Jalankan: cd frontend; npm install" -ForegroundColor Red; exit 1
}
Assert-PortFree 8000
Assert-PortFree 3000

$backendProc = $null
$frontendProc = $null
try {
    $backendProc = Start-Process -FilePath "uv" -ArgumentList @("run", "python", "-m", "app") `
        -WorkingDirectory $Backend -NoNewWindow -PassThru
    # Run Next.js with node directly (not npm.cmd): a .cmd batch file would show
    # "Terminate batch job (Y/N)?" on Ctrl+C and could leave the console waiting.
    $nextBin = Join-Path $Frontend "node_modules\next\dist\bin\next"
    $frontendProc = Start-Process -FilePath "node" `
        -ArgumentList @("`"$nextBin`"", "dev", "--hostname", "127.0.0.1", "--port", "3000") `
        -WorkingDirectory $Frontend -NoNewWindow -PassThru

    Write-Host ""
    Write-Host "DPRS berjalan:" -ForegroundColor Green
    Write-Host "  UI  : http://127.0.0.1:3000"
    Write-Host "  API : http://127.0.0.1:8000/api/v1/docs"
    Write-Host "Tekan Ctrl+C untuk menghentikan keduanya." -ForegroundColor Yellow
    Write-Host ""

    # If either process exits (crash or Ctrl+C), stop the other one too.
    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }
    if ($backendProc.HasExited) { Write-Host "Backend berhenti (exit $($backendProc.ExitCode))." -ForegroundColor Yellow }
    if ($frontendProc.HasExited) { Write-Host "Frontend berhenti (exit $($frontendProc.ExitCode))." -ForegroundColor Yellow }
}
finally {
    # Runs on normal exit and on Ctrl+C.
    Stop-Tree $backendProc
    Stop-Tree $frontendProc
    Write-Host "DPRS dihentikan."
}
