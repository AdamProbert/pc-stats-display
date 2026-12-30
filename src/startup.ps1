# Makes the stats display start when you sign in to Windows, without a window.
#   powershell -ExecutionPolicy Bypass -File src\startup.ps1            turn it on
#   powershell -ExecutionPolicy Bypass -File src\startup.ps1 -Remove    turn it off
param([switch]$Remove)
$ErrorActionPreference = 'Stop'

$root = Split-Path $PSScriptRoot
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'PC stats display.lnk'

if ($Remove) {
    if (Test-Path $link) { Remove-Item $link }
    'Off. It no longer starts with Windows.'
    return
}

$python = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "$python is missing, set up the .venv first (see README.md)" }
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = $python
$s.Arguments = '"{0}" --background' -f (Join-Path $root 'src')
$s.WorkingDirectory = $root
$s.Description = 'PC stats display'
$s.Save()
"On. It starts when you sign in: $link"
