# Shows what would change so that the bootloader starts first. -Write does it.
param([switch]$Write)
. "$PSScriptRoot\common.ps1"
if (-not $Write) {
    Invoke-OpenOcd @('-f', 'tools/nuc120_config_cbs.tcl') 'nuc120_cbs_show.txt' | Out-Null
    Write-Host 'Nothing was changed. If it says "bootloader present" and only bit 7 changes, run this again with -Write.'
    return
}
Confirm-Word 'This changes one setting in the chip.' 'CBS'
$log = Invoke-OpenOcd @('-c', 'set CBS_TARGET ldrom', '-c', 'set CBS_WRITE 1', '-f', 'tools/nuc120_config_cbs.tcl') `
    'nuc120_cbs_write.txt'
if ((Get-Content -LiteralPath $log -Raw) -notmatch 'CONFIG0 written and verified|Already set') { throw 'Not confirmed. Stop here.' }
Write-Host 'Done. Unplug the display from USB and plug it in again.'
