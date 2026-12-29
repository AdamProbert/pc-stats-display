# Finds the display by its USB ID and asks for its version. Changes nothing.
param([string]$Port)
. "$PSScriptRoot\common.ps1"
if (-not $Port) {
    Push-Location (Join-Path $Root 'src')
    try { $found = @(& $Python -c 'from pcstats.ports import find_ports; print(*find_ports(), sep=chr(10))' | Where-Object { $_ }) }
    finally { Pop-Location }
    if ($found.Count -ne 1) { throw "Found $($found.Count) displays with the new firmware. Name the port with -Port COMx." }
    $Port = $found[0]
}
Write-Host "Asking $Port"
& $Python (Join-Path $Vendor 'tools\mel007_host.py') $Port ping
if ($LASTEXITCODE -ne 0) { throw 'No good answer.' }
