<#
.SYNOPSIS
  Regression tests for scripts\stop.ps1 (process ownership on ports 8000/3000).

.DESCRIPTION
  Uses ports 8000 and 3000: stop DPRS first. Starts only throw-away processes
  (python -m http.server, the DPRS backend/frontend from this folder) and checks that
  stop.ps1 stops exactly the DPRS ones. Prints PASS/FAIL per case; exit 0 only if all pass.

  Cases
    1 foreign python on 8000                                  -> left running, exit 3
    2 foreign python started by a foreign python              -> left running, exit 3
    3 foreign python started with working directory in DPRS   -> left running, exit 3
    4 venv python (DPRS) starting the BASE interpreter, which listens (launcher pattern,
      user's W12 finding: child runs from %APPDATA%\uv\python)   -> both stopped, exit 0
    5 real backend: uv run python -m app                       -> stopped, exit 0
    6 real frontend: node next dev (skipped with -SkipFrontend) -> stopped, not respawned

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\tests\stop.tests.ps1
#>
param(
    [switch]$SkipFrontend,
    [string]$StopScript = ""   # test another copy of stop.ps1 (CI: reproduce the old bug)
)

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Stop = if ($StopScript) { (Resolve-Path $StopScript).Path } else { Join-Path $Root "scripts\stop.ps1" }
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"
$failures = 0
$results = [ordered]@{}

function Wait-Port([int]$Port, [bool]$Listening, [int]$Seconds = 90) {
    for ($i = 0; $i -lt $Seconds * 2; $i++) {
        $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ([bool]$c -eq $Listening) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Get-Listener([int]$Port) {
    $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { Get-CimInstance Win32_Process -Filter "ProcessId = $($c.OwningProcess)" }
}

function Invoke-Stop([string[]]$Extra) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $Stop @Extra 2>&1
    $out | ForEach-Object { Write-Host "    | $_" }
    return $LASTEXITCODE
}

function Report([string]$Name, [bool]$Ok, [string]$Detail = "") {
    $script:results[$Name.Split(' ')[0]] = $(if ($Ok) { "PASS" } else { "FAIL $Detail" })
    if ($Ok) { Write-Host "PASS  $Name" -ForegroundColor Green }
    else { Write-Host "FAIL  $Name $Detail" -ForegroundColor Red; $script:failures++ }
}

function Kill-Tree([int]$ProcId) { & taskkill.exe /PID $ProcId /T /F 2>&1 | Out-Null }

function Get-ForeignPython {
    # A python.exe outside this repository (the base interpreter of the venv).
    $base = & $VenvPython -c "import sys; print(sys._base_executable)"
    if ($base.Trim().ToLower().StartsWith($Root.ToLower())) { throw "base interpreter is inside the repo: $base" }
    return $base.Trim()
}

if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { throw "Port 8000 sedang dipakai. Hentikan DPRS/program lain dulu." }
$foreignPy = Get-ForeignPython
Write-Host "Repo           : $Root"
Write-Host "Foreign python : $foreignPy"
$serve = "import http.server as h; h.ThreadingHTTPServer(('127.0.0.1', 8000), h.SimpleHTTPRequestHandler).serve_forever()"
$spawn = "import subprocess, sys; subprocess.run([sys.argv[1], '-c', sys.argv[2]])"

# 1 ------------------------------------------------------------------------------------
$p = Start-Process $foreignPy -ArgumentList @('-c', "`"$serve`"") -WorkingDirectory $env:TEMP -PassThru -WindowStyle Hidden
$up = Wait-Port 8000 $true
$code = Invoke-Stop @('-Ports', '8000')
$alive = [bool](Get-Process -Id $p.Id -ErrorAction SilentlyContinue)
Report "1 foreign python dibiarkan" ($up -and $code -eq 3 -and $alive) "(up=$up exit=$code alive=$alive)"
Kill-Tree $p.Id; [void](Wait-Port 8000 $false)

# 2 ------------------------------------------------------------------------------------
$p = Start-Process $foreignPy -ArgumentList @('-c', "`"$spawn`"", "`"$foreignPy`"", "`"$serve`"") -WorkingDirectory $env:TEMP -PassThru -WindowStyle Hidden
$up = Wait-Port 8000 $true
$listener = Get-Listener 8000
$code = Invoke-Stop @('-Ports', '8000')
$alive = $listener -and [bool](Get-Process -Id $listener.ProcessId -ErrorAction SilentlyContinue)
Report "2 foreign python dari parent foreign dibiarkan" ($up -and $code -eq 3 -and $alive) "(up=$up exit=$code alive=$alive)"
Kill-Tree $p.Id; [void](Wait-Port 8000 $false)

# 3 ------------------------------------------------------------------------------------
$p = Start-Process $foreignPy -ArgumentList @('-c', "`"$serve`"") -WorkingDirectory $Backend -PassThru -WindowStyle Hidden
$up = Wait-Port 8000 $true
$code = Invoke-Stop @('-Ports', '8000')
$alive = [bool](Get-Process -Id $p.Id -ErrorAction SilentlyContinue)
Report "3 foreign python dengan working dir di DPRS dibiarkan" ($up -and $code -eq 3 -and $alive) "(up=$up exit=$code alive=$alive)"
Kill-Tree $p.Id; [void](Wait-Port 8000 $false)

# 4 ------------------------------------------------------------------------------------
$p = Start-Process $VenvPython -ArgumentList @('-c', "`"$spawn`"", "`"$foreignPy`"", "`"$serve`"") -WorkingDirectory $Backend -PassThru -WindowStyle Hidden
$up = Wait-Port 8000 $true
$listener = Get-Listener 8000
$outside = $listener -and -not ("" + $listener.ExecutablePath).ToLower().StartsWith($Root.ToLower())
$code = Invoke-Stop @('-Ports', '8000')
$freed = Wait-Port 8000 $false 30
$parentGone = -not (Get-Process -Id $p.Id -ErrorAction SilentlyContinue)
Report "4 child di luar repo dari parent venv DPRS dihentikan" ($up -and $outside -and $code -eq 0 -and $freed -and $parentGone) "(up=$up childOutside=$outside exit=$code freed=$freed parentGone=$parentGone)"
if (-not $parentGone) { Kill-Tree $p.Id }

# 5 ------------------------------------------------------------------------------------
$p = Start-Process uv -ArgumentList @('run', 'python', '-m', 'app') -WorkingDirectory $Backend -PassThru -WindowStyle Hidden
$up = Wait-Port 8000 $true
$listener = Get-Listener 8000
if ($listener) { Write-Host "    listener: $($listener.ProcessId) $($listener.ExecutablePath) | $($listener.CommandLine)" }
$code = Invoke-Stop @('-Ports', '8000')
$freed = Wait-Port 8000 $false 30
Report "5 backend DPRS (uv run python -m app) dihentikan" ($up -and $code -eq 0 -and $freed) "(up=$up exit=$code freed=$freed)"
if (-not $freed) { Kill-Tree $p.Id }

# 6 ------------------------------------------------------------------------------------
if (-not $SkipFrontend) {
    $next = Join-Path $Frontend "node_modules\next\dist\bin\next"
    $p = Start-Process node -ArgumentList @("`"$next`"", 'dev', '--hostname', '127.0.0.1', '--port', '3000') -WorkingDirectory $Frontend -PassThru -WindowStyle Hidden
    $up = Wait-Port 3000 $true 120
    $code = Invoke-Stop @('-Ports', '3000')
    $freed = Wait-Port 3000 $false 30
    Start-Sleep -Seconds 3
    $respawned = [bool](Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue)
    Report "6 frontend DPRS (next dev) dihentikan" ($up -and $code -eq 0 -and $freed -and -not $respawned) "(up=$up exit=$code freed=$freed respawned=$respawned)"
    if (-not $freed) { Kill-Tree $p.Id }
}

$summary = ($results.GetEnumerator() | ForEach-Object { "case $($_.Key): $($_.Value)" }) -join "; "
if ($env:GITHUB_ACTIONS) { Write-Host "::notice title=stop.tests ($(Split-Path -Leaf $Stop))::$summary" }
$results | ConvertTo-Json | Set-Content (Join-Path $env:TEMP "dprs-stop-tests.json")
Write-Host ""
if ($failures -eq 0) { Write-Host "stop.ps1 tests: ALL PASS" -ForegroundColor Green; exit 0 }
Write-Host "stop.ps1 tests: $failures FAIL" -ForegroundColor Red
exit 1
