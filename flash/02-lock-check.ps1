# READ ONLY. Reads the device ID and the lock bit. This resets the chip. A locked
# one then stays stopped until the display is unplugged and plugged back in.
. "$PSScriptRoot\common.ps1"
$log = Invoke-OpenOcd @('-f', 'tools/nuc120_readonly.cfg') 'nuc120_check.txt'
$s = Read-ChipState $log
if ($s.DeviceId -ne '0x10012008') { throw "Unexpected device ID: $($s.DeviceId). Stop here." }
if ($null -eq $s.Locked) { throw 'The lock state was not in the log. Stop here.' }
Write-Host ''
Write-Host "Device ID $($s.DeviceId), as expected. CONFIG0 $($s.Config0)."
if ($s.Locked) {
    Write-Host 'LOCKED. A backup is not possible. Next is 04-erase-dry-run.ps1, which changes nothing.'
} elseif ($s.Config0 -eq '0xffffffff') {
    Write-Host 'NOT LOCKED, and the settings are blank. This is what we want to see after the erase.'
} else {
    Write-Host 'NOT LOCKED. Next is 03-backup-twice.ps1. Skip the erase.'
}
