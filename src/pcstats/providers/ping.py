"""How long an answer from the internet takes. Uses the Windows ping call,
which needs no admin rights and starts no program."""
import ctypes
import socket
import struct

from .base import Provider

TIMEOUT_MS = 2000


class Ping(Provider):
    name, interval = "ping", 10.0

    def __init__(self, host="1.1.1.1"):
        self.host, self._handle, self._lost = host, None, 0

    def open(self):
        self._dll = ctypes.WinDLL("iphlpapi")
        self._dll.IcmpCreateFile.restype = ctypes.c_void_p
        self._dll.IcmpCloseHandle.argtypes = [ctypes.c_void_p]
        self._dll.IcmpSendEcho.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint16, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
        self._handle = self._dll.IcmpCreateFile()

    def ask(self):
        """Milliseconds, or None if no answer came."""
        try:
            address, = struct.unpack("=I", socket.inet_aton(socket.gethostbyname(self.host)))
        except OSError:             # no DNS either
            return None
        buf = ctypes.create_string_buffer(256)
        n = self._dll.IcmpSendEcho(self._handle, address, b"pcstats", 7, None, buf, 256, TIMEOUT_MS)
        _, status, ms = struct.unpack_from("<III", buf)
        return float(ms) if n and status == 0 else None

    def read(self):
        ms = self.ask()
        self._lost = 0 if ms is not None else self._lost + 1
        return {"ms": ms, "lost": self._lost}

    def close(self):
        if self._handle:
            self._dll.IcmpCloseHandle(self._handle)
            self._handle = None
