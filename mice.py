"""Asks each supported kind of mouse for its battery level, and returns the first answer."""
import attackshark
import bluetooth
import mouse


def _ajazz():
    result = mouse.read_battery()
    return result and (*result, "AJ159")


DRIVERS = (_ajazz, attackshark.read_battery, bluetooth.read_battery)

name = "Mouse"  # the mouse that answered last


def read_battery():
    """Returns (percent, charging), or None if no supported mouse answers."""
    global name
    for driver in DRIVERS:
        try:
            result = driver()
        except OSError:
            continue
        if result:
            percent, charging, name = result
            return percent, charging
    return None
