# PC stats display

A small touchscreen that hangs under my monitor and shows what the PC is doing. The screen comes from an old Anycubic i3 Mega 3D printer and connects over USB.

![The dashboard](docs/ui/blueprint-green/home.png)

## Where it's at

| Part | State |
|---|---|
| App, in a preview window | Works with real numbers from this PC |
| Look | Blueprint green, the [other 5](docs/ui/options-1x.png) are still there to switch to |
| Claude session and week usage | Works, see below |
| CPU temperature | Shows `--` until HWiNFO is set up, see below |
| Display firmware | Flashed, version 0.4.0 |
| Running on the real display | Works, including touch |
| Starting with Windows | Works once you turn it on, see below |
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

## When something's wrong

The numbers change every 10 seconds. If CPU, GPU or RAM use goes over 70%, or a temperature over 85 °C, that tile changes every 2 seconds until it's back to normal. You can set all of these in [config.toml](config.toml).

A tile gets a yellow border, or a red one if it's worse, with a few words about why.

| What | Yellow | Red |
|---|---|---|
| CPU at 95% or more | 5 minutes | 15 minutes |
| CPU temperature | 85 °C for 30 seconds | 95 °C for 30 seconds |
| GPU temperature | 85 °C for 30 seconds | 90 °C for 30 seconds |
| RAM | 90% for a minute | 95% for a minute |
| A disk | 95% full | 98% full |
| Internet | | 3 pings in a row lost |
| Claude session or week | 80% used | 95% used |

## Keep it running

This starts the app when you sign in to Windows, without a window:

```powershell
powershell -ExecutionPolicy Bypass -File src\startup.ps1
```

Add `-Remove` to turn that off again. To start it in the background right now:

```powershell
.venv\Scripts\pythonw src --background
```

```powershell
.venv\Scripts\python src --stop
```

In the background it starts again by itself after a crash, or when it hangs for a minute. What happened is in `logs/pcstats.log`, which keeps the last 4 MB or so.

If a reading stops coming in, its tile says how old the last one is. Tap the tile to see why. If the whole app closes or crashes, the display says so too, but it can't when the app gets killed from outside. Then the old numbers stay up until it's back.

## CPU temperature

Windows doesn't give normal programs the real CPU temperature, so the app gets it from [HWiNFO](https://www.hwinfo.com/), which has to be running.

1. Open HWiNFO and go to Sensors, then Configure Sensors at the bottom.
2. Open the HWiNFO Gadget tab and tick "Enable reporting to Gadget".
3. Pick the "CPU Package" temperature (the one in °C), tick "Report value in Gadget" and click OK.

The display picks it up within about a minute. Set HWiNFO to start with Windows to keep it working after a restart.

## Network

The latency comes from a ping to 1.1.1.1 (Cloudflare) every 10 seconds. Change `ping_host` in [config.toml](config.toml) to ping something else, or empty it to turn that off.

Today's download and upload count from midnight and are kept in `logs/net-today.json`. On the first day they start when the app does, unless the PC was started that day too.

## Claude usage

With `claude_usage = true` in [config.toml](config.toml), the app asks Anthropic every 10 minutes how much of your session and week you've used. It uses the login Claude Code keeps on this PC, only reads it, and sends it nowhere else.

It isn't a documented address, so it could stop working. If the numbers go to `--`, open Claude Code first, because that renews the login.

## How it works

Each source of numbers (a provider) runs in its own thread and puts its latest reading in a store. The app averages the readings, glides to the new numbers every 10 seconds and sends only the areas that changed. If a provider hangs or fails its numbers go blank after a few seconds, the rest carries on.

| Folder | What's in it |
|---|---|
| `src/pcstats/providers` | CPU, RAM, network, disk, GPU, CPU temperature, busiest programs, latency and Claude usage |
| `src/pcstats/ui` | Pages, looks and drawing |
| `src/pcstats/transport.py` | Sends changes, and a simulator about as slow as the real link |
| `src/pcstats/mel007` | 3 files copied from upstream |
| `flash` | Scripts for [flashing the display](docs/flashing.md) |
| `docs` | [Research, parts and dimensions](docs/README.md) |

To add a number, write a provider, add it to `from_config` in `providers/__init__.py`, then draw it in `ui/pages.py`.

## How fast is it?

On the real display a full page takes 200 to 320 ms to appear in Handheld dark (90 ms for the idle screen). I haven't measured Blueprint green yet, the simulator says 250 ms for the main page. With every tile of Blueprint green changing at once, the glide ran at about 15 frames a second. The simulator uses the upstream author's 173 KB/s and comes out about a quarter too fast for full pages.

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
