# Flashing the display

This guide swaps the display's stock firmware for the open one, so the PC can draw on it over USB. We do it once with a Pico 2 as the programmer. After that, updates go over USB.

Steps 1 to 5 and the erase dry run have been done on this display. The chip is locked, so there's no backup of the stock firmware. Nothing has been erased or written yet.

The commands come from the upstream [jailbreak guide](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware/blob/v0.4.1/docs/jailbreak.md). The scripts in `flash/` run them from the right folder, keep the logs in `vendor/anycubic-i3-mega-tft-open-firmware/logs/` and stop if something looks wrong.

## Before you start

- **The erase can't be undone.** If the chip is locked (the one board upstream looked at was), the stock firmware can't be read, so it can't be backed up either. Erasing destroys it for good.
- **Your board is a different revision.** Upstream tested on a 20180321 board, yours is 20180514. The parts match and so does the panel wiring, see [the panel test](#the-panel-test). The picture comes out flipped though.
- **Hole 1 of J4 carries 5 V.** Leave it empty.

If anything differs from what's written here, stop.

## Which script does what

Run them from the root of this project.

| Script | What it does | Changes the display? |
|---|---|---|
| `00-check-files.ps1` | Checks the downloads against their checksums | No |
| `01-copy-files.ps1` | Copies the firmware to where upstream expects it | No |
| `02-lock-check.ps1` | Reads the device ID and the lock bit | No, but the display stops until you replug it |
| `link-test.ps1` | Counts how often the wires drop out | No, but the display stops until you replug it |
| `03-backup-twice.ps1` | Reads the whole chip twice and compares | No |
| `04-erase-dry-run.ps1` | Goes through the erase checks without erasing | No |
| `05-flash-bootloader.ps1` | Writes the bootloader | **Yes** |
| `06-flash-firmware.ps1` | Writes the firmware | **Yes** |
| `07-bootloader-first.ps1` | Shows the boot setting, `-Write` changes it | **Only with `-Write`** |
| `08-ping.ps1` | Asks the new firmware for its version | No |

05 and 06 want a lock check from the last 30 minutes that shows the chip is open. They also need either 2 matching backups or the log of a finished erase. Both make you type a word first.

There's no script for the real erase.

## 1. Check and copy the files

```powershell
powershell -ExecutionPolicy Bypass -File flash\01-copy-files.ps1
```

It should end with 3 lines that start with "Copied and checked". This has already been run once, running it again does no harm.

## 2. Save the files on the display's drive

The display shows up as a USB drive with Anycubic's images on it. It was D: last time, check in Explorer first as the letter can change.

```powershell
robocopy D:\ backups\display-drive /E /R:1 /W:1
```

This only saves the images. The firmware itself is somewhere else.

## 3. Turn the Pico 2 into the programmer

1. Hold BOOTSEL on the Pico 2 while you plug it into the PC. A drive called RP2350 appears.
2. Copy `resources\downloads\debugprobe-v2.3.1\debugprobe_on_pico2.uf2` onto it. Make sure it's the `pico2` file.
3. The drive disappears by itself. Windows should then list a CMSIS-DAP debug probe.

## 4. Wire it up

Unplug both the display and the Pico 2. Solder 3 wires or a header into J4, with the pins going in from the panel side and the solder on the back. Cover the panel while you solder and keep the wires under 15 cm.

| Pico 2 | J4 hole | Signal |
|---|---|---|
| GP2 (pin 4) | 3 | SWCLK |
| GP3 (pin 5) | 2 | SWDIO |
| GND (pin 3) | 5, the small hole | GND |
| nothing | 1, the square one | **5 V, leave empty** |
| nothing | 4 | Reset, not needed |

Never connect the Pico's 3V3, VBUS or VSYS to the display. It gets its power from its own Mini-USB.

With everything unplugged, use the multimeter to check that neighbouring holes don't beep against each other. Then plug in the Pico 2 first and the display second.

## 5. Lock check

```powershell
powershell -ExecutionPolicy Bypass -File flash\02-lock-check.ps1
```

The device ID has to be `0x10012008`. The display stops working after this check and its drive disappears, unplugging it and plugging it back in fixes that. The dry run does the same.

What comes next depends on the lock.

- **LOCKED.** Go to step 6. No backup is possible.
- **NOT LOCKED.** Run the backup below, then skip to step 7.

```powershell
powershell -ExecutionPolicy Bypass -File flash\03-backup-twice.ps1
```

If it says `SWD ack not OK` or `cannot read IDR`, the 2 signal wires are probably swapped. That does no harm.

### Do the wires hold?

```powershell
powershell -ExecutionPolicy Bypass -File flash\link-test.ps1
```

This has to end with LINK OK. On the first try the wires dropped out a few times a second at any speed, a slower clock made no difference. It was dirt. Some tip tinner had been spilt on the board, which can conduct, and wiping it down with IPA fixed it. After that there were 0 failures in about 244,000 reads. If it comes back, clean the board and look for solder between holes 3 and 4.

## 6. The erase

Only for a locked chip. Start with the dry run, it changes nothing.

```powershell
powershell -ExecutionPolicy Bypass -File flash\04-erase-dry-run.ps1
```

**Then stop.** The real erase permanently destroys the stock firmware and we can't get it back. After it the screen stays white until the new firmware is on. If the new firmware doesn't work on this board revision, we don't have the old one to go back to.

It needs an explicit yes from you at that point, being ready to start this guide doesn't count as one. The command is in step 4 of the upstream guide. I've left it out of here on purpose so it can't be run by accident. Its log has to be called `logs/nuc120_erase.txt`, as it is upstream, because 05 and 06 look for it.

After the erase, unplug the display, plug it back in and run the lock check again. It should say NOT LOCKED with `CONFIG0 0xffffffff`.

### The panel test

We tested the panel before erasing anything. The lock hides the flash, the pins can still be read and set over the debug wires.

- The stock firmware uses the same pins as outputs as the open firmware does.
- Squares drawn over the debug wires came out in the right colours, so the data lines are in the right order.
- With upstream's settings the picture is flipped top to bottom. Sending `0x68` instead of `0x28` for panel command `0x36` fixes it.

The app sends that when it connects (`flip = true` in `config.toml`). The firmware's own start screen will still be flipped. We can't test touch until the new firmware is on, it might need its own correction.

## 7. Write the bootloader and the firmware

```powershell
powershell -ExecutionPolicy Bypass -File flash\05-flash-bootloader.ps1
```

```powershell
powershell -ExecutionPolicy Bypass -File flash\06-flash-firmware.ps1
```

The display should now show a blue bar with "MEL007 OPEN FIRMWARE", flipped top to bottom. Touching it paints red dots, they might not land under your finger.

## 8. Start the bootloader first

This gives us a way back in over USB if a later firmware hangs. Look at what it would change, then write it.

```powershell
powershell -ExecutionPolicy Bypass -File flash\07-bootloader-first.ps1
```

```powershell
powershell -ExecutionPolicy Bypass -File flash\07-bootloader-first.ps1 -Write
```

Unplug the display and plug it back in. The wires can come off once the next step works.

## 9. Ping it

```powershell
powershell -ExecutionPolicy Bypass -File flash\08-ping.ps1
```

It should answer with `MEL007-FW 0.4.0` and `crystal ok`.

## If it stops working later

Unplug the display, hold a finger on the screen and plug it back in. It beeps and waits for new firmware. Run this from the upstream folder with the right COM port.

```powershell
..\..\.venv\Scripts\python tools\mel007_host.py COMx flash firmware\build\mel007.bin
```
