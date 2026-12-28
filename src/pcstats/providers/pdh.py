"""A small reader for Windows performance counters.

Used for disk speed. psutil opens every physical drive for that, which would
include the display while it still has its stock firmware and is a USB drive.
Counters are only asked for the drives we name.
"""
import ctypes
from ctypes import wintypes

PDH_FMT_DOUBLE = 0x00000200


class _Value(ctypes.Structure):
    _fields_ = [("status", wintypes.DWORD), ("value", ctypes.c_double)]


class Counters:
    def __init__(self, paths):
        """paths: name -> English counter path."""
        self._pdh = ctypes.WinDLL("pdh")
        self._pdh.PdhAddEnglishCounterW.argtypes = [
            ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(ctypes.c_void_p)]
        self._pdh.PdhCollectQueryData.argtypes = [ctypes.c_void_p]
        self._pdh.PdhCloseQuery.argtypes = [ctypes.c_void_p]
        self._pdh.PdhGetFormattedCounterValue.argtypes = [
            ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(_Value)]
        self._query = ctypes.c_void_p()
        self._check(self._pdh.PdhOpenQueryW(None, 0, ctypes.byref(self._query)))
        self._counters = {}
        try:
            for name, path in paths.items():
                h = ctypes.c_void_p()
                self._check(self._pdh.PdhAddEnglishCounterW(self._query, path, 0, ctypes.byref(h)))
                self._counters[name] = h
            self._check(self._pdh.PdhCollectQueryData(self._query))
        except OSError:
            self.close()
            raise

    @staticmethod
    def _check(status):
        if status:
            raise OSError("PDH error 0x%08x" % (status & 0xFFFFFFFF))

    def read(self):
        """Averages since the last call."""
        self._check(self._pdh.PdhCollectQueryData(self._query))
        out = {}
        for name, h in self._counters.items():
            v = _Value()
            status = self._pdh.PdhGetFormattedCounterValue(h, PDH_FMT_DOUBLE, None, ctypes.byref(v))
            out[name] = 0.0 if status else v.value
        return out

    def close(self):
        if self._query:
            self._pdh.PdhCloseQuery(self._query)
            self._query = ctypes.c_void_p()
