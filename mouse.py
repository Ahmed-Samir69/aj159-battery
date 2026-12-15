"""Reads the battery level of an Ajazz AJ159 mouse.

Sends one request, "device info" (0x10), which the AJAZZ Driver also sends on start.
It changes nothing on the mouse.
"""
import ctypes as C
import ctypes.wintypes as W

import hid

k32 = hid.k32

# USB ids listed for the AJ159 in the AJAZZ Driver's config.xml.
IDS = [f"vid_{v}&pid_{p}&mi_02" for v, p in
       (("249a", "5c2f"), ("248a", "5c2f"), ("248a", "5c2e"), ("248a", "5d2e"), ("248a", "5e2e"))]
REQUEST = bytes([0, 0x10, 0, 1]) + bytes(29)
REPORT = 33


class OVERLAPPED(C.Structure):
    _fields_ = [("Internal", C.c_void_p), ("InternalHigh", C.c_void_p),
                ("Offset", W.DWORD), ("OffsetHigh", W.DWORD), ("hEvent", C.c_void_p)]


k32.CreateEventW.restype = C.c_void_p
k32.CreateEventW.argtypes = [C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]
for _f in (k32.ReadFile, k32.WriteFile):
    _f.argtypes = [C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p, C.c_void_p]
k32.WaitForSingleObject.argtypes = [C.c_void_p, W.DWORD]
k32.GetOverlappedResult.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, W.BOOL]
k32.CancelIoEx.argtypes = [C.c_void_p, C.c_void_p]


def _transfer(function, handle, buffer, timeout_ms, size=REPORT):
    """Runs one read or write, giving up after timeout_ms. Returns True on success."""
    event = k32.CreateEventW(None, True, False, None)
    ov = OVERLAPPED(hEvent=event)
    done = W.DWORD()
    try:
        if not function(handle, buffer, size, None, C.byref(ov)):
            if C.get_last_error() != 997:  # ERROR_IO_PENDING
                return False
            if k32.WaitForSingleObject(event, timeout_ms) != 0:
                k32.CancelIoEx(handle, C.byref(ov))
                k32.GetOverlappedResult(handle, C.byref(ov), C.byref(done), True)
                return False
        return bool(k32.GetOverlappedResult(handle, C.byref(ov), C.byref(done), True))
    finally:
        k32.CloseHandle(event)


def parse(reply):
    """Returns (percent, charging) from a device-info reply, or None if it is not a valid one."""
    if len(reply) != REPORT or reply[1] != 0x10 or reply[2] != 0:
        return None
    length = reply[4]
    if not 10 <= length <= 27:
        return None
    data = reply[5:5 + length]
    if sum(data) & 0xFF != reply[32]:
        return None
    percent = data[9]
    if not 1 <= percent <= 100:
        return None
    return percent, data[8] == 1


def read_battery():
    """Returns (percent, charging), or None if the mouse is off, asleep or unplugged."""
    # Cable first: while it is plugged in, the receiver keeps repeating its last wireless values.
    for path in sorted(hid.paths(), key=lambda p: "pid_5c2f" in p.lower()):
        if not any(i in path.lower() for i in IDS):
            continue
        handle = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
        if handle in (None, C.c_void_p(-1).value):
            continue
        try:
            request = C.create_string_buffer(REQUEST, REPORT)
            if not _transfer(k32.WriteFile, handle, request, 1000):
                continue
            # Other programs' replies arrive here too, so skip anything that is not ours.
            for _ in range(20):
                reply = C.create_string_buffer(REPORT)
                if not _transfer(k32.ReadFile, handle, reply, 1000):
                    break
                result = parse(reply.raw)
                if result:
                    return result
        finally:
            k32.CloseHandle(handle)
    return None


if __name__ == "__main__":
    print(read_battery())
