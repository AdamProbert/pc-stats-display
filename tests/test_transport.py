from pathlib import Path

import numpy as np
import pytest

from pcstats.mel007 import host, screen
from pcstats.sample import sample
from pcstats.transport import Display, TimedSim, estimate_s
from pcstats.ui.canvas import HEIGHT, WIDTH
from pcstats.ui.pages import PAGES, Ui
from pcstats.ui.skins import SKINS

ROOT = Path(__file__).parents[1]


def make(rotation=0, **kw):
    sim = TimedSim(realtime=False, **kw)
    return sim, Display(host.Mel007(None, ser=sim), rotation)


def test_copies_match_upstream():
    vendor = ROOT / "vendor" / "anycubic-i3-mega-tft-open-firmware"
    if not vendor.exists():
        pytest.skip("vendor/ is not in git")
    ours = ROOT / "src" / "pcstats" / "mel007"
    for name in ("tools/mel007_host.py", "tools/mel007_sim.py", "pi/mel007_screen.py"):
        # as text, since git may change the line endings
        assert (vendor / name).read_text("utf8") == (ours / Path(name).name).read_text("utf8"), name


@pytest.mark.parametrize("kind", ["flat", "few colours", "many colours", "noise"])
def test_encoder_round_trip(kind):
    rng = np.random.default_rng(1)
    top = {"flat": 1, "few colours": 9, "many colours": 400, "noise": 65536}[kind]
    frame = rng.integers(0, top, (HEIGHT, WIDTH), dtype=np.uint16)
    sim, display = make()
    display.show(frame)
    assert np.array_equal(sim.fb, frame)
    assert host.CMD_BLIT_RLE not in sim.frames      # the ping found BLIT_PAL


def test_long_runs_round_trip():
    """Runs around the limits of the repeat codes."""
    flat = np.concatenate([np.full(n, i + 1, np.uint16) for i, n in
                           enumerate((1, 2, 64, 65, 66, 8192, 8193, 8194, 20000))])
    decoded = TimedSim._pal_decode(screen.pal_encode(flat))
    assert np.array_equal(decoded, flat)


def test_nothing_changed_sends_nothing():
    sim, display = make()
    frame = np.zeros((HEIGHT, WIDTH), np.uint16)
    display.show(frame)
    before = sim.rx_bytes
    assert display.show(frame.copy()) == 0
    assert sim.rx_bytes == before


def test_dirty_areas_cover_every_change():
    rng = np.random.default_rng(2)
    for _ in range(50):
        old = np.zeros((HEIGHT, WIDTH), np.uint16)
        new = old.copy()
        for _ in range(rng.integers(1, 6)):
            x, y = rng.integers(0, WIDTH), rng.integers(0, HEIGHT)
            new[y:y + rng.integers(1, 60), x:x + rng.integers(1, 60)] = rng.integers(1, 65536)
        covered = np.zeros_like(old, bool)
        for x, y, w, h in screen.dirty_rects(old, new):
            covered[y:y + h, x:x + w] = True
        assert covered[old != new].all()


def test_small_change_is_a_small_send():
    _, display = make()
    frame = np.zeros((HEIGHT, WIDTH), np.uint16)
    display.show(frame)
    frame = frame.copy()
    frame[100:130, 200:300] = 0xFFFF
    assert display.show(frame) < 200


def test_repaints_everything_after_a_failed_send():
    sim, display = make()
    display.show(np.zeros((HEIGHT, WIDTH), np.uint16))
    new = np.full((HEIGHT, WIDTH), 7, np.uint16)
    real, sim.write = sim.write, lambda data: (_ for _ in ()).throw(OSError("unplugged"))
    with pytest.raises(OSError):
        display.show(new)
    sim.write = real
    sim.fb[:] = 123             # whatever the panel shows after power-on
    display.show(new)
    assert np.array_equal(sim.fb, new)


def test_rotation_turns_picture_and_touch():
    sim, display = make(180)
    frame = np.zeros((HEIGHT, WIDTH), np.uint16)
    frame[10, 20] = 0xF800
    display.show(frame)
    y, x = map(int, np.argwhere(sim.fb == 0xF800)[0])
    assert (x, y) == (WIDTH - 21, HEIGHT - 11)
    assert display.to_screen(x, y) == (20, 10)


@pytest.mark.parametrize("flip, value", [(False, 0x28), (True, 0x68)])
def test_panel_orientation_is_sent_on_connect(flip, value):
    sim = TimedSim(realtime=False)
    sent, real = [], sim.write
    sim.write = lambda data: (sent.append(bytes(data)), real(data))[1]
    Display(host.Mel007(None, ser=sim), flip=flip)
    raw = [d for d in sent if d[1] == host.CMD_RAW]
    assert len(raw) == 1 and raw[0][4:6] == bytes([0x36, value])


def test_bootloader_is_not_taken_for_the_firmware():
    sim = TimedSim(realtime=False)
    sim.bootloader = True
    with pytest.raises(host.Mel007Error):
        Display(host.Mel007(None, ser=sim))


def test_delay_model_matches_upstream_measurements():
    noise = 4 * estimate_s(host.CMD_BLIT, 480 * 320 * 2 // 4, 480 * 80)
    assert noise == pytest.approx(1.78, rel=0.05)
    assert estimate_s(host.CMD_BLIT, 57600, 240 * 120) == pytest.approx(0.334, rel=0.05)
    assert estimate_s(host.CMD_FILL, 10, 480 * 320) == pytest.approx(0.043, rel=0.05)


@pytest.mark.parametrize("skin", SKINS)
def test_send_time_of_every_page(skin):
    """A design that gets too heavy fails here."""
    for page in PAGES:
        for kind in ("normal", "hot"):
            sim, display = make()
            start = sim.busy_s
            display.show(Ui(SKINS[skin], page).render(sample(kind)).rgb565())
            assert sim.busy_s - start < 0.30, page
