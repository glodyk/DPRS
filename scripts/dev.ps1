# Start backend (127.0.0.1:8000) and frontend (127.0.0.1:3000) in two windows.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$env:NEXT_TELEMETRY_DISABLED = "1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; uv run python -m app"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:NEXT_TELEMETRY_DISABLED='1'; cd '$Root\frontend'; npm run dev"

Write-Host "DPRS: buka http://127.0.0.1:3000 (API: http://127.0.0.1:8000/api/v1/docs)"
