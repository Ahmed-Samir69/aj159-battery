"""Bluetooth Low Energy mice of any brand: reads the battery level Windows already keeps."""
import ctypes as C
import ctypes.wintypes as W
import re

import hid

cfgmgr = C.WinDLL("cfgmgr32")
setup = hid.setup
HID_OVER_GATT = "{00001812-0000-1000-8000-00805f9b34fb}"


class DEVINFO(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("guid", hid.GUID), ("DevInst", W.DWORD), ("reserved", C.c_void_p)]


class PROPKEY(C.Structure):
    _fields_ = [("fmtid", C.c_ubyte * 16), ("pid", W.ULONG)]


# DEVPKEY_Bluetooth_Battery: {104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2
BATTERY = PROPKEY((C.c_ubyte * 16)(0x19, 0xA3, 0x4E, 0x10, 0xE2, 0x6E, 0x01, 0x47,
                                   0xBD, 0x47, 0x8D, 0xDB, 0xF4, 0x25, 0xBB, 0xE5), 2)

setup.SetupDiEnumDeviceInfo.argtypes = [C.c_void_p, W.DWORD, C.c_void_p]
setup.SetupDiGetDeviceInstanceIdW.argtypes = [C.c_void_p, C.c_void_p, W.LPWSTR, W.DWORD, C.c_void_p]
cfgmgr.CM_Get_DevNode_PropertyW.argtypes = [W.DWORD, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p, W.ULONG]


def devices(enumerator=None, class_guid=None):
    """Yields (instance id, device node) for every connected device that matches."""
    flags = 0x02 | (0 if class_guid else 0x04)  # present, and all classes unless one is given
    info = setup.SetupDiGetClassDevsW(C.byref(class_guid) if class_guid else None, enumerator, None, flags)
    data = DEVINFO()
    data.cbSize = C.sizeof(DEVINFO)
    index = 0
    while setup.SetupDiEnumDeviceInfo(info, index, C.byref(data)):
        index += 1
        name = C.create_unicode_buffer(512)
        if setup.SetupDiGetDeviceInstanceIdW(info, C.byref(data), name, 512, None):
            yield name.value, data.DevInst
    setup.SetupDiDestroyDeviceInfoList(info)


def battery_of(node):
    """The Windows battery percentage of a device node, or None."""
    kind, value, size = W.ULONG(), C.c_ubyte(), W.ULONG(1)
    status = cfgmgr.CM_Get_DevNode_PropertyW(node, C.byref(BATTERY), C.byref(kind),
                                             C.byref(value), C.byref(size), 0)
    return value.value if status == 0 and kind.value == 0x03 and value.value <= 100 else None


def mouse_addresses():
    """Bluetooth addresses of connected Low Energy mice."""
    # The "Mouse" device class, so headphones and game pads are left out.
    mouse_class = hid.GUID((C.c_ubyte * 16)(0x6F, 0xE9, 0x36, 0x4D, 0x25, 0xE3, 0xCE, 0x11,
                                            0xBF, 0xC1, 0x08, 0x00, 0x2B, 0xE1, 0x03, 0x18))
    found = set()
    for name, _ in devices(class_guid=mouse_class):
        low = name.lower()
        match = HID_OVER_GATT in low and re.search(r"_([0-9a-f]{12})(?=\\|&|$)", low)
        if match:
            found.add(match.group(1))
    return found


def read_battery():
    """Returns (percent, charging, name), or None. Windows does not say whether it is charging."""
    addresses = mouse_addresses()
    if not addresses:
        return None
    for name, node in devices("BTHLE"):
        if any(f"dev_{a}" in name.lower() for a in addresses):
            percent = battery_of(node)
            if percent:
                return percent, False, "Bluetooth mouse"
    return None
