"""Switches the monitors between this PC and the Mac over the video cable
(DDC/CI). Slow and sometimes deaf for a moment, so never call it from the
display loop."""
import ctypes as ct
import logging
import time
import winreg
from ctypes import wintypes as wt

log = logging.getLogger(__name__)

INPUTS = {"dp": 0x0F, "hdmi1": 0x11, "hdmi2": 0x12}
WINDOWS = INPUTS["dp"]
VCP_INPUT = 0x60


class _Physical(ct.Structure):
    _fields_ = [("handle", wt.HANDLE), ("text", wt.WCHAR * 128)]


class _Info(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("monitor", wt.RECT), ("work", wt.RECT),
                ("flags", wt.DWORD), ("device", wt.WCHAR * 32)]


class _Device(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("name", wt.WCHAR * 32), ("text", wt.WCHAR * 128),
                ("flags", wt.DWORD), ("id", wt.WCHAR * 128), ("key", wt.WCHAR * 128)]


class _LastInput(ct.Structure):
    _fields_ = [("size", wt.UINT), ("ms", wt.DWORD)]


_EnumProc = ct.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ct.POINTER(wt.RECT), wt.LPARAM)
_user, _dxva = ct.WinDLL("user32"), ct.WinDLL("dxva2")
_user.EnumDisplayMonitors.argtypes = [wt.HDC, ct.c_void_p, _EnumProc, wt.LPARAM]
_user.GetMonitorInfoW.argtypes = [wt.HMONITOR, ct.POINTER(_Info)]
_user.EnumDisplayDevicesW.argtypes = [wt.LPCWSTR, wt.DWORD, ct.POINTER(_Device), wt.DWORD]
_user.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_user.GetLastInputInfo.argtypes = [ct.POINTER(_LastInput)]
_dxva.GetPhysicalMonitorsFromHMONITOR.argtypes = [wt.HMONITOR, wt.DWORD, ct.POINTER(_Physical)]
_dxva.GetVCPFeatureAndVCPFeatureReply.argtypes = [wt.HANDLE, wt.BYTE, ct.c_void_p,
                                                  ct.POINTER(wt.DWORD), ct.POINTER(wt.DWORD)]
_dxva.SetVCPFeature.argtypes = [wt.HANDLE, wt.BYTE, wt.DWORD]
_dxva.DestroyPhysicalMonitor.argtypes = [wt.HANDLE]


def edid_name(edid):
    """The model name inside an EDID, or an empty string."""
    for at in range(54, 126, 18):
        if edid[at:at + 5] == b"\0\0\0\xfc\0":
            return edid[at + 5:at + 18].split(b"\n")[0].decode("ascii", "replace").strip()
    return ""


def _name(device):
    """The model of the monitor on \\\\.\\DISPLAYn, from what Windows remembers.
    Asking the monitor itself may not work while it shows another input."""
    d = _Device(size=ct.sizeof(_Device))
    if not _user.EnumDisplayDevicesW(device, 0, ct.byref(d), 1):
        return ""
    try:
        _, kind, instance, _ = d.id.split("#")      # \\?\DISPLAY#AUS1234#5&...#{guid}
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\DISPLAY"
                            r"\%s\%s\Device Parameters" % (kind, instance)) as key:
            return edid_name(winreg.QueryValueEx(key, "EDID")[0])
    except (ValueError, OSError):
        return ""


class Monitor:
    TRIES, PAUSE_S = 4, 0.15

    def __init__(self, name, handle):
        self.name, self._handle = name, handle

    def input(self):
        """The input it shows, None if it doesn't answer."""
        now, top = wt.DWORD(), wt.DWORD()
        for _ in range(self.TRIES):
            if _dxva.GetVCPFeatureAndVCPFeatureReply(self._handle, VCP_INPUT, None,
                                                     ct.byref(now), ct.byref(top)):
                return now.value & 0xFF
            time.sleep(self.PAUSE_S)
        return None

    def send(self, value):
        return bool(_dxva.SetVCPFeature(self._handle, VCP_INPUT, value))

    def close(self):
        _dxva.DestroyPhysicalMonitor(self._handle)


def connected():
    """The monitors Windows has now. Close them afterwards."""
    handles, out = [], []
    _user.EnumDisplayMonitors(None, None, _EnumProc(lambda h, *_: handles.append(h) or True), 0)
    for h in handles:
        info, physical = _Info(size=ct.sizeof(_Info)), _Physical()
        if (_user.GetMonitorInfoW(h, ct.byref(info))
                and _dxva.GetPhysicalMonitorsFromHMONITOR(h, 1, ct.byref(physical))):
            out.append(Monitor(_name(info.device), physical.handle))
    return out


class Switch:
    """mac: monitor name (or part of it) -> the input the Mac is on.
    split: the one that goes to the Mac when they each get one."""
    TRIES, SETTLE_S = 3, 1.0

    def __init__(self, mac, split="", find=connected, sleep=time.sleep):
        self.mac, self.split_name, self._find, self._sleep = mac, split, find, sleep

    def _run(self, plan):
        """plan(monitors) returns (what it's called, {name: input})."""
        found = self._find()
        try:
            mine = {name: m for name in self.mac for m in found if name.lower() in m.name.lower()}
            missing = [n for n in self.mac if n not in mine]
            if missing:
                log.warning("monitors not found: %s", ", ".join(missing))
            if not mine:
                return "No monitors found"
            title, wanted = plan(mine)
            left = {n: v for n, v in wanted.items() if n in mine}
            for _ in range(self.TRIES):
                for name, value in left.items():
                    mine[name].send(value)
                self._sleep(self.SETTLE_S)
                left = {n: v for n, v in left.items() if not self._there(mine[n].input(), v)}
                if not left:
                    break
            log.info("%s%s", title, ", but not " + ", ".join(left) if left else "")
            return "%s didn't switch" % ", ".join(left) if left else title
        finally:
            for m in found:
                m.close()

    @staticmethod
    def _there(now, wanted):
        """Without a signal a monitor may go looking on its other HDMI input,
        so for the Mac anything but DisplayPort counts."""
        return now == WINDOWS if wanted == WINDOWS else now not in (None, WINDOWS)

    def toggle(self):
        """Brings them all back if any is away or doesn't answer, else sends
        them all to the Mac."""
        def plan(mine):
            if all(m.input() == WINDOWS for m in mine.values()):
                return "Monitors to Mac", dict(self.mac)
            return "Monitors to Windows", dict.fromkeys(self.mac, WINDOWS)
        return self._run(plan)

    def split(self):
        def plan(_):
            return "One monitor each", {n: v if n == self.split_name else WINDOWS
                                        for n, v in self.mac.items()}
        return self._run(plan)


def _last_input():
    """When the mouse or keyboard was last used, in ms since Windows started."""
    info = _LastInput(size=ct.sizeof(_LastInput))
    _user.GetLastInputInfo(ct.byref(info))
    return info.ms


def _standby():
    broadcast, syscommand, monitorpower, off = 0xFFFF, 0x0112, 0xF170, 2
    _user.PostMessageW(broadcast, syscommand, monitorpower, off)


def _nudge():
    """Moves the mouse one pixel and back, which wakes the monitors."""
    for dx in (1, -1):
        _user.mouse_event(1, dx, 0, 0, 0)


class Power:
    """Puts the monitors in standby and wakes them. The PC stays on."""

    def __init__(self, off=_standby, wake=_nudge, last_input=_last_input):
        self._off, self._wake, self._last_input = off, wake, last_input
        self._since = None      # the last input when we turned them off

    def toggle(self):
        """Any input since then has woken them already, so turn them off again."""
        now = self._last_input()
        if self._since == now:
            self._since = None
            self._wake()
            return "Monitors on"
        self._since = now
        self._off()
        return "Monitors off"
