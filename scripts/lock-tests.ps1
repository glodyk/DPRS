<#
.SYNOPSIS
  Acceptance test W5b: run the three DuckDB lock tests N times (default 5) and report PASS/FAIL.

.DESCRIPTION
  Runs exactly these tests by name (not the whole suite):
    1. test_other_process_cannot_open_while_open_and_can_after_close  (2 variants: ro, rw)
    2. test_second_open_in_same_process_reports_lock_from_other_process
    3. test_cli_when_stopped_and_when_running
  Every round must EXECUTE all 4 test items (counted from pytest's JUnit report): a round in
  which a test was skipped, deselected or not collected counts as FAIL. On failure the real
  error is printed, followed by scripts\diagnose_lock.py (temporary database, no DPRS data).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1
  powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1 -Rounds 10
#>
param([int]$Rounds = 5)

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Module = "tests/integration/test_database.py"
$Tests = @(
    "${Module}::test_other_process_cannot_open_while_open_and_can_after_close",
    "${Module}::test_second_open_in_same_process_reports_lock_from_other_process",
    "${Module}::test_cli_when_stopped_and_when_running"
)
$ExpectedItems = 4   # first test runs twice (ro, rw)
$Report = Join-Path ([IO.Path]::GetTempPath()) "dprs-lock-tests.xml"

Push-Location $Backend
$failedRounds = 0
try {
    for ($round = 1; $round -le $Rounds; $round++) {
        Write-Host "== Putaran $round/$Rounds ==" -ForegroundColor Cyan
        if (Test-Path $Report) { Remove-Item $Report -Force }
        $output = & uv run pytest -p no:cacheprovider -q -rA --tb=long "--junitxml=$Report" @Tests 2>&1
        $code = $LASTEXITCODE
        $ok = $true
        if (-not (Test-Path $Report)) {
            Write-Host "  FAIL  pytest tidak menghasilkan laporan (exit $code)" -ForegroundColor Red
            $ok = $false
        } else {
            [xml]$xml = Get-Content $Report -Raw
            $cases = @($xml.SelectNodes("//testcase"))
            foreach ($case in $cases) {
                $label = "$($case.name)"
                if ($case.failure -or $case.error) {
                    Write-Host "  FAIL  $label" -ForegroundColor Red; $ok = $false
                } elseif ($case.skipped) {
                    Write-Host "  FAIL  $label (skipped: $($case.skipped.message))" -ForegroundColor Red; $ok = $false
                } else {
                    Write-Host "  PASS  $label" -ForegroundColor Green
                }
            }
            if ($cases.Count -ne $ExpectedItems) {
                Write-Host "  FAIL  jumlah test yang dijalankan $($cases.Count), seharusnya $ExpectedItems" -ForegroundColor Red
                $ok = $false
            }
        }
        if ($code -ne 0) { $ok = $false }
        if (-not $ok) {
            $failedRounds++
            Write-Host "---- output pytest putaran $round ----" -ForegroundColor Yellow
            $output | ForEach-Object { Write-Host $_ }
        }
    }

    Write-Host ""
    if ($failedRounds -eq 0) {
        Write-Host "W5b PASS: $Rounds/$Rounds putaran, $ExpectedItems test lock lulus di setiap putaran." -ForegroundColor Green
        exit 0
    }
    Write-Host "W5b FAIL: $failedRounds dari $Rounds putaran gagal." -ForegroundColor Red
    Write-Host "---- diagnosis lock (database sementara, bukan data DPRS) ----" -ForegroundColor Yellow
    & uv run python scripts/diagnose_lock.py
    Write-Host "Kirim seluruh output di atas untuk dianalisis." -ForegroundColor Yellow
    exit 1
}
finally {
    Pop-Location
    if (Test-Path $Report) { Remove-Item $Report -Force -ErrorAction SilentlyContinue }
}
