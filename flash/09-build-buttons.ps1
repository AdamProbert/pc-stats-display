# Builds the firmware that also reads 3 buttons on J1 (buttons.patch on top of
# the pinned upstream). Only makes a file, it doesn't touch the display.
. "$PSScriptRoot\common.ps1"
$env:ARM_GCC_BIN = Join-Path $Downloads 'arm-gcc\toolchain\bin'
if (-not (Test-Path -LiteralPath "$env:ARM_GCC_BIN\arm-none-eabi-gcc.exe")) { throw "Compiler not found in $env:ARM_GCC_BIN" }

$work = Join-Path $Downloads 'firmware-buttons'
New-Item -ItemType Directory -Force $work | Out-Null
$zip = Join-Path $work 'source.zip'
git -C $Vendor archive -o $zip $PinnedCommit firmware
if ($LASTEXITCODE -ne 0) { throw 'Could not read the upstream source.' }
Expand-Archive -LiteralPath $zip -DestinationPath $work -Force
Push-Location $work
try {
    # This folder is inside our repo, so stop git from finding that one
    $env:GIT_CEILING_DIRECTORIES = Split-Path $work -Parent
    git apply --ignore-whitespace (Join-Path $PSScriptRoot 'buttons.patch')
    if ($LASTEXITCODE -ne 0) { throw 'The patch does not fit.' }
    if (-not (Select-String -LiteralPath 'firmware\main.c' -Pattern 'CMD_BUTTONS' -Quiet)) { throw 'The patch was not applied.' }
    & powershell -NoProfile -ExecutionPolicy Bypass -File 'firmware\build.ps1' -Version 'MEL007-FW 0.4.1-buttons'
    if ($LASTEXITCODE -ne 0) { throw 'The build failed.' }
} finally { Pop-Location; Remove-Item Env:GIT_CEILING_DIRECTORIES }
Get-FileHash -LiteralPath (Join-Path $work 'firmware\build\mel007.bin') -Algorithm SHA256 | Format-List Path, Hash
