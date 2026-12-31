"""Settings from config.toml. Every key has a default, unknown keys are errors
so a typo doesn't go unnoticed."""
import tomllib
from dataclasses import dataclass, field, fields

from .actions import NAMES
from .ui.pages import ORDER
from .ui.skins import SKINS


@dataclass
class Config:
    skin: str = "blueprint-green"
    pages: list = field(default_factory=lambda: list(ORDER))
    refresh_s: float = 10.0         # how often the numbers on screen change
    busy_refresh_s: float = 2.0     # and while one is above normal, or its page is open
    normal_usage: float = 70        # %
    normal_temp: float = 85         # °C
    port: str = "auto"              # COMx, or auto to find the display by USB ID
    rotation: int = 0               # 0 or 180
    p_threads: int = 16             # threads that belong to P-cores
    network_adapter: str = "auto"
    ping_host: str = "1.1.1.1"      # empty turns it off
    drives: list = field(default_factory=lambda: ["C:"])
    gpu_index: int = 0
    claude_usage: bool = False      # uses the Claude Code login on this PC
    monitors: dict = field(default_factory=dict)    # name -> the Mac's input
    split: str = ""                 # the monitor the Mac gets when they have one each
    buttons: dict = field(default_factory=dict)     # "1" to "3" -> [short press, long press]
    intervals: dict = field(default_factory=dict)   # provider name -> seconds

    def __post_init__(self):
        if self.skin not in SKINS:
            raise ValueError("skin must be one of " + ", ".join(SKINS))
        if self.rotation not in (0, 180):
            raise ValueError("rotation must be 0 or 180")
        bad = [p for p in self.pages if p not in ORDER]
        if bad or not self.pages:
            raise ValueError("pages must be some of " + ", ".join(ORDER))
        if not 0.2 <= self.refresh_s <= 60:
            raise ValueError("refresh_s must be between 0.2 and 60")
        if not 0.2 <= self.busy_refresh_s <= 60:
            raise ValueError("busy_refresh_s must be between 0.2 and 60")
        if any(not isinstance(v, (int, float)) or v < 0.2 for v in self.intervals.values()):
            raise ValueError("intervals must be at least 0.2 seconds")
        if any(v not in ("hdmi1", "hdmi2") for v in self.monitors.values()):
            raise ValueError("monitors must be on hdmi1 or hdmi2")
        if self.split and self.split not in self.monitors:
            raise ValueError("split must be one of the monitors")
        for key, names in self.buttons.items():
            if key not in ("1", "2", "3") or not isinstance(names, list) or len(names) > 2:
                raise ValueError("buttons are 1 to 3, each with a short and a long press")
            if any(n and n not in NAMES for n in names):
                raise ValueError("a button can do " + ", ".join(NAMES))


def load(path):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    unknown = set(data) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError("unknown setting: " + ", ".join(sorted(unknown)))
    return Config(**data)
