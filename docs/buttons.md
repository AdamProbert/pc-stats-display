# Physical buttons

3 buttons wired to J1, the old printer connector. The presses go over the display's own USB cable. They're soldered, and all 3 were tested on the display on 2026-12-30.

## Wiring

![Soldering diagram for the buttons and the USB lead, seen from the back of the case](wiring.png)

| J1 | Wire on the original cable | Goes to |
|---|---|---|
| VSS | Yellow | Ground |
| RX | Blue | Buttons 1 and 3 |
| TX | Grey | Buttons 2 and 3 |
| RST | Red | **Nothing, insulate it** |
| 5V | Teal | **Nothing, insulate it** |

```
TX (grey)  ──[resistor]──●── button 2 ── ground
                         │
                      button 3
                         │
RX (blue)  ──[resistor]──●── button 1 ── ground

VSS (yellow) ─────────────── ground
```

- The resistors are 330 Ω to 1 kΩ. They protect the chip if a button is pressed while the pins still work as a serial port, which they do for a moment at power-on.
- The 12 mm switches have 4 legs. Use 2 that are diagonally opposite and check with a multimeter that they only connect while pressed.
- Only one button counts at a time. Any 2 together look the same to the chip, so the app ignores them.
- There's no circuit board. The resistors go inline in the blue and grey wires, and the wires are soldered straight to the switch legs. A bracket in the case holds the switches from behind, so presses don't push on the solder joints.
- They're in a column with button 1 at the top, F1 to F3 on the case. Fit each switch with its legs at the left and right, because the USB cable runs through the gap between buttons 2 and 3. The blue and grey wires to button 3 cross that cable, so leave them some slack.
- Yellow runs to button 1 and on to button 2. Button 3 has no ground wire.
- Cover every bare joint and resistor leg. Ours worked with the back panel off and missed presses with it on, something in there was shorting.
- Unplug the USB cable before connecting or soldering anything.
- Don't hold button 1 or 3 while plugging the display in. The bootloader can take it for a serial connection and wait about a minute before it starts.

![The buttons in the case, held by the green bracket](photos/build/button-block.jpg)

## Firmware

The buttons need [flash/buttons.patch](../flash/buttons.patch) on top of the pinned upstream version. It gives up the serial port on J1, which we don't use. The display reports itself as `MEL007-FW 0.4.1-buttons`.

This makes the file and doesn't touch the display:

```powershell
powershell -ExecutionPolicy Bypass -File flash\09-build-buttons.ps1
```

It needs the Arm GNU Toolchain 14.2.rel1 (the Windows zip for arm-none-eabi) unpacked in `resources/downloads/arm-gcc/toolchain`. The zip's SHA-256 is `f074615953f76036e9a51b87f6577fdb4ed8e77d3322a6f68214e92e7859888f`.

Flashing goes over USB, with the last command in [flashing.md](flashing.md) and this file. It replaces the firmware that's on there. The same command with `resources/downloads/firmware-v0.4.0/mel007.bin` goes back to the version without buttons.

## Trying the buttons

Stop the app first. Every press beeps and shows up on the display.

```powershell
just stop
```

```powershell
$env:PYTHONPATH = 'src'; .venv\Scripts\python -m pcstats.buttons
```
