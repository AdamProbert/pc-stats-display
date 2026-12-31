# Monitor mount

The case for the stats screen and the clips that hang it under the VG32VQ. It uses about 68 g of PLA and 78 g of PETG. This is version 11. It's 133.5 mm wide, 28 mm narrower than before, with 3 push buttons, a USB-C socket in the side and 2 flat front plates. Everything is printed for the first prototype, the front plates can be metal later. The screen tilts up 15 degrees and the clips are braced so it flexes much less when you press it. It's printed, built and hanging under the monitor.

![The finished display under the monitor](../../docs/photos/build/front.jpg)

![The mount from 4 sides](preview.png)

The monitor edge, screen, switches and USB parts in the pictures are only there for reference, they don't print. The colours are a bit different on the real one, it has a white middle button and orange thumbscrews.

![From behind and from the side, without the monitor](behind.png)

There's a [3D model](https://claude.ai/artifact/HqRwfCg6boMjJesksGQw7x) you can turn round and measure.

## Printing

`print-all.3mf` is a Bambu Studio project for the P1S. It has a plate for each colour, with the filament, walls, infill and orientation set for each part. The clips and pads are PETG and everything else is PLA, using the Bambu PLA Basic and PETG Basic presets, a 0.4 mm nozzle, 0.2 mm layers and the textured plate. Nothing needs supports.

| Plate | Parts | Filament | Time | Weight |
|---|---|---|---|---|
| 1 | Front | Blue and beige PLA | 48 min | 27 g |
| 2 | Back cover | Beige PLA | 40 min | 21 g |
| 3 | Screen frame | Dark green PLA | 13 min | 3 g |
| 4 | 2 clips, 2 pads | White PETG | 2 h 32 min | 78 g |
| 5 | 2 thumbscrews, button clamp | Blue PLA | 26 min | 9 g |
| 6 | Button block | Blue PLA | 10 min | 2 g |
| 7 | Panel, face down | Beige PLA | 22 min | 6 g |

**The front changes colour by itself with an AMS.** It has a blue piece for the first 12 layers (2.4 mm) and a beige piece for the rest, joined as one object with a filament each. The blue shows through the cuts in the panel, round the screen and as a band round the sides of the case.

If the design changes, export all the parts from the 3D model to `source/`, which gives a file per material, and run this from the repo to rebuild the project. It slices every plate and stops if a colour is wrong. It needs `manifold3d` in the `.venv` (`pip install manifold3d`). If `band` changes, change `BAND` in the script too.

```powershell
.venv\Scripts\python cad\mount\source\make_plates.py cad\mount\source\print-meshes-petg.3mf cad\mount\source\print-meshes-pla.3mf $env:TEMP\mount-plates cad\mount\print-all.3mf
```

The `.stl` files are the same parts one by one, without any settings.

## Other parts

| Part | How many | For |
|---|---|---|
| M3 x 8 screw | 3 | Button clamp |
| USB-C socket board, Youmile, 13.95 x 12.05 mm | 1 | Side of the case, without its white socket |
| M2 screw, comes with the USB-C board | 2 | Holds the USB-C plate to the side |
| Mini-USB solder plug, sourcing map, 14 x 7 x 4 mm | 1 | Goes in the display's own port |
| M3 x 6 cap screw, head 4.9 mm wide and 3 mm tall | 4 | Holds the panel and screen frame on |

The USB-C opening is made for the measured parts: a 20 x 6.65 x 1.59 mm plate with its screw holes 16 mm apart, a 12.05 x 13.95 mm board, 5 mm for the board and socket together and another 1.5 mm for solder underneath. The Mini-USB plug sticks 8.8 mm out of its port.

## Putting it together

Everything goes into the front, lying face down. The back cover has nothing attached to it and clips on last.

**The USB lead**

1. Remove the white 4-pin socket from the USB-C board. The case is too shallow for it.
2. Slide the metal plate over the USB-C socket until the socket's mouth is level with the outside of the plate, then solder the plate's silver ring to the socket's shell. This is what stops a cable pulling the port out.
3. Solder 4 thin wires about 6 cm long between the USB-C board and the Mini-USB plug: 5 V, D-, D+ and ground. On the plug, pin 1 is 5 V, 2 is D-, 3 is D+, 4 isn't used and 5 is ground. Check them against the markings on your parts. Keep the solder under the board to 1.5 mm or less.
4. Check with a multimeter that 5 V and ground aren't shorted or swapped, then insulate the joints. **Test it with the display before you close the case.**

**The buttons**

5. Unplug the J1 cable from the board. Insulate the ends of the red and teal wires, teal is 5 V. [docs/buttons.md](../../docs/buttons.md) has the rest of the wiring.
6. Drop the 3 switches into the pockets, with their legs on the left and right. The square caps go through the holes.
7. Solder the wires to the outside of the legs, with about 10 cm to the J1 plug. The clamp slides down between the legs, so keep the inside clear. Keep the wires low between buttons 1 and 2, the USB-C board goes over them.
8. Screw the clamp on with M3 x 8 screws until it's snug on the switches. Don't overtighten it, it's thinner where the USB-C board goes over it. It presses on them before it reaches the case, so a small gap at the screws is normal. Longer screws could come through the front.

**The case**

9. Feed the Mini-USB plug and its wires in through the opening in the side, then slide the USB-C board in after them. Hold it towards the open back of the case until the solder underneath is past the wall, then lower it into place. Put the 2 M2 screws through the plate into the case. They cut their own thread, so go gently. They're about 7.7 mm long and reach about 5.7 mm inside, over the switch legs, so keep the wires out of their way. You can cut them to 5 mm if you want more room.
10. Plug the J1 cable and the Mini-USB plug into the screen board, then lower it into the front with the glass towards the window. The 4 pegs go through the mounting holes. Only the pegs hold it until the cover is on, so keep the case face down.
11. Fold the J4 wires flat behind the board. Tape over the bare ends so they can't touch anything.
12. Check the screen, USB and buttons all work, then press the back cover on until the 6 snaps click. Its posts hold the board in place. Check the wires aren't trapped.

![Inside the case from behind, without the cover or the wires](inside.png)

13. Screw a thumbscrew into the back of each clip, then slide a pad onto its tip until it clicks. Wind it right back.
14. Hook both clips over the monitor's front lip, 62 mm apart between their centres. Turn the screws clockwise until the pads are firm against the back of the monitor.
15. Line the 4 windows in the cover up with the hooks, there are 2 on each clip, push the case back and let it drop onto them. The hooks get narrower, so press it down until it's snug.
16. Plug the USB-C cable into the side, run it up behind the monitor and tie it through the hole near the top of the nearest clip.
17. Lower the button block over the caps with its lip against the case. Put the panel over it, so the step on the back of the panel traps the lip, then the screen frame. Fix them with the 4 M3 x 6 screws, and check all 3 buttons press and spring back before you tighten them. The heads sit in the recesses in the frame. The screws cut their own thread, so go gently. Don't use longer ones, they would bottom out in the case.

To take it down, lift the case about 3 mm and pull it towards you. There's a notch in the bottom edge of the cover for a flat screwdriver.

## Changing the grip

Turn the thumbscrews clockwise for more grip and anticlockwise for less. One turn moves the pad 3 mm. Finger tight is enough, don't use pliers. The clips bend a little as you tighten, so turning too far could crack one.

If that isn't enough, change these and print the part again:

| To change | Value | File |
|---|---|---|
| Screen angle | `tilt`, 15 degrees (0 to 20) | `clip.part` |
| Stiffer clip | `base_t`, 6 mm, or `brace_t`, 6.5 mm | `clip.part` |
| Case rattles or won't drop on | `grip`, 0.05 mm | `clip.part` |
| Room for the buttons | `pod`, 21 mm | `front.part` |
| How far the caps stand out | `sink`, 0.55 mm, more pushes them out | `front.part` |
| USB-C board and plate size | `pitch`, `plate_l`, `plate_w`, `plate_t`, `board_w`, `board_t` and `shell_h` | `usb_c.part` |
| USB-C board too tight or loose | `usb_fit`, 0.2 mm all round | `front.part` |
| Panel's window, lettering and angled corners | `window_extra`, `line_w` and `cut` | `panel.part` |
| Screen frame's width | `side_w` | `bezel.part` |
| Different screw heads on the front | `head_d`, 5.3 mm for 4.9 mm heads | `bezel.part` |
| How far the heads sink in | `head_sink`, 1 mm | `bezel.part` |
| Depth of the blue band | `band`, 2.4 mm. Change `BAND` in `source/make_plates.py` to match and rebuild the print file | `front.part` |
| Cap holes | `cap_hole`, 10.5 mm for 9.91 mm caps | `front.part` |
| Caps still wobble or stick in the button block | `cap_hole`, 10.3 mm | `surround.part` |
| Height of the button block | `tall`, 3 mm | `surround.part` |
| Fit on a different thickness | `opening`, 37.2 mm | `clip.part` |
| Screw too tight or loose in the clip | `thread_gap`, 0.4 mm all round | `clip.part` |
| Easier or harder to turn | `wing_w`, 22 mm | `screw.part` |
| Pad falls off or won't click on | `click`, 0.4 mm | `pad.part` |
| Gap above the case | `lift`, 3.2 mm | `clip.part` |
| Cover too tight or loose | `fit`, 0.25 mm a side | `back.part` |
| Snaps too stiff or weak | `snap`, 0.7 mm | `back.part` |
| Window size on the USB side | `lit_right`, 6.5 mm | `board.part` |

## What was checked

- No parts overlap, and nothing on the clips touches the board (at least 1.2 mm clear).
- The case lifts off and pulls forward without catching.
- The cover's snaps catch the front if it's pulled back.
- The screw turns through the clip without its threads touching. Wound right back it leaves 2.85 mm behind the monitor, and the nose needs 2 mm to get over the lip.
- The caps' sides start about 1.5 mm above the case and their tops are about 4.8 mm above it, measured on the first print. The button block is 3 mm tall, so it holds about 1.5 mm of their sides. The caps should stand 0.7 to 1.8 mm out of it, depending on how the clamp seats the switches.
- Every cut in the panel, and the material between cuts, is at least 1 mm. The thinnest wall round a screw recess in the frame is 0.95 mm. No loose pieces fall out.
- A 10 N press on a button should move the clamp by about 0.2 mm. That's a rough estimate, the clamp is thinner under the USB-C board than it was.
- The buttons are now about 24 mm past the edge of the nearest clip. The hooks hold the other side down, but I haven't tested how much the case moves when you press them.
- Nothing needs supports.

The round caps don't fit this version. Their 12.88 mm rim is too wide for the holes.

I also ran strength estimates on one clip, as printed in PETG:

| Load on one clip | Result |
|---|---|
| Pressing the screen with 10 N (about 1 kg) | The clip moves up to 0.9 mm. Both clips share a press in the middle, so expect about half that |
| Screw overtightened to 60 N | Estimated to hold, 1.8 times over. A badly printed clip could still crack |
| Screw left at 20 N for 5 years | Estimated to hold, 1.56 times over |

These leave out the case, the screw thread and any movement in the monitor.

The cover's snaps and the screw thread are the least certain parts, they need a real print to confirm them. Print one clip, one screw and one pad first if you want a quick test of the thread and the grip.

## Front plates

![The front from straight on and at an angle](front-plate.png)

There are 2 flat plates held on by real screws with no tape. The beige panel is 1.6 mm thick, with a step on its back that traps the button block, and the dark green screen frame is 2.2 mm. The screw heads sit 1 mm into the frame and stand 2 mm out of it. The blue is the case showing through the cuts.

The labels are F1 to F3 because none of those characters have a closed middle that would fall out, and they don't say what the buttons do. The name up the left side is OVERSEER. Its O and Rs have small gaps that hold their middles in.

On a new print, check the window with a picture on the screen, the gaps round the caps, that all 4 screws line up and their heads drop into the recesses and that the lettering is clear.

### In metal later

`metal/` has a STEP and a DXF of each plate for 5052 aluminium. The panel there is the earlier flat 1 mm version, without the step that holds the button block, so the block would need tape or glue. The screen frame there is the earlier flat 1.5 mm version, because laser cutting can't make the recesses, so the screw heads would sit on top of it. If the prototype changes, export them again.

- Both plates would need painting or powder coating to match these colours, which makes the cuts slightly narrower.
- JLCCNC's guidelines ask for holes of at least 1 mm with 1 mm between them, and give a cutting tolerance of 0.1 mm. These plates meet that. They don't give a minimum for slots, so check that the quote accepts the lettering.
- `cad/faceplate` has an earlier flat plate that doesn't match this case any more, don't order that one.
