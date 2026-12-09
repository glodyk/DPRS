<#
.SYNOPSIS
  Stop anything still listening on the DPRS ports (8000 backend, 3000 frontend).
  Use this if a dev window was closed abnormally and a port stays busy.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
#>
param([int[]]$Ports = @(8000, 3000))

foreach ($port in $Ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) { Write-Host "Port ${port}: bebas"; continue }
    foreach ($procId in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) {
        $name = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
        Write-Host "Port ${port}: menghentikan PID $procId ($name)"
        & taskkill.exe /PID $procId /T /F 2>&1 | Out-Null
    }
}
