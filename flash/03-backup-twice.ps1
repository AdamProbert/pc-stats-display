# READ ONLY for the chip. Only for a chip that is NOT locked: reads everything
# twice, compares both runs and keeps a copy in backups\ of this project.
. "$PSScriptRoot\common.ps1"
$work = Join-Path $Vendor 'backups\nuc120'
$done = Join-Path $work 'compared-ok.txt'
foreach ($run in 'run1', 'run2') {
    if (Test-Path -LiteralPath (Join-Path $work $run)) {
        throw "There already is a backup in $work. Move it somewhere safe first, this script never overwrites one."
    }
}
$dump = Join-Path $Vendor 'tools\nuc120_dump.py'
foreach ($n in 1, 2) {
    Invoke-OpenOcd @('-c', 'set NUC_MODE backup', '-c', "set NUC_OUT backups/nuc120/run$n",
        '-f', 'tools/nuc120_readonly.cfg') "nuc120_backup$n.txt" | Out-Null
    & $Python $dump convert (Join-Path $work "run$n")
    if ($LASTEXITCODE -ne 0) { throw "Backup $n is not complete. Stop here." }
}
& $Python $dump compare (Join-Path $work 'run1') (Join-Path $work 'run2')
if ($LASTEXITCODE -ne 0) { throw 'The 2 backups differ. Stop here.' }
$copy = Join-Path $Root ('backups\nuc120-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
Copy-Item -LiteralPath $work -Destination $copy -Recurse
Set-Content -LiteralPath $done -Value (Get-Date -Format o) -Encoding ascii
Write-Host "Both backups match. Copy in $copy. Please keep another one off this PC."
