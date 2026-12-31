"""Metal face plate that sticks onto the front of the printed case.

An earlier idea, it doesn't fit the final case. See ../mount/README.md for that one.
Run from this folder:  uv run --no-project --with build123d python faceplate.py
Sizes come from ../mount/source/front.part.txt and board.part.txt.
Seen from the front: +X right, +Y up. The back of the plate is at Z = 0.
"""
from pathlib import Path

from build123d import (BuildPart, BuildSketch, Locations, Mode,
                       RectangleRounded, extrude, export_step)

THICKNESS = 1.5

# Case, copied from the mount
PCB_W, PCB_H = 107.54, 61.0
EDGE_GAP, WALL, POD = 0.5, 2.0, 21.0
CASE_CORNER, CASE_BEVEL = 3.0, 0.8
PANEL_W, PANEL_H, PANEL_X, PANEL_Y = 84.7, 55.18, 11.6, 2.8
LIT_SIDE, LIT_RIGHT = 2.0, 6.5
BUTTON_X, BUTTON_GAP = 12.0, 19.0   # past the board's edge, between centres

# Plate
EDGE_INSET = 0.1      # in from the flat part of the case's front, each side
WINDOW_EXTRA = 1.0    # past the lit area each side, matches the printed bevel
WINDOW_CORNER = 0.5
CAP_HOLE, CAP_CORNER = 11.0, 0.8   # caps are 9.91 mm

case_w = PCB_W + 2 * EDGE_GAP + POD + 2 * WALL
case_h = PCB_H + 2 * EDGE_GAP + 2 * WALL
inset = CASE_BEVEL + EDGE_INSET
plate_w, plate_h = case_w - 2 * inset, case_h - 2 * inset
centre_x = POD / 2                       # X = 0 is the middle of the board

lit_w = PANEL_W - LIT_SIDE - LIT_RIGHT
lit_h = PANEL_H - 2 * LIT_SIDE
lit_x = PANEL_X + LIT_SIDE + lit_w / 2 - PCB_W / 2
lit_y = PANEL_Y + PANEL_H / 2 - PCB_H / 2
buttons = [(PCB_W / 2 + BUTTON_X, n * BUTTON_GAP) for n in (1, 0, -1)]


def build():
    with BuildPart() as plate:
        with BuildSketch():
            with Locations((centre_x, 0)):
                RectangleRounded(plate_w, plate_h, CASE_CORNER - inset)
            with Locations((lit_x, lit_y)):
                RectangleRounded(lit_w + 2 * WINDOW_EXTRA, lit_h + 2 * WINDOW_EXTRA,
                                 WINDOW_CORNER, mode=Mode.SUBTRACT)
            with Locations(*buttons):
                RectangleRounded(CAP_HOLE, CAP_HOLE, CAP_CORNER, mode=Mode.SUBTRACT)
        extrude(amount=THICKNESS)
    plate.part.label = "Face plate"
    return plate.part


if __name__ == "__main__":
    part = build()
    out = Path(__file__).with_name("faceplate.step")
    export_step(part, str(out))
    print(f"{out.name}: {plate_w:.2f} x {plate_h:.2f} x {THICKNESS} mm, "
          f"{part.volume / 1000 * 2.68:.1f} g in 5052")
