"""Small Windows HID access layer (standard library only)."""
import ctypes as C
import ctypes.wintypes as W
import uuid

setup = C.WinDLL("setupapi", use_last_error=True)
hid = C.WinDLL("hid", use_last_error=True)
k32 = C.WinDLL("kernel32", use_last_error=True)


class GUID(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]


class IFACE(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("guid", GUID), ("flags", W.DWORD), ("reserved", C.c_void_p)]


class CAPS(C.Structure):
    _fields_ = [("usage", W.USHORT), ("page", W.USHORT), ("in_len", W.USHORT),
                ("out_len", W.USHORT), ("feature_len", W.USHORT), ("rest", W.USHORT * 27)]


setup.SetupDiGetClassDevsW.restype = C.c_void_p
setup.SetupDiGetClassDevsW.argtypes = [C.c_void_p, W.LPCWSTR, W.HWND, W.DWORD]
setup.SetupDiEnumDeviceInterfaces.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p, C.c_void_p]
setup.SetupDiDestroyDeviceInfoList.argtypes = [C.c_void_p]
k32.CreateFileW.restype = C.c_void_p
k32.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
k32.CloseHandle.argtypes = [C.c_void_p]
hid.HidD_GetPreparsedData.argtypes = [C.c_void_p, C.c_void_p]
hid.HidD_FreePreparsedData.argtypes = [C.c_void_p]
hid.HidP_GetCaps.argtypes = [C.c_void_p, C.c_void_p]
hid.HidP_GetCaps.restype = C.c_long
# These return a one-byte BOOLEAN. Read as a full int, stray bits can make a failure look like success.
hid.HidD_GetPreparsedData.restype = C.c_ubyte
hid.HidD_FreePreparsedData.restype = C.c_ubyte
hid.HidD_GetProductString.restype = C.c_ubyte
HIDP_STATUS_SUCCESS = 0x00110000
problems = []  # why caps() failed, for the "Check my mouse" report


def paths():
    guid = GUID()
    hid.HidD_GetHidGuid(C.byref(guid))
    info = setup.SetupDiGetClassDevsW(C.byref(guid), None, None, 0x12)
    iface = IFACE()
    iface.cbSize = C.sizeof(IFACE)
    i = 0
    while setup.SetupDiEnumDeviceInterfaces(info, None, C.byref(guid), i, C.byref(iface)):
        i += 1
        need = W.DWORD()
        setup.SetupDiGetDeviceInterfaceDetailW(info, C.byref(iface), None, 0, C.byref(need), None)
        buf = C.create_string_buffer(need.value)
        C.cast(buf, C.POINTER(W.DWORD))[0] = 8 if C.sizeof(C.c_void_p) == 8 else 6
        if setup.SetupDiGetDeviceInterfaceDetailW(info, C.byref(iface), buf, need, None, None):
            yield C.wstring_at(C.addressof(buf) + 4)
    setup.SetupDiDestroyDeviceInfoList(info)


def open_path(path, access=0xC0000000):
    handle = k32.CreateFileW(path, access, 3, None, 3, 0, None)
    return None if handle in (None, C.c_void_p(-1).value) else handle


def caps(path):
    """The device's page, usage and report sizes, or None if Windows will not say."""
    handle = open_path(path, 0)
    if handle is None:
        problems.append(f"open failed, error {C.get_last_error()}")
        return None
    data = C.c_void_p()
    result = None
    if not hid.HidD_GetPreparsedData(handle, C.byref(data)):
        problems.append(f"GetPreparsedData failed, error {C.get_last_error()}")
    else:
        found = CAPS()
        status = hid.HidP_GetCaps(data, C.byref(found))
        if status == HIDP_STATUS_SUCCESS:
            result = found
        else:
            problems.append(f"GetCaps status {status & 0xFFFFFFFF:08X}")
        hid.HidD_FreePreparsedData(data)
    k32.CloseHandle(handle)
    return result


if __name__ == "__main__":
    for p in paths():
        if "vid_249a" in p.lower():
            c = caps(p)
            print(p.split("#")[1], f"page=0x{c.page:04X} usage=0x{c.usage:02X} "
                  f"in={c.in_len} out={c.out_len} feature={c.feature_len}")
