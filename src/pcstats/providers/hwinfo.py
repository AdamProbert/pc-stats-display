"""CPU temperature, from HWiNFO.

Windows has no real CPU temperature for normal programs, reading the sensor
takes a kernel driver. HWiNFO has one, and with "Enable reporting to Gadget" on
it writes the values we pick to the registry. That needs no admin rights here.
"""
import winreg

import psutil

from .base import Provider

KEY = r"SOFTWARE\HWiNFO64\VSB"
HIVES = (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)


def reported():
    """What HWiNFO reports, as label -> (text with the unit, raw number)."""
    out = {}
    for hive in HIVES:
        try:
            with winreg.OpenKey(hive, KEY) as key:
                values = {}
                for i in range(winreg.QueryInfoKey(key)[1]):
                    name, value, _ = winreg.EnumValue(key, i)
                    values[name] = str(value)
        except FileNotFoundError:
            continue
        for name, label in values.items():
            n = name[5:]
            if name.startswith("Label") and "ValueRaw" + n in values:
                out.setdefault(label, (values.get("Value" + n, ""), values["ValueRaw" + n]))
    return out


def cpu_temp(values):
    """CPU Package in °C. Other labels can share the name (power is in W)."""
    for label, (text, raw) in values.items():
        if label.strip().lower() == "cpu package" and text.strip().endswith("C"):
            return float(raw.replace(",", "."))
    raise LookupError("HWiNFO isn't reporting CPU Package temperature")


def hwinfo_pid():
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "hwinfo64.exe":
            return p.pid
    raise LookupError("HWiNFO isn't running")


class CpuTemp(Provider):
    name, interval = "cpu_temp", 2.0

    def open(self):
        self._pid = hwinfo_pid()

    def read(self):
        # the registry keeps the last values after HWiNFO closes
        if not psutil.pid_exists(self._pid):
            raise LookupError("HWiNFO was closed")
        return {"temp": cpu_temp(reported())}
