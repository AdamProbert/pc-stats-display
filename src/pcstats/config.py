"""Settings from config.toml. Every key has a default, unknown keys are errors
so a typo doesn't go unnoticed."""
import tomllib
from dataclasses import dataclass, field, fields

from .ui.pages import ORDER
from .ui.skins import SKINS


@dataclass
class Config:
    skin: str = "handheld-dark"
    pages: list = field(default_factory=lambda: list(ORDER))
    refresh_s: float = 1.0          # how often the numbers on screen change
    port: str = "auto"              # COMx, or auto to find the display by USB ID
    rotation: int = 0               # 0 or 180
    flip: bool = False              # the panel draws from the bottom up
    p_threads: int = 16             # threads that belong to P-cores
    network_adapter: str = "auto"
    drives: list = field(default_factory=lambda: ["C:"])
    gpu_index: int = 0
    intervals: dict = field(default_factory=dict)   # provider name -> seconds

    def __post_init__(self):
        if self.skin not in SKINS:
            raise ValueError("skin must be one of " + ", ".join(SKINS))
        if self.rotation not in (0, 180):
            raise ValueError("rotation must be 0 or 180")
        if not isinstance(self.flip, bool):
            raise ValueError("flip must be true or false")
        bad = [p for p in self.pages if p not in ORDER]
        if bad or not self.pages:
            raise ValueError("pages must be some of " + ", ".join(ORDER))
        if not 0.2 <= self.refresh_s <= 60:
            raise ValueError("refresh_s must be between 0.2 and 60")
        if any(not isinstance(v, (int, float)) or v < 0.2 for v in self.intervals.values()):
            raise ValueError("intervals must be at least 0.2 seconds")


def load(path):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    unknown = set(data) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError("unknown setting: " + ", ".join(sorted(unknown)))
    return Config(**data)
