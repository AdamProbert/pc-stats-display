"""Opens the real display. It's found by USB ID and has to answer a ping."""
import serial
from serial.tools import list_ports

from .mel007 import host
from .transport import Display

# 1209:0001 is a shared test ID, the author has asked for 1209:7007.
USB_IDS = {(0x1209, 0x0001), (0x1209, 0x7007)}


def find_ports():
    return [p.device for p in list_ports.comports() if (p.vid, p.pid) in USB_IDS]


def open_display(port="auto", rotation=0, flip=False):
    candidates = find_ports() if port == "auto" else [port]
    error = host.Mel007Error("no display found on USB")
    for device in candidates:
        ser = serial.Serial()
        ser.port, ser.baudrate, ser.timeout, ser.write_timeout = device, 1_000_000, 3.0, 3.0
        ser.dtr = ser.rts = False
        try:
            ser.open()
            ser.reset_input_buffer()
            return Display(host.Mel007(None, ser=ser), rotation, flip)
        except (host.Mel007Error, serial.SerialException, OSError) as e:
            error = e
            ser.close()
    raise error
