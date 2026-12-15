"""Small window with the battery level, time left, chart and recent changes."""
import ctypes
import ctypes.wintypes as W
import datetime
import sys
import tkinter as tk

import history

BG, CARD, INK, MUTED, GRID, LINE, BAND = "#0d0d0d", "#1a1a19", "#ffffff", "#a5a49c", "#2c2c2a", "#3987e5", "#262238"
CHARGE, LOW = "#a596ff", "#ff6b6b"
TITLE = "Mouse Battery"
RANGES = (("24 hours", 24), ("7 days", 168), ("All", 0))


class Popup:
    def __init__(self, root, path):
        self.root, self.path, self.hours = root, path, 24
        self.scale = root.winfo_fpixels("1i") / 96
        root.title(TITLE)
        root.configure(bg=BG)
        root.resizable(False, False)
        root.bind("<Escape>", lambda e: root.destroy())

        self.level = tk.Label(root, bg=BG, fg=INK, font=("Segoe UI", 32, "bold"))
        self.level.pack(anchor="w", padx=16, pady=(8, 0))
        self.estimate = tk.Label(root, bg=BG, fg=MUTED, font=("Segoe UI", 11))
        self.estimate.pack(anchor="w", padx=18)

        bar = tk.Frame(root, bg=BG)
        bar.pack(anchor="w", padx=16, pady=8)
        self.buttons = {}
        for name, hours in RANGES:
            button = tk.Button(bar, text=name, relief="flat", bd=0, padx=10, fg=INK,
                               activeforeground=INK, activebackground=GRID, font=("Segoe UI", 9),
                               command=lambda h=hours: self.choose(h))
            button.pack(side="left", padx=(0, 6))
            self.buttons[hours] = button

        self.w, self.h = self.px(420), self.px(190)
        self.canvas = tk.Canvas(root, width=self.w, height=self.h, bg=CARD, highlightthickness=0)
        self.canvas.pack(padx=16)
        self.changes = tk.Text(root, bg=BG, fg=MUTED, font=("Consolas", 10), width=30, height=5,
                               bd=0, highlightthickness=0, cursor="arrow")
        self.changes.tag_configure("charging", foreground=CHARGE)
        self.changes.tag_configure("low", foreground=LOW)
        self.changes.pack(anchor="w", padx=18, pady=(8, 12))
        self.refresh()

    def px(self, value):
        return round(value * self.scale)

    def choose(self, hours):
        self.hours = hours
        self.draw()

    def refresh(self):
        self.draw()
        self.root.after(5000, self.refresh)

    def draw(self):
        rows = history.load(self.path)
        for hours, button in self.buttons.items():
            button.configure(bg=LINE if hours == self.hours else CARD)
        last = rows[-1] if rows else None
        low = history.low_level()
        self.level.configure(text="–" if not last else "⚡ Charging" if last[2] else f"{last[1]}%",
                             fg=INK if not last else CHARGE if last[2] else LOW if last[1] <= low else INK)
        self.estimate.configure(text="" if last and last[2] else history.estimate_text(rows))
        self.chart(rows, low)
        self.changes.configure(state="normal")
        self.changes.delete("1.0", "end")
        for t, percent, charging, _ in reversed(rows[-5:]):
            text = "⚡ charging" if charging else f"{percent}%"
            tag = "charging" if charging else "low" if percent <= low else ""
            self.changes.insert("end", f"{t:%b %d  %H:%M}   ")
            self.changes.insert("end", text + "\n", tag)
        if not rows:
            self.changes.insert("end", "No readings yet.\nRight-click the tray icon\nand pick Check my mouse.")
        self.changes.configure(state="disabled")

    def chart(self, rows, low):
        c, px = self.canvas, self.px
        c.delete("all")
        left, right, top, bottom = px(38), self.w - px(10), px(10), self.h - px(22)
        end = datetime.datetime.now()
        if self.hours:
            start = end - datetime.timedelta(hours=self.hours)
        else:
            start = rows[0][0] if rows else end - datetime.timedelta(hours=1)
        span = max((end - start).total_seconds(), 60)

        def x(t):
            return left + (right - left) * (t - start).total_seconds() / span

        def y(v):
            return bottom - (bottom - top) * v / 100

        for v in (0, 25, 50, 75, 100):
            c.create_line(left, y(v), right, y(v), fill=GRID)
            c.create_text(left - px(5), y(v), text=f"{v}%", fill=MUTED, anchor="e", font=("Segoe UI", 8))
        stamp = "%H:%M" if span <= 86400 else "%b %d"
        for i, anchor in enumerate(("nw", "n", "ne")):
            moment = start + datetime.timedelta(seconds=span * i / 2)
            c.create_text(left + (right - left) * i / 2, bottom + px(4), text=f"{moment:{stamp}}",
                          fill=MUTED, anchor=anchor, font=("Segoe UI", 8))

        if low:
            c.create_line(left, y(low), right, y(low), fill=LOW, dash=(4, 4))

        previous = None
        for i, (t, percent, charging, _) in enumerate(rows):
            until = rows[i + 1][0] if i + 1 < len(rows) else end
            if until < start:
                continue
            a, b = x(max(t, start)), x(until)
            if charging:
                b = max(b, a + 2)
                c.create_rectangle(a, top, b, bottom, fill=BAND, width=0)
                c.create_text((a + b) / 2, top + px(9), text="⚡", fill=CHARGE, font=("Segoe UI", 9))
                # The level is unknown on the cable, so join the readings before and after it.
                after = next((r[1] for r in rows[i + 1:] if not r[2]), previous)
                if previous is not None:
                    c.create_line(a, y(previous), b, y(after), fill=CHARGE, width=px(3))
                    previous = after
                continue
            if previous is not None:
                c.create_line(a, y(previous), a, y(percent), fill=LINE, width=px(2))
            c.create_line(a, y(percent), max(b, a + 2), y(percent), fill=LINE, width=px(2))
            previous = percent


def place(root):
    """Bottom-right corner, just above the taskbar."""
    area = W.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
    root.update_idletasks()
    width, height = root.winfo_reqwidth(), root.winfo_reqheight()
    root.geometry(f"+{area.right - width - 24}+{area.bottom - height - 48}")


def main(path=history.CSV):
    ctypes.windll.user32.SetProcessDPIAware()
    # A second click brings the open window forward instead of opening another.
    ctypes.windll.kernel32.CreateMutexW(None, False, "AJ159BatteryPopup")
    if ctypes.windll.kernel32.GetLastError() == 183:
        window = ctypes.windll.user32.FindWindowW(None, TITLE)
        ctypes.windll.user32.ShowWindow(window, 9)
        ctypes.windll.user32.SetForegroundWindow(window)
        return
    root = tk.Tk()
    Popup(root, path)
    place(root)
    root.attributes("-topmost", True)
    root.after(300, lambda: root.attributes("-topmost", False))
    root.focus_force()
    root.mainloop()


if __name__ == "__main__":
    main(*sys.argv[1:2])
