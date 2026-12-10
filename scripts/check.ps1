<#
.SYNOPSIS
  Acceptance test W5: run every automated check (same as scripts/check.sh) on Windows.

.DESCRIPTION
  All steps run even if one fails, then a PASS/FAIL table is printed. pytest lists every
  failed, errored and skipped test with its reason (-rfEs). Exit code 0 only if all pass.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\check.ps1
#>
$Root = Split-Path -Parent $PSScriptRoot
$env:NEXT_TELEMETRY_DISABLED = "1"
$be = Join-Path $Root "backend"
$fe = Join-Path $Root "frontend"

$steps = @(
    @{ Title = "backend: ruff check";  Dir = $be; Exe = "uv";      Args = @("run", "ruff", "check", ".") },
    @{ Title = "backend: ruff format"; Dir = $be; Exe = "uv";      Args = @("run", "ruff", "format", "--check", ".") },
    @{ Title = "backend: mypy";        Dir = $be; Exe = "uv";      Args = @("run", "mypy", "app", "tests") },
    @{ Title = "backend: pytest";      Dir = $be; Exe = "uv";      Args = @("run", "pytest", "-q", "-rfEs") },
    @{ Title = "backend: openapi";     Dir = $be; Exe = "uv";      Args = @("run", "python", "scripts/export_openapi.py", "--check") },
    @{ Title = "frontend: lint";       Dir = $fe; Exe = "npm.cmd"; Args = @("run", "lint") },
    @{ Title = "frontend: unit tests"; Dir = $fe; Exe = "npm.cmd"; Args = @("test") },
    @{ Title = "frontend: typecheck";  Dir = $fe; Exe = "npm.cmd"; Args = @("run", "typecheck") },
    @{ Title = "frontend: build";      Dir = $fe; Exe = "npm.cmd"; Args = @("run", "build") }
)

$results = @()
foreach ($s in $steps) {
    Write-Host "== $($s.Title) ==" -ForegroundColor Cyan
    Push-Location $s.Dir
    try {
        & $s.Exe @($s.Args)
        $code = $LASTEXITCODE
    } catch {
        Write-Host $_ -ForegroundColor Red
        $code = -1
    } finally {
        Pop-Location
    }
    $results += [pscustomobject]@{ Langkah = $s.Title; Hasil = $(if ($code -eq 0) { "PASS" } else { "FAIL (exit $code)" }) }
}

Write-Host ""
Write-Host "== Ringkasan W5 ==" -ForegroundColor Cyan
foreach ($r in $results) {
    $color = if ($r.Hasil -eq "PASS") { "Green" } else { "Red" }
    Write-Host ("  {0,-6} {1}" -f $r.Hasil.Split(' ')[0], $r.Langkah) -ForegroundColor $color
}
if (@($results | Where-Object { $_.Hasil -ne "PASS" }).Count -eq 0) {
    Write-Host "ALL CHECKS PASSED" -ForegroundColor Green
    exit 0
}
Write-Host "CHECKS FAILED: kirim seluruh output di atas (termasuk bagian 'short test summary info')." -ForegroundColor Red
exit 1
