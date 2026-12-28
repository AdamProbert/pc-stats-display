# Checks the downloads against their checksums. Doesn't touch any hardware.
. "$PSScriptRoot\common.ps1"
foreach ($f in $Hashes.Keys) {
    Test-FileHash (Join-Path $Downloads $f) $Hashes[$f]
    Write-Host "OK  $f"
}
$commit = & git -C $Vendor rev-parse HEAD
if ($commit -ne $PinnedCommit) { throw "The upstream repo is at $commit, expected $PinnedCommit" }
$changes = & git -C $Vendor status --porcelain -- tools
if ($changes) { throw "The upstream tools folder has changes:`n$changes" }
Write-Host "OK  upstream repo at $($PinnedCommit.Substring(0, 7)), tools unchanged"
if (-not (Test-Path -LiteralPath $OpenOcd)) { throw "OpenOCD is not unzipped: $OpenOcd" }
Write-Host 'OK  OpenOCD is there'
