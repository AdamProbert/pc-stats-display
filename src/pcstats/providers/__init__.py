from pathlib import Path

from .base import Provider, ProviderThread
from .claude import Claude
from .gpu import Gpu
from .hwinfo import CpuTemp
from .ping import Ping
from .programs import Programs
from .system import Cpu, Disk, Net, Ram, Today

TODAY = Path(__file__).resolve().parents[3] / "logs" / "net-today.json"

__all__ = ["Provider", "ProviderThread", "from_config"]


def from_config(cfg):
    """All providers, set up from a Config. Add new ones here."""
    providers = [Cpu(), Ram(), Net(cfg.network_adapter, today=Today(TODAY)), Disk(cfg.drives), Gpu(cfg.gpu_index),
                 CpuTemp(), Programs()]
    if cfg.ping_host:
        providers.append(Ping(cfg.ping_host))
    if cfg.claude_usage:
        providers.append(Claude())
    for p in providers:
        p.interval = cfg.intervals.get(p.name, p.interval)
    return providers
