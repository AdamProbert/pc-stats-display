"""The looks. A skin owns colours, type, chrome and navigation; pages only
place content in the rectangles a skin hands them.

Sources (read from origin/main on 2026-12-28):
  Handheld   Workspace, docs/plans/themes.md and src/app/handheld.css
  Comic      adamprobert.com, src/components/comic/comic.css
  Blueprint  adamprobert.com, src/app/globals.css (the look before the comic)
"""
from .canvas import HEIGHT, WIDTH, Rect, mix

SAMPLE = "SAMPLE"


def icon(c, kind, cx, cy, s, fg, bg):
    """Simple glyphs, s = half the size."""
    if kind == "home":                      # a chip
        for k in (-s // 2, 0, s // 2):
            c.rect((cx + k - 1, cy - s, 3, 2 * s), fg)
            c.rect((cx - s, cy + k - 1, 2 * s, 3), fg)
        c.rect((cx - s + 4, cy - s + 4, 2 * s - 8, 2 * s - 8), fg)
        c.rect((cx - s + 8, cy - s + 8, 2 * s - 16, 2 * s - 16), bg)
    elif kind == "gpu":                     # a card with a fan
        c.rrect(Rect(cx - s - 2, cy - s + 4, 2 * s + 4, 2 * s - 8), 3, fg)
        c.rect((cx - s - 2, cy - s + 1, 3, 2 * s), fg)
        c.circle(cx + 2, cy, s - 6, bg)
        c.circle(cx + 2, cy, max(2, s - 10), fg)
    elif kind == "claude":                  # a burst
        for dx, dy in ((0, 1), (1, 0), (0.7, 0.7), (0.7, -0.7)):
            nx, ny = -dy * 2, dx * 2
            c.poly([(cx + dx * s + nx, cy + dy * s + ny), (cx + dx * s - nx, cy + dy * s - ny),
                    (cx - dx * s - nx, cy - dy * s - ny), (cx - dx * s + nx, cy - dy * s + ny)], fg)
    elif kind == "clock":
        c.circle(cx, cy, s, fg)
        c.circle(cx, cy, s - 3, bg)
        c.rect((cx - 1, cy - s + 6, 3, s - 5), fg)
        c.rect((cx - 1, cy - 1, s - 5, 3), fg)


class Skin:
    name = label = ""
    shouts = False          # comic sound effects
    nav = ()                # pages with a key, () = no nav bar
    tile_page_header = 0
    numbers, words = "geist", "geist"

    # colours every skin sets: bg fg dim track warn hot, and s = series colours

    def ground(self, c, page):
        c.rect((0, 0, WIDTH, HEIGHT), self.bg)

    def nav_rects(self):
        return {}

    def draw_nav(self, c, active, pressed):
        pass

    def segments(self, c, r, frac, colour, track=None, seg=8, gap=2):
        """A chunky level meter, left to right."""
        n = max(1, (r.w + gap) // (seg + gap))
        spare = r.w + gap - n * (seg + gap)     # spread, so the meter ends at the edge
        lit = 0 if frac <= 0 else max(1, round(min(frac, 1.0) * n))
        for i in range(n):
            x0 = r.x + i * (seg + gap) + i * spare // n
            c.rect((x0, r.y, r.x + (i + 1) * (seg + gap) + (i + 1) * spare // n - gap - x0, r.h),
                   colour if i < lit else (track or self.track))

    bar = segments

    def columns(self, c, r, values, colours, gap=2, top=100.0, track=None,
                w=None, align="c"):
        """One upright bar per value, whole pixels wide."""
        n = len(values)
        if not n:
            return
        w = w or max(1, (r.w - (n - 1) * gap) // n)
        x = r.x + (r.w - (n * w + (n - 1) * gap)) * "lcr".index(align) // 2
        for v, colour in zip(values, colours):
            h = max(2, round(min(max(v, 0) / top, 1.0) * r.h))
            c.rect((x, r.y, w, r.h), track or self.track)
            c.rect((x, r.b - h, w, h), colour)
            x += w + gap

    def history(self, c, r, values, colour, top=100.0, n=40, guides=False):
        """Newest on the right, drawn as solid steps. The oldest is cut off at
        the left edge. Guides are lines at half and full scale."""
        w = max(1, r.w // n)
        values = [v or 0 for v in values][-(-(-r.w // w)):]
        if guides:
            for y in (r.y, r.y + r.h // 2):
                c.rect((r.x, y, r.w, 1), self.track)
        c.rect((r.x, r.b - 2, r.w, 2), self.track)
        x = r.r - len(values) * w
        for v in values:
            h = max(2, round(min(max(v, 0) / top, 1.0) * r.h))
            x0 = max(x, r.x)
            c.rect((x0, r.b - h, x + (w - 1 if w > 2 else w) - x0, h), colour)
            x += w

    def trace(self, c, r, values, colour, top=100.0, n=40):
        """A line over a history() with the same n. None leaves a gap."""
        w = max(1, r.w // n)
        values = list(values)[-(-(-r.w // w)):]
        x, last = r.r - len(values) * w, None
        for v in values:
            if v is not None:
                y = r.b - 2 - round(min(max(v, 0) / top, 1.0) * (r.h - 3))
                a, b = (y, y) if last is None else (min(y, last), max(y, last))
                x0 = max(x, r.x)
                c.rect((x0, y + 2, x + w - x0, 1), "#101010")   # stands out over the bars
                c.rect((x0, a, 2, b - a + 2), colour)
                c.rect((x0, y, x + w - x0, 2), colour)
                last = y
            else:
                last = None
            x += w

    def held_at(self, page):
        """Top left corner of the HELD badge."""
        return WIDTH // 2 - 46, HEIGHT - 32

    NOTE_X, NOTE_Y, NOTE_PAGE_X = 10, 18, 10    # from the tile's top right corner

    def note(self, c, r, texts, page, colour=None):
        """A few words in the title row, about old readings or a warning. Draws the first text
        that fits."""
        room = r.w - 230 if page else r.w - 62
        text = next((t for t in texts if c.text_w(t, self.words, 14) <= room), texts[-1])
        c.text(r.r - (self.NOTE_PAGE_X if page else self.NOTE_X), r.y + self.NOTE_Y, text,
               self.words, 14, colour or self.warn, "rm")

    def alarm(self, c, r, bad):
        """Makes a tile stand out. Returns the colour it used."""
        colour = "#F2552C" if bad > 1 else self.warn
        c.frame(r, colour, 3)
        return colour

    def sample_tag(self, c, x, y):
        """Marks made-up numbers. x, y = top right corner."""
        w = c.text_w(SAMPLE, self.words, 14) + 14
        c.rrect(Rect(x - w, y, w, 20), 4, self.hot)
        c.text(x - w // 2, y + 10, SAMPLE, self.words, 14, "#ffffff", "mm")


class Handheld(Skin):
    """An off-white (or graphite) housing, colour keys, a black LCD."""
    nav = ("home", "gpu", "claude", "clock")
    NAV_LABELS = {"home": "PC", "gpu": "GPU", "claude": "CLAUDE", "clock": "CLOCK"}
    KEYS = {"home": ("#F6C21B", "#22211E"), "gpu": ("#2DA24C", "#0C1A10"),
            "claude": ("#F28B25", "#22211E"), "clock": ("#2C5FD4", "#FFFFFF")}
    RAIL = 84
    numbers, words = "geist-mono", "geist"
    # the LCD is black in both modes
    lcd, fg, dim, track = "#16171A", "#EDEBE6", "#A9A79F", "#2C2D32"
    warn, hot = "#FFB84D", "#E4372D"
    s = {"cpu": "#F6C21B", "cpu_e": "#F28B25", "ram": "#7AA2FF", "down": "#27B3C8",
         "up": "#F28B25", "net": "#27B3C8", "disk": "#B58BF0", "gpu": "#2DA24C", "vram": "#B58BF0",
         "temp": "#FFB84D", "claude": "#F28B25", "clock": "#EDEBE6"}

    def __init__(self, dark=True):
        self.name = "handheld-dark" if dark else "handheld-light"
        self.label = "Handheld " + ("dark" if dark else "light")
        if dark:
            self.bg, self.edge, self.hi, self.ink = "#313134", "#18181A", "#4B4B4F", "#ECEAE5"
            self.metal = "#7D8085"
        else:
            self.bg, self.edge, self.hi, self.ink = "#E4E1D9", "#B6B3AB", "#FCFBF8", "#22211E"
            self.metal = "#B3B6BA"

    def ground(self, c, page):
        c.rect((0, 0, WIDTH, HEIGHT), self.bg)
        c.rect((self.RAIL - 5, 0, 3, HEIGHT), self.metal)

    def home_tiles(self):
        x, w = self.RAIL + 4, WIDTH - self.RAIL - 10
        return {"cpu": Rect(x, 6, 230, 164), "gpu": Rect(x + 236, 6, w - 236, 164),
                "ram": Rect(x, 176, 120, 138), "net": Rect(x + 126, 176, 142, 138),
                "disk": Rect(x + 274, 176, w - 274, 138)}

    def held_at(self, page):
        """In the title row, so it covers no reading."""
        return (300 if page == "claude" else WIDTH - 80), 10

    def page_rect(self):
        return Rect(self.RAIL + 4, 6, WIDTH - self.RAIL - 10, HEIGHT - 12)

    def tile(self, c, r, title, key=None, pressed=False, sample=False):
        """An LCD set into the housing. Returns the area for content."""
        c.rrect(Rect(r.x, r.y + 1, r.w, r.h), 10, self.hi)
        c.rrect(Rect(r.x, r.y, r.w, r.h - 1), 10, "#26272C" if pressed else self.lcd)
        if title:
            c.circle(r.x + 16, r.y + 18, 5, self.s.get(key, self.fg))
            c.text(r.x + 27, r.y + 18, title, self.words, 18, self.dim, "lm")
        if sample:
            self.sample_tag(c, r.r - 10, r.y + 8)
        top = 34 if title else 10
        return Rect(r.x + 11, r.y + top, r.w - 22, r.h - top - 11)

    def nav_rects(self):
        h = HEIGHT // len(self.nav)
        return {p: Rect(0, i * h, self.RAIL - 5, h) for i, p in enumerate(self.nav)}

    def draw_nav(self, c, active, pressed):
        for page, r in self.nav_rects().items():
            k, glyph = self.KEYS[page]
            cx, cy, down = r.cx, r.y + 31, 3 if pressed == page else 0
            if active == page:
                c.circle(cx, cy + 1, 29, self.ink)
                c.circle(cx, cy + 1, 26, self.bg)
            c.circle(cx, cy + 3, 22, mix(k, "#000000", 0.55))
            c.circle(cx, cy + down, 22, k)
            icon(c, page, cx, cy + down, 11, glyph, k)
            c.text(cx, r.y + 69, self.NAV_LABELS[page], self.words, 15,
                   self.ink if active == page else mix(self.ink, self.bg, 0.35), "mm")


class Comic(Skin):
    """Ink-bordered panels with yellow narration, no nav bar. Tap a panel to
    open it, the X closes it."""
    shouts = True
    NOTE_X, NOTE_Y, NOTE_PAGE_X = 14, 46, 14     # below the caption
    numbers, words = "archivo", "dm-sans"
    INK, PAPER, YELLOW, PINK = "#22190F", "#F7ECD8", "#F4B731", "#F7A1C4"
    TEAL, RED, RED_INK, CREAM = "#1C9C9A", "#F2552C", "#BF3A17", "#FFF8EC"
    warn, hot = YELLOW, RED_INK
    TITLES = {"cpu": "MEANWHILE, IN THE CPU...", "ram": "MEMORY", "net": "THE WIRES",
              "disk": "THE VAULT", "gpu": "THE GPU"}

    def __init__(self, dark=True):
        self.name = "comic-ink" if dark else "comic-paper"
        self.label = "Comic " + ("ink" if dark else "paper")
        self.dark = dark
        if dark:
            self.bg, self.fg, self.dim, self.line = self.INK, self.PAPER, "#CDBF9F", self.PAPER
            self.panel, self.track = "#33271A", "#54432F"
            self.s = {"cpu": self.YELLOW, "cpu_e": self.PINK, "ram": self.PINK, "down": "#35C2BF",
                      "up": self.RED, "disk": self.YELLOW, "gpu": "#35C2BF", "vram": self.PINK,
                      "temp": self.RED, "claude": self.RED, "clock": self.YELLOW}
        else:
            self.bg, self.fg, self.dim, self.line = "#F2E6CC", self.INK, "#5E4F3B", self.INK
            self.panel, self.track = self.PAPER, "#DCCDAF"
            self.warn = self.RED_INK        # yellow vanishes on paper
            self.s = {"cpu": self.INK, "cpu_e": self.RED_INK, "ram": self.TEAL,
                      "down": self.TEAL, "up": self.RED_INK, "disk": self.RED,
                      "gpu": self.TEAL, "vram": self.RED, "temp": self.RED_INK,
                      "claude": self.RED_INK, "clock": self.INK}

    def home_tiles(self):
        return {"cpu": Rect(6, 6, 274, 180), "gpu": Rect(286, 6, 188, 180),
                "ram": Rect(6, 192, 152, 122), "net": Rect(164, 192, 152, 122),
                "disk": Rect(322, 192, 152, 122)}

    def page_rect(self):
        return Rect(6, 6, WIDTH - 12, HEIGHT - 12)

    def _dots(self, c, r, colour):
        """Halftone dots fading out of the top right corner."""
        for row in range(4):
            for col in range(9 - 2 * row):
                size = 5 - (row + col) // 3
                c.rect((r.r - 12 - col * 10, r.y + 6 + row * 10, size, size), colour)

    def tile(self, c, r, title, key=None, pressed=False, sample=False):
        fill = self.panel
        if key == "gpu" and not self.dark:
            fill = self.YELLOW
        c.rect(r, self.line)
        c.rect(r.inset(3), mix(fill, self.line, 0.15) if pressed else fill)
        if r.h > 150:
            self._dots(c, r.inset(3), mix(fill, self.line, 0.16))
        top = 12
        if title:
            title = self.TITLES.get(key, title) if r.w > 150 else title
            w = c.text_w(title, self.words, 16) + 20
            c.rect((r.x, r.y, w + 3, 31), self.line)
            c.rect((r.x + 3, r.y + 3, w - 3, 25), self.PINK if key == "gpu" else self.YELLOW)
            c.text(r.x + 11, r.y + 15, title, self.words, 16, self.INK, "lm")
            top = 38
        if sample:
            self.sample_tag(c, r.r - 76, r.y + 9)
        return Rect(r.x + 13, r.y + top, r.w - 26, r.h - top - 12)

    def bar(self, c, r, frac, colour, track=None):
        """A solid bar in an ink outline."""
        c.rect(r, self.line)
        c.rect(r.inset(2), track or self.track)
        c.rect((r.x + 2, r.y + 2, round((r.w - 4) * min(max(frac, 0), 1)), r.h - 4), colour)

    def close_rect(self):
        return Rect(WIDTH - 70, 0, 70, 66)

    def draw_close(self, c, pressed):
        cx, cy, d = WIDTH - 36, 34, 3 if pressed else 0
        c.circle(cx + 4, cy + 4, 22, "#000000" if self.dark else self.INK)
        c.circle(cx + d, cy + d, 23, self.INK)
        c.circle(cx + d, cy + d, 20, self.CREAM)
        for sx in (1, -1):
            c.poly([(cx + d - 9 * sx, cy + d - 6), (cx + d - 6 * sx, cy + d - 9),
                    (cx + d + 9 * sx, cy + d + 6), (cx + d + 6 * sx, cy + d + 9)], self.INK)

    def bang(self, c, x, y, word, size=40, fill=None):
        """Sound effect lettering: ink stroke, hard drop."""
        for dx, col in ((3, "#000000"), (0, fill or self.YELLOW)):
            c.text(x + dx, y + dx, word, "bangers", size, col, "mm", 3, "#000000")


class Blueprint(Skin):
    """A drawing sheet with the pages in its title block."""
    name, label = "blueprint", "Blueprint"
    nav = ("home", "gpu", "claude", "clock")
    NAV_LABELS = {"home": "SYSTEM", "gpu": "GPU", "claude": "CLAUDE", "clock": "CLOCK"}
    numbers, words = "space", "plex-mono"
    bg, fg, dim, track = "#163A5F", "#FFFFFF", "#A9C1D9", "#28517A"
    line, deep, inset = "#8FD3FF", "#0B1F36", "#112F50"
    grid, edge = "#1D4168", "#4D83AF"
    title_y = NOTE_Y = 16
    warn, hot = "#FFD23F", "#D9480F"
    s = {"cpu": "#8FD3FF", "cpu_e": "#FFD23F", "ram": "#8FD3FF", "down": "#7FE0B0",
         "up": "#FF8552", "disk": "#FFD23F", "gpu": "#7FE0B0", "vram": "#8FD3FF",
         "temp": "#FF8552", "claude": "#FF8552", "clock": "#FFFFFF"}

    def ground(self, c, page):
        c.rect((0, 0, WIDTH, HEIGHT), self.bg)
        for k in range(0, WIDTH, 24):
            c.rect((k, 0, 1, HEIGHT), self.grid)
        for k in range(0, HEIGHT, 24):
            c.rect((0, k, WIDTH, 1), self.grid)

    def home_tiles(self):
        return {"cpu": Rect(8, 8, 464, 118), "ram": Rect(8, 134, 149, 118),
                "net": Rect(165, 134, 150, 118), "disk": Rect(323, 134, 149, 118)}

    def page_rect(self):
        return Rect(8, 8, WIDTH - 16, 244)

    def tile(self, c, r, title, key=None, pressed=False, sample=False):
        c.rect(r, self.edge)
        c.rect(r.inset(1), self.track if pressed else self.inset)
        for x in (r.x - 1, r.r - 13):
            for y in (r.y - 1, r.b - 1):
                c.rect((x, y, 14, 2), self.line)
        for x in (r.x - 1, r.r - 1):
            for y in (r.y - 1, r.b - 13):
                c.rect((x, y, 2, 14), self.line)
        if title:
            c.text(r.x + 10, r.y + self.title_y, title, self.words, 17, self.line, "lm")
        if sample:
            self.sample_tag(c, r.r - 10, r.y + 7)
        top = 28 if title else 8
        return Rect(r.x + 10, r.y + top, r.w - 20, r.h - top - 10)

    def nav_rects(self):
        w = WIDTH // len(self.nav)
        return {p: Rect(i * w, 258, w, 62) for i, p in enumerate(self.nav)}

    def draw_nav(self, c, active, pressed):
        for page, r in self.nav_rects().items():
            on = active == page
            c.rect(r, self.line)
            c.rect(Rect(r.x + 1, r.y + 2, r.w - 2, r.h - 2),
                   "#FF5F1F" if on else (self.track if pressed == page else self.deep))
            c.text(r.cx, r.cy + 1, self.NAV_LABELS[page], self.words, 20,
                   self.deep if on else self.fg, "mm")


class GreenBlueprint(Blueprint):
    """Blueprint in green with no nav bar. The main page has a tile for
    every metric, and a tap anywhere on a page goes back to it."""
    name, label = "blueprint-green", "Blueprint green"
    nav = ()
    bg, dim, track = "#14452F", "#A9D6BD", "#25583F"
    line, deep, inset = "#8FF0B8", "#08200F", "#0D3222"
    grid, edge = "#1B4F38", "#43916A"
    NOTE_PAGE_X = 44        # left of the close mark
    title_y = NOTE_Y = 14   # shorter tiles, so keep clear of the numbers
    s = {"cpu": "#8FF0B8", "cpu_e": "#FFD23F", "ram": "#8FF0B8", "down": "#8FF0B8",
         "up": "#FFB05C", "disk": "#8FF0B8", "gpu": "#8FF0B8", "vram": "#FFD23F",
         "temp": "#FFB05C", "claude": "#FFB05C", "clock": "#FFFFFF"}

    def home_tiles(self):
        return {"cpu": Rect(8, 8, 264, 102), "gpu": Rect(280, 8, 192, 102),
                "ram": Rect(8, 118, 149, 102), "top": Rect(165, 118, 150, 102),
                "disk": Rect(323, 118, 149, 102),
                "claude": Rect(8, 228, 190, 84), "net": Rect(206, 228, 266, 84)}

    def page_rect(self):
        return Rect(8, 8, WIDTH - 16, HEIGHT - 16)

    def nav_rects(self):
        return {}

    def held_at(self, page):
        """In the title row, so it covers no reading."""
        return (196 if page == "home" else 280), 10

    def sample_tag(self, c, x, y):
        # in a page's title row the corner belongs to the close mark
        super().sample_tag(c, x - 34 if y < 30 else x, y)

    def close_rect(self):
        return Rect(0, 0, WIDTH, HEIGHT)

    def draw_close(self, c, pressed):
        x, y = WIDTH - 28, 25
        for sx in (1, -1):
            c.poly([(x - 8 * sx, y - 6), (x - 6 * sx, y - 8), (x + 8 * sx, y + 6),
                    (x + 6 * sx, y + 8)], self.fg if pressed else self.line)


def set_pages(pages):
    """Limits the nav keys to these pages, in this order."""
    for s in SKINS.values():
        if s.nav:
            s.nav = tuple(pages)


SKINS = {s.name: s for s in (Handheld(True), Handheld(False), Comic(True),
                             Comic(False), Blueprint(), GreenBlueprint())}
