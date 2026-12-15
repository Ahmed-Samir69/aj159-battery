"""Renders the README pictures from made-up sample data."""
import csv
import ctypes
import datetime
import importlib.machinery
import os
import sys
import tempfile
import tkinter as tk

from PIL import Image, ImageDraw, ImageFont, ImageGrab

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs")
sys.path.insert(0, ROOT)
import history


def load(name):
    return importlib.machinery.SourceFileLoader(name, os.path.join(ROOT, name + ".pyw")).load_module()


def sample(path, levels):
    """levels: (hours ago, percent or None while charging)."""
    now = datetime.datetime.now()
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(history.FIELDS)
        for i, (ago, percent) in enumerate(levels):
            when = now - datetime.timedelta(hours=ago)
            writer.writerow([when.isoformat(timespec="seconds"), "" if percent is None else percent,
                             int(percent is None), int(i == 0)])


def window_shot(popup, data, name):
    root = tk.Tk()
    popup.Popup(root, data)
    popup.place(root)
    root.attributes("-topmost", True)
    root.after(800, root.quit)
    root.mainloop()
    handle = ctypes.windll.user32.GetAncestor(root.winfo_id(), 2)
    ImageGrab.grab(window=handle).save(os.path.join(OUT, name))
    root.destroy()


def icons(app):
    items = [("85", app.draw(85, False), "Good"), ("40", app.draw(40, False), "Half"),
             ("15", app.draw(15, False), "Low"), ("bolt", app.draw_charging(), "Charging"),
             ("none", app.draw(None, True), "No mouse")]
    sheet = Image.new("RGB", (120 * len(items) + 24, 140), (26, 26, 25))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 16)
    for i, (_, icon, label) in enumerate(items):
        x = 24 + 120 * i
        big = icon.resize((80, 80), Image.LANCZOS)
        sheet.paste(big, (x + 8, 20), big)
        d.text((x + 48, 118), label, font=font, fill="white", anchor="mm")
    sheet.save(os.path.join(OUT, "tray-icons.png"))


if __name__ == "__main__":
    ctypes.windll.user32.SetProcessDPIAware()
    os.makedirs(OUT, exist_ok=True)
    history.SETTINGS = os.path.join(tempfile.gettempdir(), "no-such-settings.json")
    popup, app = load("popup"), load("mouse_battery")
    with tempfile.TemporaryDirectory() as folder:
        data = os.path.join(folder, "sample.csv")
        usual = [(23 - i, 70 - i) for i in range(0, 13)] + [(10, None)] + \
                [(8 - i, 96 - 2 * i) for i in range(0, 9)]
        sample(data, usual)
        window_shot(popup, data, "popup.png")
        sample(data, [(20 - 2 * i, 27 - i) for i in range(0, 11)])
        window_shot(popup, data, "popup-low.png")
    icons(app)
