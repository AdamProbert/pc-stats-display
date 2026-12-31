"""Page layouts. A page draws from a Snapshot and never touches a provider.

Add a metric: write a provider, then a function here that draws it in a tile.
"""
from .canvas import HEIGHT, WIDTH, Canvas, Rect

ORDER = ("home", "gpu", "claude", "clock")
DETAILS = {"cpu": "home", "ram": "home", "net": "home", "disk": "home", "top": "home"}
TITLES = {"cpu": "CPU", "ram": "RAM", "net": "NETWORK", "disk": "DISK", "gpu": "GPU",
          "claude": "CLAUDE", "top": "BUSIEST"}
SHORT = {**TITLES, "net": "NET"}
GB = 1024 ** 3
DISK_FULL = 95, 98      # %, warning and alarm

# Made up until there's a provider for it. Always drawn with a SAMPLE tag.
MEETING_AT, MEETING = "14:30", "Design review"


def rate(v):
    """Bytes per second as (number, unit), at most 4 characters of number."""
    if v is None:
        return "--", ""
    for unit in ("KB/s", "MB/s", "GB/s"):
        v /= 1000
        if v < 999.5:
            return ("%.1f" % v if v < 9.95 else "%.0f" % v), unit
    return "%.0f" % v, unit


def pct(v):
    return "--" if v is None else "%.0f" % v


def number(c, skin, x, y, value, unit, size, fill=None, anchor="l", fit=None, tint=None):
    """A big number with a smaller unit after it; y is the baseline. It shrinks
    if it would be wider than fit."""
    usize = max(16, int(size * 0.5))
    while fit and c.digits_w(value, skin.numbers, size) + 3 + c.text_w(unit, skin.words, usize) > fit:
        size -= 2
    w = c.digits_w(value, skin.numbers, size)
    if anchor == "r":
        x -= w + 3 + c.text_w(unit, skin.words, usize)
    c.digits(x, y, value, skin.numbers, size, fill or skin.fg)
    c.text(x + w + 3, y, unit, skin.words, usize, tint or skin.dim)
    return x + w


def level(skin, v, colour, warm=80, hot=92):
    """Colour by load. Values that need a look change colour."""
    if v is None or v < warm:
        return colour
    return skin.warn if v < hot else "#F2552C"


def cpu_temp(c, skin, x, y, s, size, anchor="l"):
    d = s.get("cpu_temp")
    t = d and d["temp"]
    number(c, skin, x, y, pct(t), "°C", size, level(skin, t, skin.fg, 85, 95), anchor,
           tint=skin.s["temp"])


def ago(seconds):
    if seconds is None:
        return "no data"
    n, unit = ((1, "m") if seconds < 60 else (seconds / 60, "m") if seconds < 3600
               else (seconds / 3600, "h"))
    return "%d%s old" % (n, unit)


def stale_note(s, page):
    """What to say about old numbers on a page or tile, longest first."""
    second = {"cpu": ("cpu_temp", "temp "), "net": ("ping", "ping ")}.get(page)
    for name, what in filter(None, ((page, ""), second)):
        old = s.stale(name)
        if old:
            age, why = what + ago(old[0]), old[1]
            return [age + ": " + why, why, age]
    return None


def core_colours(skin, cores, p_threads):
    return [level(skin, v, skin.s["cpu"] if i < p_threads else skin.s["cpu_e"], 101, 101)
            for i, v in enumerate(cores)]


def shout(c, skin, x, y, word, size=40):
    if skin.shouts:
        skin.bang(c, x, y, word, size)


# ---- tiles: draw one metric into r ----

def cpu_graph(c, skin, r, s, n):
    """Load as bars and temperature as a line. Both go from 0 to 100, the CPU
    slows itself down at about 100 °C. The units have the colours."""
    skin.history(c, r, s.history("cpu.total"), skin.s["cpu"], n=n, guides=True)
    skin.trace(c, r, s.history("cpu_temp.temp"), skin.s["temp"], n=n)


def cpu_tile(c, skin, r, s):
    d = s.get("cpu")
    total, tint = d and d["total"], skin.s["cpu"]
    if r.w / r.h > 2.4:             # wide: numbers left, graph right
        gw = min(280, r.w - 98)
        big = min(52, int(r.h * 0.64))
        number(c, skin, r.x, r.y + int(big * 0.78), pct(total), "%", big, fit=r.w - gw - 8, tint=tint)
        cpu_temp(c, skin, r.x, r.b - 1, s, int(r.h * 0.42))
        cpu_graph(c, skin, Rect(r.r - gw, r.y, gw, r.h), s, gw // 3)
    else:                           # tall: numbers above, graph below
        number(c, skin, r.x, r.y + 56, pct(total), "%", 66, tint=tint)
        if skin.shouts and total is not None and total >= 85:
            shout(c, skin, r.r - 48, r.y + 28, "WHIRR!", 38)
        else:
            cpu_temp(c, skin, r.r, r.y + 56, s, 28, "r")
        cpu_graph(c, skin, Rect(r.x, r.y + 68, r.w, r.h - 68), s, r.w // 4)


def ram_tile(c, skin, r, s):
    d = s.get("ram")
    v = d and d["percent"]
    size = min(52, int((r.h - 36) / 0.78))
    number(c, skin, r.x, r.y + int(size * 0.76), pct(v), "%", size, fit=r.w)
    c.text(r.x, r.b - 20, "%.0f of %.0f GB" % (d["used"] / GB, d["total"] / GB) if d else "",
           skin.words, 16, skin.dim)
    skin.bar(c, Rect(r.x, r.b - 13, r.w, 13), (v or 0) / 100, level(skin, v, skin.s["ram"], 85, 95))


def size_of(v):
    """Bytes as (number, unit)."""
    if v is None:
        return "--", ""
    for unit in ("MB", "GB", "TB"):
        v /= 1000 if unit != "MB" else 1e6
        if v < 999.5:
            break
    return ("%.1f" % v if v < 9.95 else "%.0f" % v), unit


def latency(s):
    d = s.get("ping")
    return "" if d is None else "offline" if d["lost"] >= 3 else \
        "-- ms" if d["ms"] is None else "%.0f ms" % d["ms"]


def net_wide(c, skin, r, s):
    """Speeds on the left, today's data on the right, latency in the title."""
    d = s.get("net") or {}
    if not (s.stale("net") or s.stale("ping") or "net" in s.alerts):
        y = r.y - 8
        c.text(r.x + c.text_w(TITLES["net"], skin.words, 17) + 12, y, latency(s), skin.words, 17, skin.fg)
        c.text(r.r, y, "today", skin.words, 15, skin.dim, "rs")
    for i, way in enumerate(("down", "up")):
        base = r.y + 18 + i * (r.h - 19)
        n, unit = rate(d.get(way))
        c.arrow(r.x + 7, base - 8, 13, way, skin.s[way])
        x = number(c, skin, r.x + 20, base, n, "", 24)
        c.text(x + 5, base, unit, skin.words, 15, skin.dim)
        n, unit = size_of(d.get("today_" + way))
        c.text(r.r, base, unit, skin.words, 15, skin.dim, "rs")
        c.text(r.r - c.text_w(unit, skin.words, 15) - 5, base, n, skin.numbers, 22, skin.fg, "rs")


def top_tile(c, skin, r, s):
    d = s.get("top")
    p = d["programs"][0] if d and d["programs"] else None
    size = 24
    while p and size > 14 and c.text_w(p["name"], skin.numbers, size) > r.w:
        size -= 1
    c.text(r.x, r.y + 20, p["name"] if p else "--", skin.numbers, size, skin.fg)
    if p:
        c.text(r.x, r.y + 42, "%s%% CPU" % pct(p["cpu"]), skin.words, 16, skin.dim)
        c.text(r.x, r.y + 61, "%.1f GB RAM" % (p["ram"] / GB), skin.words, 16, skin.dim)


def net_tile(c, skin, r, s):
    if r.w > 200:
        return net_wide(c, skin, r, s)
    d = s.get("net") or {"down": None, "up": None}
    step = r.h // 2
    for i, (key, way) in enumerate((("down", "down"), ("up", "up"))):
        base = r.y + i * step + min(34, step - 6)
        n, unit = rate(d[key])
        c.arrow(r.x + 8, base - 12, 16, way, skin.s[key])
        size = 36
        while 22 + c.digits_w(n, skin.numbers, size) + 5 + c.text_w(unit, skin.words, 16) > r.w:
            size -= 1
        x = number(c, skin, r.x + 22, base, n, "", size)
        c.text(x + 5, base, unit, skin.words, 16, skin.dim)


def disk_tile(c, skin, r, s):
    d = s.get("disk") or {"drives": [], "read": None, "write": None}
    step = r.h // 2
    if not d["drives"]:
        number(c, skin, r.x, r.y + 39, "--", "%", 52, fit=r.w)
    for i, drv in enumerate(d["drives"][:2]):
        y = r.y + i * step
        tight = step < 36
        c.text(r.x, y + 20 - tight, drv["name"], skin.words, 20, skin.fg)
        c.text(r.r, y + 20 - tight, "%.0f%%" % drv["percent"], skin.numbers, 24, skin.fg, "rs")
        skin.bar(c, Rect(r.x, y + 26 - 2 * tight, r.w, max(5, min(12, step - 30))), drv["percent"] / 100,
                 level(skin, drv["percent"], skin.s["disk"], *DISK_FULL))


def gpu_tile(c, skin, r, s):
    d = s.get("gpu")
    load, temp = (d["load"], d["temp"]) if d else (None, None)
    if r.h < 80:                    # one row of numbers over the graph
        number(c, skin, r.x, r.y + 35, pct(load), "%", 44)
        number(c, skin, r.r, r.y + 35, pct(temp), "°C", 32, level(skin, temp, skin.fg, 75, 84), "r")
        skin.history(c, Rect(r.x, r.y + 42, r.w, r.h - 42), s.history("gpu.load"),
                     skin.s["gpu"], n=43)
        return
    if r.h < 125:                   # no room for a row of its own under the number
        number(c, skin, r.x, r.y + 40, pct(load), "%", 52, fit=r.w)
        number(c, skin, r.x, r.y + 74, pct(temp), "°C", 32, level(skin, temp, skin.fg, 75, 84))
        skin.history(c, Rect(r.x, r.y + 82, r.w, r.h - 82), s.history("gpu.load"),
                     skin.s["gpu"], n=32)
        return
    number(c, skin, r.x, r.y + 56, pct(load), "%", 58)
    c.text(r.x, r.b - 42, "%s°C" % pct(temp), skin.numbers, 30, skin.fg)
    if temp is not None and temp >= 80 and skin.shouts:
        shout(c, skin, r.r - 38, r.b - 50, "SIZZLE!", 30)
    elif d:
        c.text(r.r, r.b - 42, "%.1f GB" % (d["mem_used"] / GB), skin.words, 18, skin.fg, "rs")
    skin.history(c, Rect(r.x, r.b - 34, r.w, 34), s.history("gpu.load"), skin.s["gpu"], n=32)


def claude_limits(s):
    """(label, percent used, when it resets) for the session and the week."""
    d = s.get("claude") or {}
    for name in ("session", "week"):
        used, at = d.get(name), d.get(name + "_resets")
        if at and at <= s.now:      # a new period, so the number is about the last one
            used = at = None
        day = "" if at and at.date() == s.now.date() else "%a "
        yield name.upper(), used, at.strftime("resets " + day + "%H:%M") if at else ""


def claude_tile(c, skin, r, s):
    """Session and week, one above the other."""
    size, wide = 24, c.text_w("SESSION", skin.words, 16) + 8
    for i, (label, used, _) in enumerate(claude_limits(s)):
        base = r.y + 18 + i * (r.h - 19)
        c.text(r.x, base - 1, label, skin.words, 16, skin.fg)
        number(c, skin, r.r, base, pct(used), "%", size, anchor="r")
        x = r.x + wide
        skin.segments(c, Rect(x, base - 12, r.r - 60 - x, 11), (used or 0) / 100,
                      level(skin, used, skin.s["claude"]), seg=3, gap=1)


TILES = {"cpu": cpu_tile, "ram": ram_tile, "net": net_tile, "disk": disk_tile, "gpu": gpu_tile,
         "claude": claude_tile, "top": top_tile}


# ---- full pages ----

def home(c, skin, s, ui):
    for key, r in skin.home_tiles().items():
        inner = skin.tile(c, r, TITLES[key] if r.w > 170 else SHORT[key], key, ui.pressed == key)
        TILES[key](c, skin, inner, s)
        note, colour = stale_note(s, key), None
        if note:
            note = [note[-1], "old"]
        elif key in s.alerts:
            bad, note = s.alerts[key]
            colour = skin.alarm(c, r, bad)
        if note:
            skin.note(c, r, note, False, colour)
        ui.target(key, r, "open")


def gpu(c, skin, s, ui):
    d = s.get("gpu")
    r = skin.tile(c, skin.page_rect(), "GPU", "gpu")
    load, temp = (d["load"], d["temp"]) if d else (None, None)
    big = 84 if r.h > 220 else 72
    number(c, skin, r.x, r.y + big - 14, pct(load), "%", big)
    right = r.r - (62 if skin.shouts else 0)
    number(c, skin, right, r.y + big - 14, pct(temp), "°C", big - 20,
           level(skin, temp, skin.fg, 75, 84), "r")
    y = r.y + big
    h = r.h - big - 62
    skin.history(c, Rect(r.x, y, r.w, h), s.history("gpu.load"), skin.s["gpu"], n=60,
                 guides=True)
    c.text(r.x, r.b - 26, "VRAM", skin.words, 20, skin.fg)
    if d:
        c.text(r.r, r.b - 26, "%.1f of %.0f GB" % (d["mem_used"] / GB, d["mem_total"] / GB),
               skin.words, 20, skin.fg, "rs")
        full = d["mem_used"] / d["mem_total"]
        skin.bar(c, Rect(r.x, r.b - 18, r.w, 18), full,
                 level(skin, full * 100, skin.s["vram"], 85, 95))
    if temp is not None and temp >= 80:
        shout(c, skin, r.cx + 20, y + h // 2, "SIZZLE!", 64)


def cpu(c, skin, s, ui):
    d = s.get("cpu")
    cores = d["cores"] if d else []
    r = skin.tile(c, skin.page_rect(), "CPU, %d THREADS" % len(cores) if cores else "CPU",
                  "cpu" if skin.nav else None)
    number(c, skin, r.x, r.y + 58, pct(d and d["total"]), "%", 72, tint=skin.s["cpu"])
    cpu_temp(c, skin, r.x + 162, r.y + 58, s, 40)
    hx = r.x + 262
    cpu_graph(c, skin, Rect(hx, r.y + 4, r.r - hx - (62 if skin.shouts else 0), 56), s, 44)
    p = min(s.p_threads, len(cores))
    bars = Rect(r.x, r.y + 72, r.w, r.h - 98)
    w = max(1, (bars.w - 14 - 3 * (len(cores) - 2)) // max(1, len(cores)))
    colours = core_colours(skin, cores, s.p_threads)
    for a, b, label in ((0, p, "P-CORES"), (p, len(cores), "E-CORES")):
        if b > a:
            group = (b - a) * (w + 3) - 3
            x = bars.r - group if a else bars.x
            skin.columns(c, Rect(x, bars.y, group, bars.h), cores[a:b], colours[a:b], 3, w=w)
            c.text(x + group // 2, r.b + 1, label, skin.words, 17, skin.dim, "ms")


def ram(c, skin, s, ui):
    d = s.get("ram")
    r = skin.tile(c, skin.page_rect(), "RAM", "ram")
    v = d and d["percent"]
    number(c, skin, r.x, r.y + 62, pct(v), "%", 80)
    skin.bar(c, Rect(r.x, r.y + 78, r.w, 26), (v or 0) / 100, level(skin, v, skin.s["ram"], 85, 95))
    if d:
        rows = (("In use", d["used"], d["total"]), ("Page file", d["swap_used"], d["swap_total"]))
        for i, (label, used, total) in enumerate(rows):
            y = r.y + 136 + i * 28
            c.text(r.x, y, label, skin.words, 20, skin.dim)
            c.text(r.r, y, "%.1f of %.0f GB" % (used / GB, total / GB), skin.words, 20, skin.fg, "rs")
    top = r.y + 180
    if r.b - top > 30:
        skin.history(c, Rect(r.x, top, r.w, r.b - top), s.history("ram.percent"), skin.s["ram"],
                     n=60, guides=True)


def _two_rates(c, skin, s, r, rows, totals=("", "")):
    """Two rates one above the other, each with its history. The graphs scale
    to their own peak, so the peak is written next to them."""
    h = r.h // 2
    flat = h < 90                   # no room below the number: graph beside it
    for i, (value, hist, label, way, colour) in enumerate(rows):
        y = r.y + i * h
        n, unit = rate(value)
        size = 38 if flat else 48
        base = y + size
        c.arrow(r.x + 10, base - 13, 20, way, colour)
        x = number(c, skin, r.x + 32, base, n, "", size)
        c.text(x + 6, base, unit, skin.words, 20, skin.dim)
        box = (Rect(r.x + 184, y + 8, r.w - 184, h - 14) if flat
               else Rect(r.x, y + 58, r.w, h - 66))
        bars = 40 if flat else 60
        values = s.history(hist)[-(-(-box.w // (box.w // bars))):]     # the ones that fit
        note = ("peak %s %s" % rate(max(values))) if values else ""
        if h < 60:                      # no room for the peak
            pass
        elif flat:
            c.text(r.x, base + 23, label, skin.words, 16, colour)
            c.text(r.x + c.text_w(label, skin.words, 16) + 8, base + 23, note, skin.words, 16, skin.dim)
        else:
            right = r.r - (62 if skin.shouts and i == 0 else 0)
            both = ", ".join(filter(None, (totals[i], note)))
            if c.text_w(both, skin.words, 18) < right - x - 80:
                note = both
            elif totals[i]:         # what's left without the peak
                note = totals[i]
            c.text(right, base, note, skin.words, 18,
                   skin.dim, "rs")
        skin.history(c, box, values, colour, top=max([1e5, *values]), n=bars, guides=True)


def net(c, skin, s, ui):
    d = s.get("net") or {"down": None, "up": None}
    ping = latency(s)
    r = skin.tile(c, skin.page_rect(), "NETWORK" + (", " + ping if ping else ""), "net")
    _two_rates(c, skin, s, r, ((d["down"], "net.down", "", "down", skin.s["down"]),
                               (d["up"], "net.up", "", "up", skin.s["up"])),
               ["%s %s today" % size_of(d[k]) if d.get(k) is not None else ""
                for k in ("today_down", "today_up")])


def top(c, skin, s, ui):
    """What's using the PC, the busiest first."""
    r = skin.tile(c, skin.page_rect(), "BUSIEST PROGRAMS", "top")
    right = r.r - (62 if skin.shouts else 0)
    c.text(right - 100, r.y + 14, "CPU", skin.words, 16, skin.dim, "rs")
    c.text(right, r.y + 14, "RAM", skin.words, 16, skin.dim, "rs")
    for i, p in enumerate((s.get("top") or {"programs": ()})["programs"]):
        y = r.y + 46 + i * 38
        if y > r.b:
            break
        name = p["name"]
        while len(name) > 3 and c.text_w(name, skin.words, 20) > right - r.x - 164:
            name = name[:-1].rstrip()
        c.text(r.x, y, name, skin.words, 20, skin.fg)
        c.text(right - 100, y, pct(p["cpu"]) + "%", skin.numbers, 22, skin.fg, "rs")
        c.text(right, y, "%.1f GB" % (p["ram"] / GB), skin.words, 18, skin.dim, "rs")
        skin.bar(c, Rect(r.x, y + 7, r.w, 5), p["cpu"] / 100, skin.s["cpu"])


def disk(c, skin, s, ui):
    d = s.get("disk") or {"drives": [], "read": None, "write": None}
    r = skin.tile(c, skin.page_rect(), "DISK", "disk")
    for i, drv in enumerate(d["drives"][:2]):
        y = r.y + i * 46
        c.text(r.x, y + 22, drv["name"], skin.words, 24, skin.fg)
        c.text(r.r - (62 if skin.shouts and i == 0 else 0), y + 22, "%.0f GB free" % (drv["free"] / GB), skin.words, 20, skin.fg, "rs")
        skin.bar(c, Rect(r.x, y + 28, r.w, 14), drv["percent"] / 100,
                 level(skin, drv["percent"], skin.s["disk"], *DISK_FULL))
    y = r.y + 100
    _two_rates(c, skin, s, Rect(r.x, y, r.w, r.b - y),
               ((d["read"], "disk.read", "READ", "down", skin.s["down"]),
                (d["write"], "disk.write", "WRITE", "up", skin.s["up"])))


def claude(c, skin, s, ui):
    r = skin.tile(c, skin.page_rect(), "CLAUDE CODE", "claude")
    h = r.h // 2
    for i, (label, used, resets) in enumerate(claude_limits(s)):
        y = r.y + i * h
        right = r.r - (62 if skin.shouts and i == 0 else 0)
        number(c, skin, r.x, y + 54, pct(used), "%", 68)
        c.text(right, y + 28, label, skin.words, 22, skin.fg, "rs")
        c.text(right, y + 54, resets, skin.words, 18, skin.dim, "rs")
        skin.bar(c, Rect(r.x, y + 66, r.w, min(28, h - 76)), (used or 0) / 100,
                 level(skin, used, skin.s["claude"]))


def clock(c, skin, s, ui):
    r = skin.tile(c, skin.page_rect(), None, "clock")
    now = s.now
    size = 124 if skin.numbers == "geist-mono" else 112 if skin.numbers != "archivo" else 104
    face, text = skin.numbers, now.strftime("%H:%M")
    c.digits(r.cx - c.digits_w(text, face, size) / 2, r.y + (108 if r.h > 240 else 98), text, face, size,
             skin.fg)
    c.text(r.cx, r.y + (150 if r.h > 240 else 134), "%s %d %s" % (now.strftime("%A"), now.day, now.strftime("%B")),
           skin.words, 24, skin.dim, "ms")
    y = r.b - 66
    c.rect((r.x, y - 10, r.w, 2), skin.track)
    c.text(r.x, y + 24, MEETING_AT, skin.words, 24, skin.fg)
    c.text(r.x + 82, y + 24, MEETING, skin.words, 22, skin.fg)
    c.text(r.x + 82, y + 52, "in 25 min", skin.words, 20, skin.dim)
    skin.sample_tag(c, r.r, y + 32)


def idle(c, skin, s, ui):
    """The quiet screen. Black, since the backlight can't be turned off. It
    moves a little every minute."""
    c.rect((0, 0, WIDTH, HEIGHT), "#000000")
    dx, dy = (s.now.minute % 5 - 2) * 12, (s.now.minute % 3 - 1) * 16
    c.text(WIDTH // 2 + dx, 190 + dy, s.now.strftime("%H:%M"), skin.numbers, 120,
           skin.idle if hasattr(skin, "idle") else "#6E6A62", "ms")
    if skin.shouts:
        skin.bang(c, 380 + dx, 66 + dy, "ZZZ", 48, "#8A6A22")
    ui.target("wake", Rect(0, 0, WIDTH, HEIGHT), "wake")


def notice(title, detail):
    """A screen for when the app isn't there to update it."""
    c = Canvas()
    c.text(WIDTH // 2, 150, title, "geist", 34, "#EDEBE6", "ms")
    c.text(WIDTH // 2, 190, detail, "geist", 20, "#A9A79F", "ms")
    return c


PAGES = {"home": home, "gpu": gpu, "claude": claude, "clock": clock, "idle": idle,
         "cpu": cpu, "ram": ram, "net": net, "disk": disk, "top": top}


class Ui:
    """Which page is showing, and what a touch means there."""
    HOLD_S, SWIPE_PX = 0.6, 70

    def __init__(self, skin, page="home", order=ORDER):
        self.skin, self.page, self.order = skin, page, tuple(order)
        self.pressed = None
        self.frozen = None
        self.targets = []
        self._down = self._shown = None
        self.message = None             # (text, when it goes away, countdown or 0)

    def say(self, text, until, count=0):
        self.message = text, until, count

    def target(self, name, rect, action):
        self.targets.append((name, rect, action))

    def render(self, snapshot):
        s = self._shown = self.frozen or snapshot
        c, skin = Canvas(), self.skin
        self.targets = []
        if self.page != "idle":
            skin.ground(c, self.page)
        PAGES[self.page](c, skin, s, self)
        if self.page != "idle":
            note = stale_note(s, self.page) or s.alerts.get(self.page, (0, None))[1]
            if note:
                skin.note(c, skin.page_rect(), note, True)
            for page, r in skin.nav_rects().items():
                self.target(page, r, "go")
            skin.draw_nav(c, DETAILS.get(self.page, self.page), self.pressed)
            if not skin.nav and self.page != "home":
                self.target("close", skin.close_rect(), "close")
                skin.draw_close(c, self.pressed == "close")
            if self.frozen:
                x, y = skin.held_at(self.page)
                c.rrect(Rect(x, y, 70, 26), 5, skin.hot)
                c.text(x + 35, y + 13, "HELD", skin.words, 18, "#FFFFFF", "mm")
        message = self.message
        if message:
            text, _, count = message
            size, room = 34, 300 if count else 390
            while size > 16 and c.text_w(text, skin.words, size) > room:
                size -= 2
            c.rect((30, 115, 420, 90), skin.fg)
            c.rect((33, 118, 414, 84), skin.bg)
            c.text(195 if count else WIDTH // 2, 160, text, skin.words, size, skin.fg, "mm")
            if count:
                c.rect((360, 118, 87, 84), skin.fg)
                c.text(403, 160, str(count), skin.words, 72, skin.bg, "mm")
        return c

    # ---- touch, in screen pixels ----

    def _hit(self, x, y):
        for t in reversed(self.targets):
            if t[1].contains(x, y):
                return t
        return None

    def touch(self, kind, x, y, now):
        """Feed down, move, up or tick. Returns True if the picture changed."""
        before = (self.page, self.pressed, self.frozen)
        message = self.message
        gone = bool(message and now >= message[1])
        if gone and self.message is message:
            self.message = None
        if kind == "down":
            hit = self._hit(x, y)
            self._down = (x, y, now, hit)
            self.pressed = hit[0] if hit else None
        elif self._down:
            x0, y0, t0, hit = self._down
            if kind == "move":
                if max(abs(x - x0), abs(y - y0)) > 24:
                    self.pressed = None         # a swipe has started
                    self._down = (x0, y0, float("inf"), hit)
            elif kind == "tick":
                if now - t0 >= self.HOLD_S and self.page != "idle":
                    self._down = self.pressed = None
                    self.frozen = None if self.frozen else self._shown
            elif kind == "up":
                self._down, self.pressed = None, None
                dx, dy = x - x0, y - y0
                if abs(dx) >= self.SWIPE_PX and abs(dx) > 1.5 * abs(dy):
                    self.swipe(1 if dx < 0 else -1)
                elif max(abs(dx), abs(dy)) <= 40:
                    if hit:
                        self.act(hit)
                    elif self.page in DETAILS:
                        self.go("home")
        return gone or before != (self.page, self.pressed, self.frozen)

    def act(self, hit):
        name, _, action = hit
        self.go({"open": name, "go": name}.get(action, "home"))

    def go(self, page):
        self.page, self.frozen = page, None

    def swipe(self, step):
        base = DETAILS.get(self.page, self.page)
        if base in self.order:
            self.go(self.order[(self.order.index(base) + step) % len(self.order)])
