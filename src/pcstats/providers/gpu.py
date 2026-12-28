"""NVIDIA GPU through NVML."""
import pynvml

from .base import Provider


class Gpu(Provider):
    name = "gpu"

    def __init__(self, index=0):
        self.index, self._up = index, False

    def open(self):
        pynvml.nvmlInit()
        self._up = True
        self._h = pynvml.nvmlDeviceGetHandleByIndex(self.index)

    def read(self):
        mem = pynvml.nvmlDeviceGetMemoryInfo(self._h)
        return {"load": float(pynvml.nvmlDeviceGetUtilizationRates(self._h).gpu),
                "temp": float(pynvml.nvmlDeviceGetTemperature(
                    self._h, pynvml.NVML_TEMPERATURE_GPU)),
                "mem_used": mem.used, "mem_total": mem.total}

    def close(self):
        if self._up:
            self._up = False
            pynvml.nvmlShutdown()
