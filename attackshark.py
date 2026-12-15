"""Attack Shark mice on the 2.4 GHz receiver (USB 1D57:FA60). Listens only, sends nothing.

The receiver reports on its own: 03 <model> 40 <status> <level>.
The frame layout comes from these open-source projects; no code was copied:
  https://github.com/incconutwo/mouse-battery-tray (MIT)
  https://github.com/jlucaso1/attack-shark-r1 (MIT or Apache-2.0)
  https://github.com/Kxinha/Attack-Shark-Battery-KDE (MIT)
They disagree on some details, and none of this has been tried on real hardware by this project.
"""
import ctypes as C
import time

import hid
import mouse

RECEIVER = "vid_1d57&pid_fa60&mi_02"
WAIT_SECONDS = 6      # how long one check listens
KEEP_SECONDS = 600    # how long a level stays valid between reports
CHARGING = (0x02, 0x03, 0x80)

_last = None          # (time, percent, charging, model)
_full_scale = False   # set once a level above 10 shows the mouse counts in percent


def parse(report):
    """Returns (level, charging, model) from an input report, or None if it is not a battery one."""
    if len(report) < 5 or report[0] != 0x03 or report[2] != 0x40 or report[4] > 100:
        return None
    return report[4], report[3] in CHARGING, report[1]


def to_percent(level):
    """Some firmware counts 0-10 and some 0-100."""
    global _full_scale
    _full_scale = _full_scale or level > 10
    return level if _full_scale else level * 10


def _receivers():
    for path in hid.paths():
        if RECEIVER in path.lower():
            caps = hid.caps(path)
            if caps and caps.in_len >= 5 and (caps.page == 0x000A or caps.page >= 0xFF00):
                yield path, caps.in_len


def _listen(path, size):
    handle = mouse.k32.CreateFileW(path, 0x80000000, 3, None, 3, 0x40000000, None)
    if handle in (None, C.c_void_p(-1).value):
        return None
    try:
        end = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < end:
            report = C.create_string_buffer(size)
            left = max(int((end - time.monotonic()) * 1000), 1)
            if not mouse._transfer(mouse.k32.ReadFile, handle, report, left, size):
                return None
            result = parse(report.raw)
            if result:
                return result
    finally:
        mouse.k32.CloseHandle(handle)
    return None


def read_battery():
    """Returns (percent, charging, name), or None."""
    global _last
    for path, size in _receivers():
        result = _listen(path, size)
        if result:
            level, charging, model = result
            _last = (time.monotonic(), to_percent(level), charging, model)
        if _last and time.monotonic() - _last[0] < KEEP_SECONDS:
            _, percent, charging, model = _last
            if percent or charging:
                return percent, charging, "Attack Shark R1" if model == 0x10 else "Attack Shark"
    return None
