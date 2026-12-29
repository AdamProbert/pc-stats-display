# READ ONLY. Takes 30 seconds and counts how often the wires to the chip drop out.
# Like the lock check, it leaves a locked display stopped until it's replugged.
. "$PSScriptRoot\common.ps1"
# Every drop logs an error, so only the counts are shown. The rest is in the log.
function Out-Host { process { } }
$cfg = (Join-Path $PSScriptRoot 'link-test.cfg').Replace('\', '/')
try { Invoke-OpenOcd @('-f', $cfg) 'link_test.txt' | Out-Null } catch { }
$lines = @(Get-Content -LiteralPath (Join-Path $Logs 'link_test.txt') | Where-Object { $_ -match '^LINK' })
foreach ($l in $lines) { Write-Host $l }
if ($lines -notcontains 'LINK OK') { throw 'The wires drop out, or the chip did not answer. Fix that before erasing or flashing.' }
