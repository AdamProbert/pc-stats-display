# DRY RUN. Goes through the checks for the erase and changes nothing.
# There is no script for the real erase, on purpose. See docs/flashing.md.
. "$PSScriptRoot\common.ps1"
$log = Invoke-OpenOcd @('-f', 'tools/nuc120_erase.cfg') 'nuc120_erase_dryrun.txt'
$text = Get-Content -LiteralPath $log -Raw
if ($text -notmatch 'DRY RUN: all checks passed') { throw 'The dry run did not pass. Stop here.' }
Write-Host ''
Write-Host 'The dry run passed and nothing was changed. STOP here and read "The erase" in docs/flashing.md.'
