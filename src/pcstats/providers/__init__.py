from .base import Provider, ProviderThread
from .claude import Claude
from .gpu import Gpu
from .hwinfo import CpuTemp
from .system import Cpu, Disk, Net, Ram

__all__ = ["Provider", "ProviderThread", "from_config"]


def from_config(cfg):
    """All providers, set up from a Config. Add new ones here."""
    providers = [Cpu(), Ram(), Net(cfg.network_adapter), Disk(cfg.drives), Gpu(cfg.gpu_index),
                 CpuTemp()]
    if cfg.claude_usage:
        providers.append(Claude())
    for p in providers:
        p.interval = cfg.intervals.get(p.name, p.interval)
    return providers
