from .base import Provider, ProviderThread
from .gpu import Gpu
from .system import Cpu, Disk, Net, Ram

__all__ = ["Provider", "ProviderThread", "from_config"]


def from_config(cfg):
    """All providers, set up from a Config. Add new ones here."""
    providers = [Cpu(), Ram(), Net(cfg.network_adapter), Disk(cfg.drives), Gpu(cfg.gpu_index)]
    for p in providers:
        p.interval = cfg.intervals.get(p.name, p.interval)
    return providers
