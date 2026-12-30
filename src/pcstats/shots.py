"""Renders pages through the simulator to PNG and prints the send times.

    python -m pcstats.shots docs/ui
"""
import sys
from pathlib import Path

from PIL import Image

from .mel007 import host
from .sample import sample
from .transport import Display, TimedSim
from .ui.canvas import rgb565_to_image
from .ui.pages import PAGES, Ui
from .ui.skins import SKINS


def panel(skin, page, snap):
    """(picture as the panel shows it, bytes, estimated seconds)"""
    sim = TimedSim(realtime=False)
    display = Display(host.Mel007(None, ser=sim))
    before = sim.busy_s
    sent = display.show(Ui(SKINS[skin], page).render(snap).rgb565())
    return rgb565_to_image(sim.fb), sent, sim.busy_s - before


def sheet(images, cols, scale=1, gap=16, bg="#808080"):
    w, h = images[0].width * scale, images[0].height * scale
    rows = -(-len(images) // cols)
    out = Image.new("RGB", (cols * (w + gap) + gap, rows * (h + gap) + gap), bg)
    for i, im in enumerate(images):
        out.paste(im.resize((w, h), Image.Resampling.NEAREST),
                  (gap + i % cols * (w + gap), gap + i // cols * (h + gap)))
    return out


OPTIONS = (("option-a-handheld", ("handheld-dark", "handheld-light")),
           ("option-b-comic", ("comic-ink", "comic-paper")),
           ("option-c-blueprint", ("blueprint",)),
           ("option-d-blueprint-green", ("blueprint-green",)))


def option_sheet(skins):
    """The main page at 3x, then every page at 1x, then the hot state."""
    big = sheet([panel(skins[0], "home", sample())[0]], 1, 3)
    small = [panel(k, p, sample())[0] for k in skins
             for p in ("home", "gpu", "cpu", "net", "claude", "clock")]
    small += [panel(k, p, sample("hot"))[0] for k in skins for p in ("home", "gpu")]
    small.append(panel(skins[0], "idle", sample())[0])
    grid = sheet(small, 3)
    out = Image.new("RGB", (max(big.width, grid.width), big.height + grid.height), "#808080")
    out.paste(big, (0, 0))
    out.paste(grid, (0, big.height))
    return out


def main(out="docs/ui"):
    out = Path(out)
    print("%-15s %-7s %7s %8s" % ("skin", "page", "bytes", "time"))
    for skin in SKINS:
        (out / skin).mkdir(parents=True, exist_ok=True)
        for page in PAGES:
            im, sent, t = panel(skin, page, sample())
            im.save(out / skin / (page + ".png"))
            print("%-15s %-7s %7d %5.0f ms" % (skin, page, sent, t * 1000))
    for name, skins in OPTIONS:
        option_sheet(skins).save(out / (name + ".png"))
    sheet([panel(k, "home", sample())[0] for k in SKINS], 3).save(out / "options-1x.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
