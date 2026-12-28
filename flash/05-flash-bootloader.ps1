# WRITES the bootloader. Only runs on an open chip that is blank or backed up.
. "$PSScriptRoot\common.ps1"
Assert-ReadyToFlash $Logs (Join-Path $Vendor 'backups\nuc120')
Test-FileHash (Join-Path $Build 'boot_usb.bin') $Hashes['firmware-v0.4.0\boot_usb.bin']
Confirm-Word 'This writes the bootloader to the display.' 'BOOTLOADER'
Invoke-OpenOcd @('-c', 'set BOOT_BIN firmware/build/boot_usb.bin', '-f', 'tools/nuc120_flash_ldrom.tcl') `
    'nuc120_flash_ldrom.txt' | Out-Null
Write-Host 'Bootloader written. Next is 06-flash-firmware.ps1.'
