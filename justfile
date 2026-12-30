# Task runner for the PC stats display. `just` lists recipes; see README.md for details.
# Flashing isn't in here on purpose, follow docs/flashing.md step by step for that.

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

python := ".venv\\Scripts\\python.exe"

# List recipes
default:
    @just --list --unsorted

# First-time setup: virtual environment and dependencies
setup:
    if (-not (Test-Path {{ python }})) { python -m venv .venv }
    {{ python }} -m pip install -r requirements.txt

# Show the display in a window, no hardware needed (e.g. just preview --sample)
preview *args:
    {{ python }} src --preview {{ args }}

# Start the display in the background
start:
    @Start-Process .venv\Scripts\pythonw.exe -ArgumentList 'src', '--background' -WorkingDirectory '{{ justfile_directory() }}'
    @Write-Host "started, 'just log' shows how it's doing"

# Stop the display in the background
stop:
    @{{ python }} src --stop

# Restart it, needed after changing config.toml or the code
restart: stop start

# Show the last lines of the log
log lines="20":
    @Get-Content logs\pcstats.log -Tail {{ lines }}

# Calibrate the touch screen by pressing 5 crosses, then run until Ctrl+C
calibrate: stop
    {{ python }} src --calibrate

# Start the display when you sign in to Windows
startup-on:
    @powershell -NoProfile -ExecutionPolicy Bypass -File src\startup.ps1

# Don't start it with Windows any more
startup-off:
    @powershell -NoProfile -ExecutionPolicy Bypass -File src\startup.ps1 -Remove

# Run the tests (e.g. just test -k pace)
test *args:
    {{ python }} -m pytest {{ args }}

# Draw every page in every look into docs/ui
shots:
    $env:PYTHONPATH = 'src'; {{ python }} -m pcstats.shots docs/ui
