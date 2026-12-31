# Parts and dimensions

Each number below says where it came from. Anything marked "measure" needs calipers before we model the mount.

## Parts

| Part | Status | Needed for |
|---|---|---|
| MEL007 20180514 display, U2 = NUC120LC1BN | Have it, plugged in | Everything |
| Mini-USB data cable | Have one that works (Windows sees the display). Check it reaches the back of the PC | Everything |
| Raspberry Pi Pico 2 | Have it | Flashing |
| Micro-USB data cable for the Pico 2 | Check | Flashing |
| 3 short wires (under 15 cm) or header pins for J4 | Have them. Measure the hole pitch before buying a header | Flashing |
| Soldering iron | Have it | Flashing |
| Multimeter with continuity beep | Have it | Flashing |
| Calipers | Have them | Mount |
| Bambu Lab P1S | Have it, 256 x 256 x 256 mm build volume | Mount |
| PETG filament | Chosen, check you have some | Mount |
| Soft pads, any screws | Decide with the mount design | Mount |

## Flashing wires

| Pico 2 | J4 hole | Signal |
|---|---|---|
| GP2 | 3 | SWCLK |
| GP3 | 2 | SWDIO |
| GND | 5 (small hole) | GND |
| nothing | 1 (square) | **5 V, leave empty** |
| nothing | 4 | /RESET, optional |

This matches the brief. I checked the Pico side against the "Getting Started with Pico" guide (A.3) and the debugprobe v2.3.1 pin config, and the J4 side against the firmware's `docs/hardware.md`.

The display gets its power from its own Mini-USB. Don't connect the Pico's 3V3, VBUS or VSYS. The guide's VSYS link is for powering one Pico from another, we don't want it here.

## Display board

Directions are for the board in landscape, seen from the front, with the USB port on the right. X is from the left edge and Y is from the bottom edge.

![Front of the board, turned so the USB end points down](photos/board-front-1.jpg)

**Measured by you**

| Item | Value |
|---|---|
| PCB width x height | 107.54 x 61 mm |
| Total thickness | about 12 mm, top of the glass to the tallest part on the back |
| Hole diameter | 3 mm (the edge readings below work out at 3.1) |
| Hole edges, short way | 35.9 mm inside to inside, 42.1 mm outside to outside |
| Hole edges, long way | 97.75 mm inside to inside, 103.35 mm outside to outside (103.75 the first time) |
| J4 solder and wires | Solder stands 1 mm in front of the PCB, the wires need 3.5 mm behind it |
| J1 port | about 6 mm off the back of the PCB. The cable stays plugged in for the push buttons |
| Top of the glass above the PCB | about 4.5 mm |
| USB port | Right side, centre at Y = 20 mm, in a recess about 3 mm deep |
| USB port depth | about 3.3 mm behind the front of the PCB (a rough reading, leave plenty of clearance) |
| Screen panel | 84.7 x 55.18 mm |
| Lit area, gap to the panel edges | 2 mm left, top and bottom, 6.5 mm right (8 mm on the first bezel hid the black border) |
| Touch ribbon | Sticks out 1.5 mm past the right edge of the glass |
| USB plug | Straight, plastic body 23.75 mm long, 11.25 mm at its widest and 7 mm high, then about 10 mm of cable that can't bend |
| USB cable | 7.05 mm at its thickest. It can start to bend 11 mm after the plug, 34 mm from the port |
| J1 plug | Sticks out 3.5 mm from the port, still inside the board's edge. Allow 3 mm past the edge for the wires |
| Push buttons, from Pimoroni PIM248 | Body 12 x 12 mm, 3 mm high, 3.95 mm with the 4 rubber tips. 8.7 mm from the bottom to the top of the cap. Legs 4.1 mm |
| Mini-USB solder plug | 14 x 7 x 4 mm, from the listing |
| USB-C socket board | 13.9 x 12.1 mm, 1.6 mm thick. Its plate is 19.9 x 6.6 mm. From the listing, the screw spacing of about 16.5 mm is read off its picture |
| Button caps | Square 9.91 mm. Round 11.43 mm with a 12.88 mm rim |
| Corners | Top right is rounded, the others are close to square |

**Worked out from those**

| Item | Value | How |
|---|---|---|
| Hole spacing | 100.63 x 39 mm | About halfway between the inside and outside readings. The long way comes out between 100.55 and 100.75 depending on which outside reading is right, the pegs have enough play for either. The first test print used 101.54 x 40 and was about 1 mm too wide both ways |
| Hole positions (X, Y) | (3.46, 11), (3.46, 50), (104.09, 11), (104.09, 50) | The spacing, centred on the PCB |
| Depth behind the front of the PCB | about 7.5 mm | 12 - 4.5 |
| Lit area | about 76.2 x 51.2 mm | Panel size minus the gaps |
| Straight run needed for the plug and cable | about 33.7 mm | 23.7 + 10 |
| Plug and cable past the PCB's right edge | allow 34 mm | The port reaches almost to the PCB's outer edge, so the recess doesn't hide any of the plug |

The lit area is a bit bigger than the 73.4 x 49.0 mm that's typical for these panels. The gaps may be to the edge of the clear window, the pixels could stop slightly inside it. We'll check it with a picture on the screen before cutting a tight bezel.

**Estimated from the photos**

I used the 4 holes to correct the perspective in all 3 photos. The board corners came out within about 0.7 mm of your measurements. Tall parts read a bit off because they stand above the PCB. That's fine for planning, these still need calipers before we print anything final.

| Item | Estimate |
|---|---|
| Screen panel position | about X 11.6 to 96.3, Y 2.8 to 58. The front photos and 4 small holes on the back that line up with the panel's corners agree to about 1 mm. The first test print backs this up, see below |
| Recess on the right edge | about Y 16 to 46 |
| J1 connector | about Y 30 to 44, in the same recess as the USB port |
| Top right corner radius | about 7 to 8 mm |
| J4 holes | about X 7.6, Y 24.5 to 34.7. The pitch is about 2.55 mm, so a standard 2.54 mm header should fit |

On the first test print the gaps round the panel were 1.7 mm top, 1.8 mm bottom and 1.68 mm right, they should all be 1.5 mm. The left one was 1.4 mm. That puts the panel within about 0.2 mm of the estimate. The print was bowed at the time, so check it again on the next one.

The 85 x 55.5 mm in the brief is the screen panel, the PCB is bigger.

**Parts on the back**

![Back of the board, USB end on the left](photos/board-back.jpg)

The X and Y directions are the same as above, so X runs right to left in this photo.

| Part | About where | Note |
|---|---|---|
| J5, Mini-USB | X 97 to 107, Y 17 to 25 | Your measured centre of Y = 20 is the one to use |
| J1, printer connector | X 97 to 107, Y 29 to 46 | Looks like the tallest part. The white cable plug sticks out about 3 mm more |
| Panel ribbon and its slot | X 76 to 86, Y 16 to 47 | Keep the mount off this |
| J2, buzzer | X 37 to 46, Y 47 to 56 | Leave a small opening if we want to hear it |
| K1, button | X 20, Y 17 | Purpose unknown, nothing should press on it |
| U1, voltage regulator | X 39, Y 10 | May get warm, leave some air |
| Panel frame tabs | X 19, 53 and 86, along the top and bottom edges | Bare metal, up to about 6 mm in from the edge |

The label says MEL007 20180514. The parts and connector labels I can read (U1, U2, U3, Y1, F1, D1, Q1, J1, J2, J4, J5, K1) match the firmware docs. That's a good sign for the newer revision, it doesn't prove the panel is wired the same way.

On the J1 cable the red wire goes to RST. 5V is the teal one and VSS (ground) is yellow, so don't go by the usual colours.

**From the firmware docs and datasheets**

| Item | Value |
|---|---|
| Resolution | 480 x 320, RGB565 |
| Visible area | about 73.4 x 49.0 mm, typical for this kind of panel and not confirmed here |
| Pixel size | about 0.153 mm, so a 60 px digit is about 9 mm tall |

**What this means for the mount**

- The panel almost fills the PCB's height, with only about 6 mm to spare in total. The 4 mounting holes are clear of it, so I'd hold the board by those.
- The J1 cable stays plugged in for the push buttons, see [buttons.md](buttons.md).
- The plug and cable add about 34 mm on the USB side. A right-angle Mini-USB adapter would shorten that, the direction it turns would need checking first.

## Monitors

Windows reports 2 ASUS monitors. The names it gives are cut short. You confirmed the VG32VQ. The other is my best match.

| | VG32V | VP28U |
|---|---|---|
| Position | Main screen, landscape, 2560 x 1440 | Second screen, portrait |
| Made | Week 32, 2019 | Week 2, 2019 |
| Model | VG32VQ, confirmed | VP28UQG or a variant (VP28UQGL, VP28UQGR) |
| Size without stand (W x H x D) | 713.38 x 425.68 x 96.26 mm | 660.4 x 380.8 x 62.2 mm (landscape) |
| Image size | about 70 x 39 cm | about 62 x 34 cm |
| Curve | 1800R | Not checked |
| Stand | Height 0 to 140 mm, tilt +20 to -3°, swivel ±60° | Not checked |
| VESA | 100 x 100 mm | 100 x 100 mm |

The sizes come from search summaries of ASUS and retailer pages, I couldn't open the spec pages for these 2 models directly. They're fine for planning. 

The mount goes under the VG32V. Its 1800R curve is about 0.5 mm deep across an 85 mm wide mount (85² / (8 x 1800)). Soft pads would take that up.

**VG32V bottom edge, measured by you**

| Item | Value |
|---|---|
| Bezel height | 21 mm |
| Bezel depth, front lip to the screen | 3 mm |
| Thickness | about 29.2 mm. The printed gauge wedges at 29 and fits at 29.5 (calipers said 28.5). The same from the bottom edge to 60 mm up |
| Bottom edge | Nothing sticks out |
| Test clip | 31.5 mm opening, holds very well with the wedge at its thickest (about 4 mm). The nose hooks the lip and clears the screen |
| Room down to the desk | Enough |
| Where a clip can hold | Only the front lip can be felt, so tape or Velcro is fine if it stays hidden |

A hook over the front has to stay under 21 mm tall or it covers the picture.

## Measurements to take

Measure in mm to 0.1. Unplug the display first and don't press on the glass.

**Display**

| Measurement | Value |
|---|---|
| Gap from the PCB's left edge to the panel | |
| Gap from the PCB's bottom edge to the panel | |

**Monitor**

| Measurement | Value |
|---|---|
| Position of vents, buttons, LED and joystick | |
| Where the stand gets in the way | |
| Cable run from the display to the back of the PC | |

**Photos**

- Display right edge with the USB cable plugged in
- Monitor bottom edge from the front, below and behind

## Sources

- [Firmware hardware reference](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware/blob/v0.4.1/docs/hardware.md)
- [Getting Started with Pico (PDF)](https://pip.raspberrypi.com/documents/RP-008276-DS)
- [debugprobe pin config](https://github.com/raspberrypi/debugprobe/blob/debugprobe-v2.3.1/include/board_pico_config.h)
- [ASUS VG32VQ specs](https://www.asus.com/displays-desktops/monitors/tuf-gaming/tuf-gaming-vg32vq/techspec/)
- [ASUS VP28UQGL specs](https://www.asus.com/Monitors/VP28UQGL/specifications/)
- [Example 3.5" panel datasheet](https://www.farnell.com/datasheets/3161420.pdf)
- [Bambu Lab P1S](https://bambulab.com/en-gb/p1)
