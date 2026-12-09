<#
.SYNOPSIS
  Run every automated check (same as scripts/check.sh) on Windows.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\check.ps1
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$env:NEXT_TELEMETRY_DISABLED = "1"

function Invoke-Step([string]$Title, [string]$Dir, [string]$Exe, [string[]]$Arguments) {
    Write-Host "== $Title ==" -ForegroundColor Cyan
    Push-Location $Dir
    try {
        & $Exe @Arguments
        if ($LASTEXITCODE -ne 0) { throw "GAGAL: $Title (exit $LASTEXITCODE)" }
    }
    finally { Pop-Location }
}

$be = Join-Path $Root "backend"
$fe = Join-Path $Root "frontend"
try {
    Invoke-Step "backend: ruff check"   $be "uv" @("run", "ruff", "check", ".")
    Invoke-Step "backend: ruff format"  $be "uv" @("run", "ruff", "format", "--check", ".")
    Invoke-Step "backend: mypy"         $be "uv" @("run", "mypy", "app", "tests")
    Invoke-Step "backend: pytest"       $be "uv" @("run", "pytest", "-q")
    Invoke-Step "backend: openapi"      $be "uv" @("run", "python", "scripts/export_openapi.py", "--check")
    Invoke-Step "frontend: lint"        $fe "npm.cmd" @("run", "lint")
    Invoke-Step "frontend: typecheck"   $fe "npm.cmd" @("run", "typecheck")
    Invoke-Step "frontend: build"       $fe "npm.cmd" @("run", "build")
    Write-Host "ALL CHECKS PASSED" -ForegroundColor Green
}
catch {
    Write-Host $_ -ForegroundColor Red
    exit 1
}
