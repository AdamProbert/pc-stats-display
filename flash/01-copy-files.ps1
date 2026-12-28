# Copies the 3 firmware files to where the upstream commands look for them.
# Doesn't touch any hardware.
. "$PSScriptRoot\common.ps1"
& "$PSScriptRoot\00-check-files.ps1"
New-Item -ItemType Directory -Force $Build | Out-Null
New-Item -ItemType Directory -Force $Logs | Out-Null
foreach ($name in 'boot_usb.bin', 'mel007.elf', 'mel007.bin') {
    $key = "firmware-v0.4.0\$name"
    Copy-Item -LiteralPath (Join-Path $Downloads $key) -Destination $Build -Force
    Test-FileHash (Join-Path $Build $name) $Hashes[$key]
    Write-Host "Copied and checked  firmware\build\$name"
}
