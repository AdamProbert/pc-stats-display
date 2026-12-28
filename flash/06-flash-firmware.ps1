# WRITES the firmware. Only runs on an open chip that is blank or backed up.
. "$PSScriptRoot\common.ps1"
Assert-ReadyToFlash $Logs (Join-Path $Vendor 'backups\nuc120')
Test-FileHash (Join-Path $Build 'mel007.elf') $Hashes['firmware-v0.4.0\mel007.elf']
Confirm-Word 'This writes the firmware to the display.' 'FIRMWARE'
$log = Invoke-OpenOcd @('-c', 'set FW_ELF firmware/build/mel007.elf', '-f', 'tools/nuc120_flash.tcl') 'nuc120_flash.txt'
if ((Get-Content -LiteralPath $log -Raw) -notmatch 'firmware written and verified') { throw 'The firmware was not verified. Stop here.' }
Write-Host 'Firmware written and verified. The display should show a blue bar with MEL007 OPEN FIRMWARE.'
