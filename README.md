# PC stats display

A small touchscreen that hangs under my monitor and shows what the PC is doing. The screen comes from an old Anycubic i3 Mega 3D printer and connects over USB.

![The dashboard](docs/ui/blueprint-green/home.png)

## Where it's at

| Part | State |
|---|---|
| App, in a preview window | Works with real numbers from this PC |
| Look | Blueprint green, the [other 5](docs/ui/options-1x.png) are still there to switch to |
| Claude | A mock-up, the numbers are made up and tagged SAMPLE |
| CPU temperature | Shows `--` until HWiNFO is set up, see below |
| Display firmware | Flashed, version 0.4.0 |
| Running on the real display | Works, including touch. You have to start the app yourself for now |
| Mount | Being designed |

## Try it

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
.venv\Scripts\python src --preview
```

Mouse clicks are touches.

| Do this | What happens |
|---|---|
| Click a tile | Opens its details, click anywhere to go back |
| Drag sideways | Next or previous page |
| Hold for a moment | Freezes the numbers, hold again to let go |
| S | Next look |
| I | Idle screen |
| H | Pretends the PC is running hot, with sample numbers |
| Z | Changes the window size |

On the real display, run it without `--preview`. The first time, add `--calibrate` and press and hold each of the 5 crosses until it beeps, so touches land in the right place.

Add `--sample` for made-up numbers or `--skin comic-ink` to start with a certain look. The rest of the settings are in [config.toml](config.toml).

## CPU temperature

Windows doesn't give normal programs the real CPU temperature, so the app gets it from [HWiNFO](https://www.hwinfo.com/), which has to be running.

1. Open HWiNFO and go to Sensors, then Configure Sensors at the bottom.
2. Open the HWiNFO Gadget tab and tick "Enable reporting to Gadget".
3. Pick the "CPU Package" temperature (the one in °C), tick "Report value in Gadget" and click OK.

The display picks it up within about a minute. Set HWiNFO to start with Windows to keep it working after a restart.

## How it works

Each source of numbers (a provider) runs in its own thread and puts its latest reading in a store. Once a second the app draws a page from the store, works out which areas changed and sends only those. If a provider hangs or fails its numbers go blank after a few seconds, the rest carries on.

| Folder | What's in it |
|---|---|
| `src/pcstats/providers` | CPU, RAM, network, disk, GPU and CPU temperature |
| `src/pcstats/ui` | Pages, looks and drawing |
| `src/pcstats/transport.py` | Sends changes, and a simulator about as slow as the real link |
| `src/pcstats/mel007` | 3 files copied from upstream |
| `flash` | Scripts for [flashing the display](docs/flashing.md) |
| `docs` | [Research, parts and dimensions](docs/README.md) |

To add a number, write a provider, add it to `from_config` in `providers/__init__.py`, then draw it in `ui/pages.py`.

## How fast is it?

On the real display a full page takes 200 to 320 ms to appear in Handheld dark (90 ms for the idle screen). I haven't measured Blueprint green yet, the simulator says 250 ms for the main page. The once-a-second update of the main page took 27 to 92 ms over 10 updates. The simulator uses the upstream author's 173 KB/s and comes out about a quarter too fast for full pages.

```powershell
$env:PYTHONPATH = 'src'; .venv\Scripts\python -m pcstats.shots docs/ui
```

This draws every page again and prints its size and time.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

## Licence

GPL-3.0, because it includes code from [anycubic-i3-mega-tft-open-firmware](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware). The fonts have their own licence (the SIL Open Font License), it's next to them in `src/pcstats/assets/fonts`.
