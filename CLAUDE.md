# PC stats display

A USB touchscreen under the monitor that shows PC stats. It's a salvaged Anycubic i3 Mega screen (board MEL007 20180514, NUC120 chip, 480x320, resistive touch) running open firmware. [README.md](README.md) covers what the app does and where the project is at, [docs/README.md](docs/README.md) has the hardware research.

## Commands

```powershell
.venv\Scripts\python src --preview
```

```powershell
.venv\Scripts\python -m pytest
```

```powershell
$env:PYTHONPATH = 'src'; .venv\Scripts\python -m pcstats.shots docs/ui
```

The last one draws every page in every look into `docs/ui` and prints the size and time of each. Run it after a visual change and look at the images.

## Hardware safety

- **Never erase the chip without an explicit yes from the user at that moment.** It permanently destroys the stock firmware. "Let's flash" doesn't count as that yes. Don't add the erase command to a script or to our docs.
- Go through [docs/flashing.md](docs/flashing.md) one step at a time. Stop if anything differs from what it says.
- J4 wiring is Pico 2 GP2 to hole 3 (SWCLK), GP3 to hole 2 (SWDIO) and GND to hole 5. Hole 1 is 5 V, leave it empty. Never connect the Pico's 3V3, VBUS or VSYS, the display has its own Mini-USB power.
- Run `flash/link-test.ps1` before anything that erases or writes. It has to say LINK OK, the wires have dropped out before.
- J1 has the physical buttons now, see [docs/buttons.md](docs/buttons.md). Its red wire is RST and teal is 5 V, both stay unconnected. The display runs our own build with `flash/buttons.patch`, not the release.
- The stock firmware has been erased and can't be restored. The display now runs the open firmware and shows up as a COM port.

## How the app fits together

- Providers (`src/pcstats/providers`) each run in their own thread and write to the store. Old readings go blank, the graph history stays. A provider must never block the drawing.
- A skin (`ui/skins.py`) owns the colours, fonts, navigation and rectangles. Pages (`ui/pages.py`) only fill those in, so a page change affects all 6 looks. The one in use is `blueprint-green`: no nav bar, every metric has a tile on the main page, there's no clock, and a tap anywhere on a page goes back.
- `pace.py` sits between the store and the pages. It averages, decides when each tile changes, glides to the new values and raises the alarms. `Pace` samples every second whatever the screen does.
- `background.py` (`--background`) runs the app as a child process, logs its output to `logs/pcstats.log` and restarts it. Stop it with `--stop` before running the app any other way, only one program can have the COM port.
- `transport.py` sends only the areas that changed. It also has the simulator, which works on 173 KB/s and 0.2 ms per round trip.
- Images are sent as runs of colour along each row. Flat areas and horizontal lines are cheap. Gradients, dithering and vertical detail are slow.

## Things to watch out for

- Don't use psutil's disk counters. They open every physical drive, including the display. `providers/pdh.py` reads only the drives listed in `config.toml`.
- CPU temperature comes from HWiNFO's gadget reporting in the registry (`providers/hwinfo.py`). The Windows thermal zone on this PC always says 28 °C, don't use it.
- Don't list processes with psutil, it hung for minutes with the CPU at 100%. `providers/programs.py` gets them all with one Windows call.
- Touch positions come from `calibration.json`, made by running the app with `--calibrate`. The numbers are for this one display.
- `src/pcstats/mel007` is copied from upstream and a test compares it with the original. Don't edit it.
- `vendor/` and `resources/downloads/` aren't in git. Upstream is pinned to a commit in `flash/common.ps1`.
- Claude usage (`providers/claude.py`) uses the user's Claude Code login. Never log or print it, write to it or send it anywhere but api.anthropic.com. Only Claude Code may renew it, so the provider runs `claude -p` when it has expired.
- The next meeting on the clock page is made up and has to keep its SAMPLE tag.
- The simulator is about a quarter too fast for full pages compared with the real display. The measured numbers are in the README.

## Working here

- `cad/` and the mount are often being worked on in another session. Leave those files alone unless the task is about them, and stage files by name instead of `git add -A`.
- The project is GPL-3.0 because of the upstream code, so new dependencies have to be compatible.
