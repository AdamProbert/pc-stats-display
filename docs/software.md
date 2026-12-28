# Software and firmware

## Firmware repo

| | |
|---|---|
| Repo | https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware |
| Local copy | `vendor/anycubic-i3-mega-tft-open-firmware` |
| Pinned commit | `b155d71e46cda66d08fbc71228433f59b253e9f7` (v0.4.1) |
| Licence | GPL-3.0, so this project is GPL-3.0 too once we import its code |

v0.4.1 only changed the docs and has no files attached. The binaries come from v0.4.0, so the display will report `MEL007-FW 0.4.0`.

## Downloads

These are in `resources/downloads`. The SHA-256 of each one matched the published value.

| File | Use | SHA-256 |
|---|---|---|
| `firmware-v0.4.0/boot_usb.bin` | Bootloader | `dbc186159943892cd9c096866862546d9bc01dd89b5dda2820c251ba625b9272` |
| `firmware-v0.4.0/mel007.elf` | Firmware, first flash over SWD | `e49d8482fe655effece56eb4d5094b9a01bcd7c1bf69ca809b46a49ca75c4c1b` |
| `firmware-v0.4.0/mel007.bin` | Firmware, later updates over USB | `2079838677d1245f561c62e233b718b1cb9e17774ab99755bb104822c80f2d89` |
| `firmware-v0.4.0/boot.bin` | J1-only bootloader, not needed | `c811ef4c0f5e6bef15543f62e27cce0972e35e12601e1100733a62f3a7558604` |
| `debugprobe-v2.3.1/debugprobe_on_pico2.uf2` | Turns the Pico 2 into the probe | `98cbb993872e4bb7bf7ac064cef8986cda171b9e783ef6ce1544873d7b704621` |
| `debugprobe-v2.3.1/debugprobe_on_pico.uf2` | Original Pico version, not needed | `6649ebba11df46cfa6cfa1faec9706bd21303893cf3f1e40067284bd4e3792d4` |
| `openocd/xpack-openocd-0.12.0-7-win32-x64.zip` | Talks to the probe, already unzipped next to it | `6bfd3c97135aafef8affc9af1acf34fd0e2b9ca26044506f6abd7f95b7630052` |

The Arm compiler isn't needed since we're using prebuilt files.

The upstream commands run from the root of its repo and expect the binaries in `firmware/build/`, so we'll copy them there in Phase 2.

## Python

Python 3.11.0 in `.venv`, with versions pinned in [requirements.txt](../requirements.txt).

| Package | Use |
|---|---|
| psutil | CPU, RAM, network and disk |
| nvidia-ml-py | GPU load, VRAM and temperature (imported as `pynvml`) |
| pillow | Drawing the pages |
| numpy | Finding changed areas and encoding them |
| pyserial | USB serial link, and finding the port by USB ID |
| pytest | Tests |

The preview window can use tkinter, which normally ships with Python on Windows. It imports fine here (Tk 8.6).

## What was tested on this PC

- All 49 upstream tests pass on Windows.
- A full frame of noise went through `send_rect` to the simulator and came back identical. This was random noise, so it used the raw encoding. The upstream tests cover the others.
- `mel007_screen.py` imports on Windows without its Linux-only packages.
- NVML read the RTX 3080 (driver 621.47, 10240 MiB) in about 1.4 ms.
- OpenOCD starts and reports 0.12.0+dev. It hasn't been run against hardware.

## Things to know for the app

- **CPU:** 20 cores but 28 threads, and psutil's per-core list has 28 entries. That's 28 bars on a 480 px screen.
- **Network:** the wired connection is `Ethernet 3`. Tailscale and WSL adapters are active too, adding them all up could count the same traffic twice. Make the adapter a config option.
- **Disks:** C: and E: are the real drives. D: is the display itself on stock firmware, so skip removable drives.
- **Serial port:** COM1 already exists and isn't the display. Never pick the first port in the list.
- **Simulator:** `Mel007Sim()` has BLIT_PAL off by default. Use `Mel007Sim(pal=True)` and ping once, otherwise it falls back to BLIT_RLE.
- **Rotation:** upstream has `rotate_frame` and `rotate_point`, which already handle 180 degrees.
- **Calibration:** the upstream screens are in German. We can reuse `Calibration` and `wait_tap` with our own text.

## Protocol summary

The full version is in the firmware's `docs/protocol.md`.

| Item | Value |
|---|---|
| Link | USB serial, `1209:0001`, baud rate ignored |
| Request | `A5`, command, length (2), payload, CRC-8 |
| Reply | `5A`, command, status, length (2), payload, CRC-8 |
| Largest payload | 65,535 bytes |
| Flow control | Wait for the reply before sending the next command |
| Touch | Polled, about 0.5 ms each |

| Operation on Windows | Time |
|---|---|
| 100 x 30 label | 12 ms |
| Flat page change | 76 ms |
| Worst case full frame | 1.78 s |

These are the author's numbers from firmware 0.3. We'll need to measure ours.

## For later

| Tool | Use | Notes |
|---|---|---|
| [ccusage](https://github.com/ccusage/ccusage) 20.1.5 | Claude Code token usage | MIT, not installed. Node is already on this PC |
| [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) 0.9.6 | CPU temperature | Not installed. May need admin rights |

## Sources

- [Firmware v0.4.0 release](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware/releases/tag/v0.4.0)
- [debugprobe v2.3.1 release](https://github.com/raspberrypi/debugprobe/releases/tag/debugprobe-v2.3.1)
- [xPack OpenOCD 0.12.0-7 release](https://github.com/xpack-dev-tools/openocd-xpack/releases/tag/v0.12.0-7)
