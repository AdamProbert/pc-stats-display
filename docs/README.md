# Project resources

This folder has the research, dimensions and guides behind the under-monitor stats display. The brief is in [init-prompt.txt](../init-prompt.txt).

| Doc | Contents |
|---|---|
| [parts-and-dimensions.md](parts-and-dimensions.md) | Parts, wiring, dimensions and the list of things to measure |
| [software.md](software.md) | Pinned versions, downloads, firmware facts and what was tested on this PC |
| [flashing.md](flashing.md) | How the stock firmware was replaced, step by step |
| [buttons.md](buttons.md) | The 3 buttons, their wiring and the firmware they need |
| [wiring.png](wiring.png) | Soldering diagram for the 3 buttons and the USB lead ([SVG](wiring.svg)) |

## Where things stand

It's finished. The app runs on the real display, which has the open firmware with our button patch on it. The case and clips are printed and it hangs under the monitor, see [cad/mount](../cad/mount/README.md). The test prints that got us there are in [cad/fit-check](../cad/fit-check/README.md).

## Concerns we started with

These are from before the build. The chip did turn out to be locked, so the stock firmware is gone. The newer board revision works fine.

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
| Filament | PETG for the clips and pads, PLA for the rest |
