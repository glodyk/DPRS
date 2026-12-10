<#
.SYNOPSIS
  Stop DPRS processes still listening on the DPRS ports (8000 backend, 3000 frontend).
  Use this if a dev window was closed abnormally and a port stays busy.

.DESCRIPTION
  Only processes that belong to THIS DPRS folder are stopped: the command line or the
  executable path of the listening process must contain the repository path (e.g. the
  backend's .venv python or frontend\node_modules\next). Any other program on port 8000 or
  3000 is reported and left running. No Administrator rights are needed.

  -Ports 8000 stops only the backend (used by acceptance test W12 to simulate a crash).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
  powershell -ExecutionPolicy Bypass -File scripts\stop.ps1 -Ports 8000
#>
param([int[]]$Ports = @(8000, 3000))

$Root = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path.TrimEnd('\')

function Get-ProcInfo([int]$ProcId) {
    Get-CimInstance Win32_Process -Filter "ProcessId = $ProcId" -ErrorAction SilentlyContinue
}

function Test-DprsProcess($Info) {
    if (-not $Info) { return $false }
    $text = (("" + $Info.CommandLine) + " " + ("" + $Info.ExecutablePath)).Replace('/', '\')
    return $text.IndexOf($Root, [StringComparison]::OrdinalIgnoreCase) -ge 0
}

# Walk up to the top-most DPRS process of the same kind (uv -> python, node -> next worker),
# so the whole DPRS tree stops and nothing restarts the server. Never climbs into the
# PowerShell window that runs dev.ps1.
function Get-DprsRoot($Info) {
    $top = $Info
    while ($true) {
        $parent = Get-ProcInfo ([int]$top.ParentProcessId)
        if (-not $parent) { break }
        $name = [IO.Path]::GetFileNameWithoutExtension($parent.Name).ToLower()
        if (@('node', 'python', 'pythonw', 'uv') -notcontains $name) { break }
        if (-not (Test-DprsProcess $parent)) { break }
        $top = $parent
    }
    return $top
}

$exitCode = 0
foreach ($port in $Ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) { Write-Host "Port ${port}: bebas"; continue }
    foreach ($procId in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) {
        $info = Get-ProcInfo $procId
        $name = if ($info) { $info.Name } else { "?" }
        if (-not (Test-DprsProcess $info)) {
            Write-Host "Port ${port}: PID $procId ($name) BUKAN proses DPRS dari $Root, tidak dihentikan." -ForegroundColor Yellow
            $exitCode = 3
            continue
        }
        $top = Get-DprsRoot $info
        Write-Host "Port ${port}: menghentikan proses DPRS PID $($top.ProcessId) ($($top.Name)) beserta turunannya"
        & taskkill.exe /PID $top.ProcessId /T /F 2>&1 | Out-Null
    }
}
exit $exitCode
