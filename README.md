# PC stats display

A small touchscreen that hangs under my monitor and shows what the PC is doing. The screen comes from an old Anycubic i3 Mega 3D printer and connects over USB.

![The finished display clipped under the monitor](docs/photos/build/front.jpg)

This is what's on the screen, drawn straight from the app:

![The dashboard](docs/ui/blueprint-green/home.png)

## Where it's at

| Part | State |
|---|---|
| App, in a preview window | Works with real numbers from this PC |
| Look | Blueprint green, the [other 5](docs/ui/options-1x.png) are still there to switch to |
| Claude session and week usage | Works, see below |
| CPU temperature | Shows `--` until HWiNFO is set up, see below |
| Display firmware | Flashed, our own build that can read the buttons (0.4.1-buttons) |
| Running on the real display | Works, including touch |
| Physical buttons | Soldered and all 3 tested, see [docs/buttons.md](docs/buttons.md). Button 1 turns the monitors off or switches them to the Mac, button 2 starts a Claude voice chat |
| Starting with Windows | Works once you turn it on, see below |
| Case and mount | Printed, it hangs under the monitor. The files are in [cad/mount](cad/mount/README.md) |

## The build

The case and the 2 clips are 3D printed. The clips hook over the front edge of the monitor, an orange screw at the back tightens them. [cad/mount](cad/mount/README.md) has the print files and how it goes together.

![One of the clips from the side, with the screw at the back of the monitor](docs/photos/build/clip.jpg)

The screen board sits in the case on 4 pegs. The buttons are next to it under a green bracket and the USB-C socket goes in the side.

![Inside the case, with the screen board, the button wiring and the USB-C socket](docs/photos/build/inside.jpg)

The stock firmware had to come off first. For that we used a Raspberry Pi Pico 2 as a debug probe, wired to the programming pads on the screen board. [docs/flashing.md](docs/flashing.md) has the steps. Erasing the chip can't be undone, so read all of it before you start.

![The Pico 2 wired to the back of the screen board, before the buttons were soldered](docs/photos/build/pico-debug.jpg)

There's no circuit board for the buttons, they're soldered straight to the wires of the old printer cable. More on that in [docs/buttons.md](docs/buttons.md).

![The 3 buttons soldered to the cable before they went in the case](docs/photos/build/buttons-soldered.jpg)

## Try it

The commands here use [just](https://just.systems). Run `just` to see them all, the [justfile](justfile) has what's behind each one.

```powershell
just setup
```

```powershell
just preview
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

On the real display, use `just start`. The first time, run `just calibrate` instead and press and hold each of the 5 crosses until it beeps, so touches land in the right place.

Add `--sample` to `just preview` for made-up numbers or `--skin comic-ink` to start with a certain look. The rest of the settings are in [config.toml](config.toml).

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

## Buttons

There are 3 physical buttons on the side, F1 to F3 on the case. [docs/buttons.md](docs/buttons.md) has the wiring and the firmware they need. `[buttons]` in [config.toml](config.toml) says what each one does.

| Button | Short press | Long press |
|---|---|---|
| F1 | Monitors off, or on again | Both monitors to the Mac, or back to this PC |
| F2 | New voice chat in the Claude app | The same |
| F3 | Nothing yet | Nothing yet |

![Pressing F1 turns the monitors off and on again](docs/photos/build/buttons.gif)

A long press takes 1.5 seconds and counts down 3, 2, 1 on the display. Letting go at 2 or 1 cancels it. There's no countdown on a button that does the same for both.

Off is standby, the PC keeps running and any key or mouse movement wakes them too. If either monitor is on the Mac or doesn't answer, a long press on F1 brings both back. `split` gives each computer one monitor, no button has it now. The app has to be running for the buttons to work.

F2 turns the microphone on. Claude has no link or shortcut for voice, so it opens a new chat and presses the "Use voice mode" button by its name. If an update renames that button, the chat still opens and the display says "No voice button found". The names are in [voice.ps1](src/pcstats/voice.ps1), and Claude has to be in English. If it can see a call on screen it leaves it alone, but it can't see one in a session you've switched away from.

## Keep it running

This starts the app when you sign in to Windows, without a window:

```powershell
just startup-on
```

`just startup-off` turns that off again. To start or stop it in the background right now:

```powershell
just start
```

```powershell
just stop
```

In the background it starts again by itself after a crash, or when it hangs for a minute. What happened is in `logs/pcstats.log`, which keeps the last 4 MB or so. `just log` shows the end of it. After changing `config.toml`, run `just restart`.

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

It isn't a documented address, so it could stop working. The login expires regularly, and the Claude desktop app doesn't renew it. When that happens the app runs `claude` once with a one-word message, which makes Claude Code renew it and uses a tiny bit of your allowance. It tries that once an hour at most. If the numbers stay at `--`, look in `logs/pcstats.log` and run `claude` in a terminal to sign in again.

## How it works

Each source of numbers (a provider) runs in its own thread and puts its latest reading in a store. The app averages the readings, glides to the new numbers every 10 seconds and sends only the areas that changed. If a provider hangs or fails its numbers go blank after a few seconds, the rest carries on.

| Folder | What's in it |
|---|---|
| `src/pcstats/providers` | CPU, RAM, network, disk, GPU, CPU temperature, busiest programs, latency and Claude usage |
| `src/pcstats/ui` | Pages, looks and drawing |
| `src/pcstats/transport.py` | Sends changes, and a simulator about as slow as the real link |
| `src/pcstats/mel007` | 3 files copied from upstream |
| `flash` | Scripts for [flashing the display](docs/flashing.md) |
| `cad` | The [case and mount](cad/mount/README.md), and the [test prints](cad/fit-check/README.md) before them |
| `docs` | [Research, parts and dimensions](docs/README.md) |

To add a number, write a provider, add it to `from_config` in `providers/__init__.py`, then draw it in `ui/pages.py`.

## How fast is it?

On the real display a full page takes 200 to 320 ms to appear in Handheld dark (90 ms for the idle screen). I haven't measured Blueprint green yet, the simulator says 250 ms for the main page. With every tile of Blueprint green changing at once, the glide ran at about 15 frames a second. The simulator uses the upstream author's 173 KB/s and comes out about a quarter too fast for full pages.

```powershell
just shots
```

This draws every page again and prints its size and time.

## Tests

```powershell
just test
```

## Licence

GPL-3.0, because it includes code from [anycubic-i3-mega-tft-open-firmware](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware). The fonts have their own licence (the SIL Open Font License), it's next to them in `src/pcstats/assets/fonts`.
