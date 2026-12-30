import threading
import time

import numpy as np
import pytest

from pcstats.app import App
from pcstats.config import Config, load
from pcstats.mel007 import host, screen
from pcstats.preview import raw_touch
from pcstats.sample import sample
from pcstats.transport import Display, TimedSim
from pcstats.store import Snapshot
from pcstats.ui.canvas import Canvas, Rect
from pcstats.ui.pages import ORDER, PAGES, Ui
from pcstats.ui.skins import SKINS


def ui_for(skin="handheld-dark", page="home"):
    ui = Ui(SKINS[skin], page)
    ui.render(sample())
    return ui


def centre(ui, name):
    r = next(t[1] for t in ui.targets if t[0] == name)
    return r.cx, r.cy


def tap(ui, x, y):
    ui.touch("down", x, y, 0.0)
    ui.touch("up", x, y, 0.1)
    ui.render(sample())


@pytest.mark.parametrize("skin", SKINS)
def test_touch_targets_are_big_enough(skin):
    for page in ("home", "gpu", "cpu"):
        ui = ui_for(skin, page)
        assert ui.targets
        for name, r, _ in ui.targets:
            assert min(r.w, r.h) >= 60, name


@pytest.mark.parametrize("skin", SKINS)
def test_tiles_open_and_there_is_a_way_back(skin):
    for tile in ("cpu", "ram", "net", "disk"):
        ui = ui_for(skin)
        tap(ui, *centre(ui, tile))
        assert ui.page == tile
        tap(ui, *centre(ui, "home" if ui.skin.nav else "close"))
        assert ui.page == "home"


def test_handheld_main_page_shows_the_gpu_and_opens_it():
    ui = ui_for()
    assert "gpu" in SKINS["handheld-dark"].home_tiles()
    r = next(t[1] for t in ui.targets if t[0] == "gpu" and t[2] == "open")
    tap(ui, r.cx, r.cy)
    assert ui.page == "gpu"


def test_green_dashboard_opens_everything_and_a_tap_anywhere_goes_back():
    skin = "blueprint-green"
    ui = ui_for(skin)
    names = [t[0] for t in ui.targets]
    assert sorted(names) == sorted(["cpu", "gpu", "ram", "net", "disk", "claude", "clock"])
    for name in names:
        for x, y in ((3, 3), (240, 160), (476, 316)):
            ui = ui_for(skin)
            tap(ui, *centre(ui, name))
            assert ui.page == name
            tap(ui, x, y)
            assert ui.page == "home"


def test_green_tiles_fill_the_screen_without_overlapping():
    rects = list(SKINS["blueprint-green"].home_tiles().values())
    for i, a in enumerate(rects):
        assert a.x >= 0 and a.y >= 0 and a.r <= 480 and a.b <= 320
        for b in rects[i + 1:]:
            assert a.r <= b.x or b.r <= a.x or a.b <= b.y or b.b <= a.y


@pytest.mark.parametrize("skin", SKINS)
@pytest.mark.parametrize("page", PAGES)
def test_pages_draw_without_any_readings(skin, page):
    Ui(SKINS[skin], page).render(Snapshot({}, {}))


@pytest.mark.parametrize("skin", ["handheld-dark", "blueprint-green"])
def test_held_badge_covers_no_reading(skin):
    """It goes in the title row, above where any number starts."""
    for page in ORDER:
        ui = ui_for(skin, page)
        before = np.asarray(ui.render(sample()).img)
        ui.frozen = sample()
        ys, xs = np.nonzero((np.asarray(ui.render(sample()).img) != before).any(axis=2))
        x, y = ui.skin.held_at(page)
        assert ys.size and ys.max() < y + 26 and xs.min() >= x
        if page != "clock":
            assert ys.max() < 40


def test_history_reaches_both_edges():
    c, r = Canvas(), Rect(10, 10, 183, 40)
    SKINS["handheld-dark"].history(c, r, [100] * 120, "#ffffff", n=40)
    lit = np.nonzero(np.asarray(c.img)[r.y + 5].any(axis=1))[0]
    assert lit.min() == r.x and r.r - 2 <= lit.max() < r.r


def test_swipe_goes_round_all_pages():
    ui, seen = ui_for("comic-ink"), []
    for _ in ORDER:
        ui.touch("down", 400, 100, 0)
        ui.touch("move", 200, 105, 0.1)
        ui.touch("up", 200, 105, 0.2)
        seen.append(ui.page)
    assert seen == [*ORDER[1:], ORDER[0]]


def test_hold_freezes_and_releases():
    ui = ui_for()
    for expected in (True, False):
        ui.touch("down", 300, 80, 0.0)
        assert not ui.touch("tick", 0, 0, 0.3)
        assert ui.touch("tick", 0, 0, 0.7)
        ui.touch("up", 300, 80, 0.8)
        assert bool(ui.frozen) is expected and ui.page == "home"


def test_slow_swipe_is_not_a_hold():
    ui = ui_for()
    ui.touch("down", 400, 100, 0)
    ui.touch("move", 300, 100, 0.5)
    ui.touch("tick", 0, 0, 1.0)
    ui.touch("up", 200, 100, 1.2)
    assert ui.page == "gpu" and not ui.frozen


@pytest.mark.parametrize("rotation", [0, 180])
def test_whole_path_from_raw_touch_to_page(rotation):
    """Raw touch readings in, new page on the simulated panel out."""
    ui = Ui(SKINS["handheld-dark"])
    finger = [(False, 0, 0)]
    sim = TimedSim(realtime=False, touch_script=lambda: finger[0])
    app = App(lambda: Display(host.Mel007(None, ser=sim), rotation), ui, sample, 60)
    t = threading.Thread(target=app.run, daemon=True)
    t.start()

    def wait(cond):
        end = time.monotonic() + 3
        while not cond():
            assert time.monotonic() < end
            time.sleep(0.01)

    wait(lambda: ui.targets and sim.fb.any())
    before = sim.fb.copy()
    x, y = screen.rotate_point(rotation, *centre(ui, "gpu"))
    finger[0] = (True, *raw_touch(app.calibration, x, y))
    wait(lambda: ui.pressed == "gpu")
    finger[0] = (False, 0, 0)
    wait(lambda: ui.page == "gpu" and not np.array_equal(before, sim.fb))
    app.stop()
    t.join(2)
    assert not t.is_alive()


def test_app_reconnects_after_an_error():
    sims = []

    def connect():
        sim = TimedSim(realtime=False)
        sims.append(sim)
        if len(sims) == 1:
            sim.touch_script = lambda: (_ for _ in ()).throw(OSError("unplugged"))
        return Display(host.Mel007(None, ser=sim))

    app = App(connect, Ui(SKINS["blueprint"]), sample, 0.2)
    app.RETRY_S = 0.01
    t = threading.Thread(target=app.run, daemon=True)
    t.start()
    end = time.monotonic() + 3
    while len(sims) < 2 or not sims[1].fb.any():
        assert time.monotonic() < end
        time.sleep(0.01)
    app.stop()
    t.join(2)
    assert not sims[0].is_open


def test_config(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('skin = "comic-ink"\nrotation = 180\n[intervals]\ncpu = 2.0\n')
    cfg = load(f)
    assert (cfg.skin, cfg.rotation, cfg.intervals["cpu"]) == ("comic-ink", 180, 2.0)
    for bad in ('skinn = "x"', "rotation = 90", 'skin = "neon"', "pages = []", "refresh_s = 0"):
        f.write_text(bad)
        with pytest.raises(ValueError):
            load(f)


def test_repo_config_is_valid():
    from pcstats.__main__ import DEFAULT_CONFIG
    assert load(DEFAULT_CONFIG).skin in SKINS
    assert Config().pages == list(ORDER)
