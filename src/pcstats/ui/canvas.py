"""Drawing helpers on top of Pillow.

Everything is flat colour. Only edges are smoothed, because each extra colour
change along a row costs a byte or more on the wire.
"""
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 480, 320
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
SS = 4      # supersampling for curved edges


class Rect(NamedTuple):
    x: int
    y: int
    w: int
    h: int

    @property
    def r(self):
        return self.x + self.w

    @property
    def b(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w // 2

    @property
    def cy(self):
        return self.y + self.h // 2

    def inset(self, dx, dy=None):
        dy = dx if dy is None else dy
        return Rect(self.x + dx, self.y + dy, self.w - 2 * dx, self.h - 2 * dy)

    def contains(self, x, y):
        return self.x <= x < self.r and self.y <= y < self.b


def rgb(hex_colour):
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Colour a with t (0..1) of b over it."""
    a, b = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


# name -> (file, variation axes)
FACES = {
    "geist": ("Geist-Bold.ttf", None),
    "geist-mono": ("geist-mono-latin.woff2", [650]),
    "archivo": ("archivo-black-latin-400-normal.woff2", None),
    "bangers": ("bangers-latin-400-normal.woff2", None),
    "dm-sans": ("dm-sans-latin-opsz-normal.woff2", [14, 800]),
    "plex-mono": ("ibm-plex-mono-latin-600-normal.woff2", None),
    "space": ("space-grotesk-latin-wght-normal.woff2", [700]),
    "caveat": ("caveat-latin-wght-normal.woff2", [700]),
}


@lru_cache(maxsize=256)
def font(face, size):
    file, axes = FACES[face]
    f = ImageFont.truetype(str(FONTS / file), size)
    if axes:
        f.set_variation_by_axes(axes)
    return f


@lru_cache(maxsize=256)
def _rrect_mask(w, h, radius):
    big = Image.new("L", (w * SS, h * SS))
    ImageDraw.Draw(big).rounded_rectangle(
        (0, 0, w * SS - 1, h * SS - 1), radius * SS, fill=255)
    return big.resize((w, h), Image.Resampling.BOX)


class Canvas:
    def __init__(self, bg="#000000"):
        self.img = Image.new("RGB", (WIDTH, HEIGHT), bg)
        self.d = ImageDraw.Draw(self.img)

    def rect(self, r, fill):
        if r[2] > 0 and r[3] > 0:
            self.d.rectangle((r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1), fill=fill)

    def frame(self, r, colour, width=1):
        self.d.rectangle((r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1),
                         outline=colour, width=width)

    def rrect(self, r, radius, fill):
        x, y, w, h = r
        if w > 0 and h > 0:
            self.img.paste(rgb(fill), (x, y),
                           _rrect_mask(w, h, min(radius, w // 2, h // 2)))

    def circle(self, cx, cy, radius, fill):
        self.rrect(Rect(cx - radius, cy - radius, 2 * radius, 2 * radius), radius, fill)

    def poly(self, points, fill):
        """A smooth polygon; coordinates may be fractions."""
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        x0, y0 = int(min(xs)) - 1, int(min(ys)) - 1
        w, h = int(max(xs)) - x0 + 2, int(max(ys)) - y0 + 2
        big = Image.new("L", (w * SS, h * SS))
        ImageDraw.Draw(big).polygon([((x - x0) * SS, (y - y0) * SS) for x, y in points],
                                    fill=255)
        self.img.paste(rgb(fill), (x0, y0), big.resize((w, h), Image.Resampling.BOX))

    def text(self, x, y, s, face, size, fill, anchor="ls", stroke=0, stroke_fill=None):
        self.d.text((x, y), s, font=font(face, size), fill=fill, anchor=anchor,
                    stroke_width=stroke, stroke_fill=stroke_fill)

    def text_w(self, s, face, size):
        return int(font(face, size).getlength(s) + 0.5)

    def digits(self, x, y, s, face, size, fill):
        """Text from the baseline at x. Monospaced faces give . : and - a full
        digit's width, which reads as a gap, so those are set tighter."""
        for ch, w in self._advances(s, face, size):
            self.text(x + w / 2, y, ch, face, size, fill, "ms")
            x += w

    def digits_w(self, s, face, size):
        return int(sum(w for _, w in self._advances(s, face, size)) + 0.5)

    def _advances(self, s, face, size):
        tight = {".": 0.6, ":": 0.6, "-": 0.8} if face.endswith("mono") else {}
        return [(ch, font(face, size).getlength(ch) * tight.get(ch, 1)) for ch in s]

    def arrow(self, cx, cy, size, direction, fill):
        """A chunky triangle: up, down, left or right."""
        s = size / 2
        pts = {"up": [(-s, s), (s, s), (0, -s)], "down": [(-s, -s), (s, -s), (0, s)],
               "left": [(s, -s), (s, s), (-s, 0)],
               "right": [(-s, -s), (-s, s), (s, 0)]}[direction]
        self.poly([(cx + x, cy + y) for x, y in pts], fill)

    def rgb565(self):
        a = np.asarray(self.img, np.uint16)
        return ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)


def rgb565_to_image(fb):
    """What the panel shows, expanded back to 8 bits per channel."""
    fb = np.asarray(fb, np.uint16)
    r, g, b = fb >> 11, (fb >> 5) & 63, fb & 31
    out = np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1)
    return Image.fromarray(out.astype(np.uint8), "RGB")
