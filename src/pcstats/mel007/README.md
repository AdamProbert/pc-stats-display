These 3 files are copied without changes from
[anycubic-i3-mega-tft-open-firmware](https://github.com/Hohlmann13/anycubic-i3-mega-tft-open-firmware)
at commit `b155d71e46cda66d08fbc71228433f59b253e9f7` (v0.4.1). They're GPL-3.0, the licence is in the root of this repo.

| File | Upstream path |
|---|---|
| `mel007_host.py` | `tools/mel007_host.py` |
| `mel007_sim.py` | `tools/mel007_sim.py` |
| `mel007_screen.py` | `pi/mel007_screen.py` |

`vendor/` isn't in git, so without these copies a fresh clone wouldn't run. Don't edit them here. A test compares them with `vendor/` when that folder exists.
