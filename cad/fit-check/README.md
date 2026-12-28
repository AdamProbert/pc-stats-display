# Fit-check prints

These are 5 small test prints to check my measurements before we design the real mount. They use about 23 g of PETG in total.

![The 5 pieces with the screen and the monitor edge](preview.png)

The screen board, USB plug and monitor edge in the picture are only there for reference, they don't print. The screen doesn't join to the clip yet either.

The [3D model](https://claude.ai/artifact/Sp7uQ6TmuqHzqnhkE38NtK) has a Try it tab that shows how the pieces go on.

## Printing

Open `fit-check-all.3mf` in Bambu Studio. It has all 5 pieces laid out for the P1S. Use PETG, a 0.4 mm nozzle and 0.2 mm layers. No supports are needed. Wall and infill settings are in the file.

There's an STL of each piece too, if you only want to reprint one.

## What to check

| Piece | What to do | What to tell me |
|---|---|---|
| 1 Board | Put the board on from behind, so the pegs go through its 4 holes and the glass goes through the window. Then plug in the USB cable | Do all 4 pegs go in? Does the edge fit inside the low fences? Does the plug fit between the 2 posts? How wide is the gap round the panel on each side (it should be 1.5 mm)? |
| 2 Bezel | Drop it on the glass from the front with the screen on. The wide side goes at the USB end | Is it snug, loose or too tight? Does it cover any of the picture, or leave a dark border showing? |
| 3 Gauge | Slide it up over the monitor's bottom edge until it stops | What's the last number it passed? |
| 4 Clip | Lift it over the front lip, push it back so the nose hooks on, then let it hang | Does the nose catch on the lip? Can you see it in front of the picture? How big is the gap under the monitor (it should be about 1 mm)? |
| 5 Wedge | Slide it sideways between the clip and the back of the monitor, thin end first, numbers facing out | Which number is at the edge of the clip when it goes snug? Does the clip feel solid? |

Hold piece 1 in your hand while you test it, the glass sticks out of the front. Don't force the wedge, stop as soon as it's snug. The clip's nose should sit about 1 mm clear of the screen, so stop if you see it touching.

If the wedge doesn't hold well enough, there's about 3 mm behind the clip for mounting tape or Velcro. It's hidden from the front.

## Guesses in the model

| Guess | Value | Checked by |
|---|---|---|
| Screen panel's gap from the board's left edge | 11.6 mm | Piece 1 |
| Screen panel's gap from the board's bottom edge | 2.8 mm | Piece 1 |
| USB plug centre behind the front of the board | 3.3 mm | Piece 1 |
| Board thickness | 1.6 mm | Doesn't affect the fit |
| The 28.5 mm includes the 3 mm lip | yes | Piece 3 |
| The back of the monitor is flat where the clip sits | yes | Pieces 4 and 5 |

The clip is only for checking the fit. Don't hang the screen from it yet.

## Files

`source/` has the model's text files, with every size as a named value. `fit-check.step` is for other CAD programs and includes the reference parts.
