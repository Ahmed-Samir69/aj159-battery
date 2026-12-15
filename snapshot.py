"""Appends the raw "device info" reply from every connected AJ159 interface to snapshots.log."""
import ctypes as C
import datetime
import os

import hid
import mouse

lines = []
for path in hid.paths():
    low = path.lower()
    if not (("vid_249a" in low or "vid_248a" in low) and "mi_02" in low):
        continue
    handle = mouse.k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
    if handle in (None, C.c_void_p(-1).value):
        continue
    text = "no reply"
    if mouse._transfer(mouse.k32.WriteFile, handle, C.create_string_buffer(mouse.REQUEST, 33), 1000):
        for _ in range(20):
            reply = C.create_string_buffer(33)
            if not mouse._transfer(mouse.k32.ReadFile, handle, reply, 1000):
                break
            if reply.raw[1] == 0x10:
                text = reply.raw.hex(" ")
                break
    mouse.k32.CloseHandle(handle)
    lines.append(f"{datetime.datetime.now():%H:%M:%S} {path.split('#')[1]}: {text}")

lines = lines or [f"{datetime.datetime.now():%H:%M:%S} no AJ159 interface found"]
print("\n".join(lines))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots.log"), "a") as log:
    log.write("\n".join(lines) + "\n")
