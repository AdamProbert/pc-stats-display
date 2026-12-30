# Project resources

This folder holds what we need to know before building the under-monitor stats display. The brief is in [init-prompt.txt](../init-prompt.txt). Everything here was checked on 2026-12-28.

| Doc | Contents |
|---|---|
| [parts-and-dimensions.md](parts-and-dimensions.md) | Parts, wiring, dimensions and the list of things to measure |
| [software.md](software.md) | Pinned versions, downloads, firmware facts and what was tested on this PC |
| [wiring.png](wiring.png) | Soldering diagram for the 3 buttons and the USB lead ([SVG](wiring.svg)) |

## Where things stand

- **Phase 1 (app on the simulator)** has everything it needs. The Python packages are installed in `.venv` and the upstream code runs on Windows.
- **Phase 2 (flashing)** has its files downloaded and checksummed. It still needs some soldering and your go-ahead.
- **Phase 4 (mount)** has the main board dimensions. The next step is printing the fit-check parts in [cad/fit-check](../cad/fit-check/README.md).

The display is already plugged into this PC and shows up as `2011:0221`, "M7-TFT". That is the ID the firmware docs give for stock firmware. I only read what Windows reports about it, I didn't open the drive.

## Concerns

1. **The erase is probably unavoidable.** The one board the firmware author examined was read-protected. If yours is too, the stock firmware can't be backed up and is lost for good.
2. **Your board is a different revision.** The firmware was only tested on a 20180321 board, yours is 20180514. The parts on the back match the docs, the panel wiring could still differ. The erase would come before we find that out.
3. **The backlight can't be turned off in software.** The idle page can be black, it will still glow a bit.
4. **A stuck serial write could hang the app.** The upstream `Mel007` class sets a read timeout but no write timeout. We should set one and keep the display on its own thread.
5. **The USB ID may change.** Firmware 0.4.0 uses `1209:0001`, a shared test ID. The author has asked for `1209:7007`, so we should look for both and then confirm with a ping.
6. **The simulator has no timing.** It answers instantly, so slow page designs will look fine on it. We should add a delay based on 173 KB/s.

## Decisions

| Question | Answer |
|---|---|
| Monitor for the mount | VG32VQ, the landscape main screen |
| Flash probe | Pico 2, so we use `debugprobe_on_pico2.uf2` (the brief names the original Pico's file) |
| Tools | Soldering iron, multimeter, calipers and wires or headers are all here |
| Filament | PETG |

## Still needed

| Item | Needed for |
|---|---|
| Results from the fit-check prints | Mount |
| Vents and buttons on the monitor's bottom edge | Mount |
| Your go-ahead for Phase 2, then a separate yes before any erase | Flashing |

## Ideas

- Use the screen as a macro pad. Just a floating idea for now.
