"""Tray icon showing a wireless mouse's battery level."""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
import time
import winreg

import pystray
from PIL import Image, ImageDraw, ImageFont

import history
import mice

NAME = "Mouse Battery"
REFRESH_SECONDS = 30
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "AJ159Battery"
FROZEN = getattr(sys, "frozen", False)  # running as the released exe


def launch_args(*extra):
    """The command that starts this app again."""
    if FROZEN:
        return [sys.executable, *extra]
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return [pythonw, os.path.abspath(__file__), *extra]


COMMAND = " ".join(f'"{a}"' for a in launch_args())

wake = threading.Event()
stop = threading.Event()


def draw(level, stale):
    """64x64 icon: the percentage in large digits on a coloured square."""
    if level is None or stale:
        colour = (110, 110, 110)
    elif level <= history.low_level():
        colour = (200, 40, 40)
    elif level <= 50:
        colour = (190, 110, 0)
    else:
        colour = (20, 130, 60)
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0, 0, 63, 63), radius=12, fill=colour)
    text = "?" if level is None else str(level)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34 if len(text) == 3 else 46)
    d.text((32, 33), text, font=font, fill="white", anchor="mm")
    return image


def draw_charging():
    """Lightning bolt. The mouse reports 100% on the cable even when not full, so no number is shown."""
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0, 0, 63, 63), radius=12, fill=(128, 104, 224))
    d.polygon([(37, 6), (15, 36), (29, 36), (25, 58), (49, 26), (34, 26)], fill="white")
    return image


def watch(icon):
    icon.visible = True
    last = None
    warned = False
    saved = None
    seen = None  # time of the last successful reading
    while not stop.is_set():
        wake.clear()
        try:
            result = mice.read_battery()
        except OSError:
            result = None
        # While charging the percentage is meaningless, so only the charging state is compared.
        state = result and (None if result[1] else result[0], result[1])
        if result:
            # A long silence means the app or PC was away (wall clock, so sleep counts).
            gap = seen is None or time.time() - seen > 300
            seen = time.time()
            # The reading flickers between neighbouring values, so a 1% rise off the cable is ignored.
            if not gap and saved and not saved[1] and not result[1] and result[0] == saved[0] + 1:
                result, state = (saved[0], False), saved
            if gap or state != saved:
                history.record(*result, start=gap)
                saved = state
        low = history.low_level()
        if result and result[1]:
            icon.icon = draw_charging()
            icon.title = f"{mice.name}: charging (level shows after unplugging)"
            last = None
            warned = False
        elif result:
            last = result[0]
            icon.icon = draw(last, False)
            icon.title = f"{mice.name}: {last}% - {history.estimate_text(history.load())}"[:127]
            if last <= low and not warned:
                icon.notify(f"Battery is at {last}%. Time to charge.", NAME)
                warned = True
            elif last > low + 5 or not low:
                warned = False
        else:
            icon.icon = draw(last, True)
            icon.title = f"{mice.name}: not responding" + (f" (last {last}%)" if last else "")
        wake.wait(REFRESH_SECONDS)


def starts_with_windows(item=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, VALUE)[0] == COMMAND
    except OSError:
        return False


def toggle_startup():
    enabled = starts_with_windows()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.DeleteValue(key, VALUE)
        else:
            winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ, COMMAND)


def warning_item(level):
    def choose(icon, item):
        history.set_low_level(level)
        wake.set()

    return pystray.MenuItem(f"{level}%" if level else "Off", choose, radio=True,
                            checked=lambda item: history.low_level() == level)


def show_popup():
    # A separate process, because the tray icon already owns this one's main thread.
    subprocess.Popen(launch_args("--popup"))


def quit_app(icon):
    stop.set()
    wake.set()
    icon.stop()


def selftest():
    """Used by the release build: draws the icons and the window without needing a mouse."""
    import tkinter

    import popup

    draw(50, False)
    draw_charging()
    import diagnose

    diagnose.describe(diagnose.interfaces()[0]) if diagnose.interfaces() else None
    root = tkinter.Tk()
    diagnose.Window(tkinter.Toplevel(root))
    popup.Popup(root, os.path.join(tempfile.gettempdir(), "aj159-no-history.csv"))
    root.update()
    root.destroy()


def main():
    if "--popup" in sys.argv:
        import popup

        popup.main()
        return
    if "--check" in sys.argv:
        import diagnose

        diagnose.main()
        return
    if "--selftest" in sys.argv:
        selftest()
        return
    # Only one copy at a time.
    ctypes.windll.kernel32.CreateMutexW(None, False, "AJ159BatteryTray")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return
    menu = pystray.Menu(
        pystray.MenuItem("Show battery", lambda: show_popup(), default=True),
        pystray.MenuItem("Refresh now", lambda: wake.set()),
        pystray.MenuItem("Check my mouse", lambda: subprocess.Popen(launch_args("--check"))),
        pystray.MenuItem("Warn me at", pystray.Menu(*map(warning_item, history.LEVELS))),
        pystray.MenuItem("Start with Windows", lambda: toggle_startup(), checked=starts_with_windows),
        pystray.MenuItem("Quit", quit_app),
    )
    pystray.Icon("aj159", draw(None, True), NAME, menu).run(setup=watch)


if __name__ == "__main__":
    main()
