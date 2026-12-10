<#
.SYNOPSIS
  Stop DPRS processes still listening on the DPRS ports (8000 backend, 3000 frontend).
  Use this if a dev window was closed abnormally and a port stays busy.

.DESCRIPTION
  Only processes that belong to THIS DPRS folder are stopped. A listening process belongs
  to DPRS when it, or one of its ancestors, runs from this folder (its command line or
  executable path contains the repository path), e.g.:

    D:\DPRS\backend\.venv\Scripts\python.exe -m app        <- venv launcher (in DPRS)
      +- ...\AppData\Roaming\uv\python\...\python.exe -m app  <- real interpreter, listens

  On Windows the venv python.exe is a small launcher that starts the base interpreter as a
  CHILD process, so the process that owns the port is usually outside the repository.

  Every step up the ancestry is validated:
    * only python / pythonw / uv / node processes are followed (never PowerShell, cmd,
      explorer, ...), at most 6 levels;
    * the parent must have been created BEFORE the child (a reused parent PID is rejected).
  Any other program on port 8000 or 3000 is reported and left running (exit 3).
  The top-most DPRS process is stopped together with its children (taskkill /T /F).
  No Administrator rights are needed.

  -Ports 8000 stops only the backend (acceptance test W12 uses it to simulate a crash).
  -WhatIf  only reports what would be stopped.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
  powershell -ExecutionPolicy Bypass -File scripts\stop.ps1 -Ports 8000
#>
param(
    [int[]]$Ports = @(8000, 3000),
    [switch]$WhatIf
)

$Root = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path.TrimEnd('\')
$Followable = @('python', 'pythonw', 'uv', 'node')
$MaxDepth = 6

function Get-ProcInfo([int]$ProcId) {
    if ($ProcId -le 0) { return $null }
    Get-CimInstance Win32_Process -Filter "ProcessId = $ProcId" -ErrorAction SilentlyContinue
}

function Get-ShortName($Info) {
    [IO.Path]::GetFileNameWithoutExtension("" + $Info.Name).ToLower()
}

# The process itself runs from this DPRS folder.
function Test-InRoot($Info) {
    if (-not $Info) { return $false }
    $text = (("" + $Info.CommandLine) + " " + ("" + $Info.ExecutablePath)).Replace('/', '\')
    return $text.IndexOf($Root + '\', [StringComparison]::OrdinalIgnoreCase) -ge 0
}

# Validated parent: exists, is a followable kind, and was created before the child.
function Get-ValidParent($Info) {
    $parent = Get-ProcInfo ([int]$Info.ParentProcessId)
    if (-not $parent) { return $null }
    if ($Followable -notcontains (Get-ShortName $parent)) { return $null }
    if ($parent.CreationDate -and $Info.CreationDate -and $parent.CreationDate -gt $Info.CreationDate) {
        return $null   # parent PID was reused by a newer, unrelated process
    }
    return $parent
}

# Returns @{ Owner = <process in DPRS root>; Chain = "pid(name) <- ..." } or $null.
function Find-DprsOwner($Info) {
    $current = $Info
    $chain = @("$($Info.ProcessId)($($Info.Name))")
    for ($depth = 0; $depth -le $MaxDepth -and $current; $depth++) {
        if ($Followable -notcontains (Get-ShortName $current)) { return $null }
        if (Test-InRoot $current) { return @{ Owner = $current; Chain = ($chain -join ' <- ') } }
        $current = Get-ValidParent $current
        if ($current) { $chain += "$($current.ProcessId)($($current.Name))" }
    }
    return $null
}

# From the owner, climb further while the parent is still a DPRS process of a followable
# kind (uv -> venv python, node -> next), so the whole DPRS tree stops and nothing respawns.
function Get-TopDprs($Owner) {
    $top = $Owner
    for ($depth = 0; $depth -lt $MaxDepth; $depth++) {
        $parent = Get-ValidParent $top
        if (-not $parent -or -not (Test-InRoot $parent)) { break }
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
        $owner = if ($info) { Find-DprsOwner $info } else { $null }
        if (-not $owner) {
            Write-Host "Port ${port}: PID $procId ($name) BUKAN proses DPRS dari $Root, tidak dihentikan." -ForegroundColor Yellow
            $exitCode = 3
            continue
        }
        $top = Get-TopDprs $owner.Owner
        Write-Host "Port ${port}: PID $procId ($name) milik DPRS [$($owner.Chain)]"
        if ($WhatIf) {
            Write-Host "Port ${port}: (WhatIf) akan menghentikan PID $($top.ProcessId) ($($top.Name)) beserta turunannya"
            continue
        }
        Write-Host "Port ${port}: menghentikan PID $($top.ProcessId) ($($top.Name)) beserta turunannya"
        & taskkill.exe /PID $top.ProcessId /T /F 2>&1 | Out-Null
    }
}
exit $exitCode
