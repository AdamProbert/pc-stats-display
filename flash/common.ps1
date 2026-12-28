# Shared by the numbered scripts. Loading it does nothing by itself.
$ErrorActionPreference = 'Stop'

$Root = Split-Path $PSScriptRoot -Parent
$Vendor = Join-Path $Root 'vendor\anycubic-i3-mega-tft-open-firmware'
$Downloads = Join-Path $Root 'resources\downloads'
$Build = Join-Path $Vendor 'firmware\build'
$Logs = Join-Path $Vendor 'logs'
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$OpenOcd = Join-Path $Downloads 'openocd\xpack-openocd-0.12.0-7\bin\openocd.exe'
$PinnedCommit = 'b155d71e46cda66d08fbc71228433f59b253e9f7'

# The values in docs/software.md, which matched the published ones
$Hashes = [ordered]@{
    'firmware-v0.4.0\boot_usb.bin' = 'dbc186159943892cd9c096866862546d9bc01dd89b5dda2820c251ba625b9272'
    'firmware-v0.4.0\mel007.elf' = 'e49d8482fe655effece56eb4d5094b9a01bcd7c1bf69ca809b46a49ca75c4c1b'
    'firmware-v0.4.0\mel007.bin' = '2079838677d1245f561c62e233b718b1cb9e17774ab99755bb104822c80f2d89'
    'debugprobe-v2.3.1\debugprobe_on_pico2.uf2' = '98cbb993872e4bb7bf7ac064cef8986cda171b9e783ef6ce1544873d7b704621'
    'openocd\xpack-openocd-0.12.0-7-win32-x64.zip' = '6bfd3c97135aafef8affc9af1acf34fd0e2b9ca26044506f6abd7f95b7630052'
}

function Test-FileHash($Path, $Expected) {
    if (-not (Test-Path -LiteralPath $Path)) { throw "Missing file: $Path" }
    $got = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    if ($got -ne $Expected) { throw "Wrong checksum: $Path`n  expected $Expected`n  got      $got" }
}

function Read-ChipState($LogPath) {
    # What an OpenOCD log says about the chip. Fields are $null if not found.
    $s = [pscustomobject]@{ DeviceId = $null; Config0 = $null; Locked = $null }
    if (-not (Test-Path -LiteralPath $LogPath)) { return $s }
    $text = Get-Content -LiteralPath $LogPath -Raw
    if ($text -match 'Device ID \(PDID\) = (0x[0-9a-fA-F]{8})') { $s.DeviceId = $Matches[1].ToLower() }
    if ($text -match '(?m)CONFIG0 = (0x[0-9a-fA-F]{8})') {
        $s.Config0 = $Matches[1].ToLower()
        $s.Locked = (([Convert]::ToUInt32($s.Config0, 16) -band 2) -eq 0)
    }
    return $s
}

function Assert-ReadyToFlash($LogFolder, $BackupFolder) {
    # Flashing overwrites the chip. So we want a recent lock check that shows it
    # open, and either a blank chip after the erase or 2 backups that match.
    $check = Join-Path $LogFolder 'nuc120_check.txt'
    if (-not (Test-Path -LiteralPath $check)) { throw 'Run 02-lock-check.ps1 first.' }
    if ((Get-Date) - (Get-Item -LiteralPath $check).LastWriteTime -gt [TimeSpan]::FromMinutes(30)) {
        throw 'The last lock check is over 30 minutes old. Run 02-lock-check.ps1 again.'
    }
    $s = Read-ChipState $check
    if ($s.DeviceId -ne '0x10012008') { throw "Unexpected device ID: $($s.DeviceId). Stop here." }
    if ($s.Locked -ne $false) { throw 'The chip is locked, or the lock state is unknown. Nothing can be flashed yet.' }
    $eraseLog = Join-Path $LogFolder 'nuc120_erase.txt'
    $erased = ($s.Config0 -eq '0xffffffff') -and (Test-Path -LiteralPath $eraseLog) -and
        ((Get-Content -LiteralPath $eraseLog -Raw) -match 'Config words are blank')
    $backedUp = Test-Path -LiteralPath (Join-Path $BackupFolder 'compared-ok.txt')
    if (-not ($erased -or $backedUp)) {
        throw 'The chip is open, but there is no matching double backup. Run 03-backup-twice.ps1 first.'
    }
}

function Confirm-Word($Question, $Word) {
    if ((Read-Host "$Question Type $Word to go on") -cne $Word) { throw 'Stopped, nothing was done.' }
}

function Invoke-OpenOcd([string[]]$Extra, [string]$LogName) {
    # Runs from the root of the upstream repo, as its scripts expect.
    if (-not (Test-Path -LiteralPath $OpenOcd)) { throw "OpenOCD not found: $OpenOcd" }
    if (-not (Test-Path -LiteralPath $Logs)) { throw "Missing folder: $Logs" }
    $log = Join-Path $Logs $LogName
    if (Test-Path -LiteralPath $log) {
        # keep old logs, and never read an old result as a new one
        $stamp = (Get-Item -LiteralPath $log).LastWriteTime.ToString('yyyyMMdd-HHmmss')
        Move-Item -LiteralPath $log -Destination "$log.$stamp" -Force
    }
    $ocdArgs = @('-f', 'interface/cmsis-dap.cfg', '-c', 'transport select swd',
        '-f', 'target/numicro.cfg') + $Extra + @('-l', "logs/$LogName")
    Push-Location $Vendor
    try {
        & $OpenOcd @ocdArgs | Out-Host
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log | Out-Host }
    if ($code -ne 0) { throw "OpenOCD reported an error (exit code $code). Stop here and look at the log above." }
    return $log
}
