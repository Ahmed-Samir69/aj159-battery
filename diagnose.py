""""Check my mouse": shows what the app can see, what to try, and a report to send.

It only listens, and only to the vendor's own channels, never to typing, clicks or movement.
"""
import ctypes as C
import ctypes.wintypes as W
import platform
import re
import threading
import time
import tkinter as tk
import webbrowser

import bluetooth
import hid
import mice
import mouse

VERSION = "1.2.1"
MOUSE_VIDS = {"249a", "248a", "1d57"}  # makers whose vendor channels are safe to listen to
ISSUES = "https://github.com/Ahmed-Samir69/aj159-battery/issues/new"
LISTEN_SECONDS = 20
BG, CARD, INK, MUTED, LINE = "#0d0d0d", "#1a1a19", "#ffffff", "#a5a49c", "#3987e5"

hid.hid.HidD_GetProductString.argtypes = [C.c_void_p, C.c_void_p, W.ULONG]


def interfaces():
    """Every USB and 2.4 GHz input device, described without serial numbers or addresses."""
    found = []
    for path in hid.paths():
        low = path.lower()
        ids = re.search(r"vid(?:_|&[0-9a-f]{2})([0-9a-f]{4})[&_]pid[_&]([0-9a-f]{4})", low)
        if not ids:
            continue  # laptop touchpads and other built-in devices
        caps = hid.caps(path)
        if not caps:
            continue
        product = C.create_unicode_buffer(128)
        handle = hid.open_path(path, 0)
        if handle:
            hid.hid.HidD_GetProductString(handle, product, C.sizeof(product))
            hid.k32.CloseHandle(handle)
        part = re.search(r"&(mi_\d\d(&col\d\d)?)", low)
        found.append({"path": path, "vid": ids[1], "pid": ids[2], "part": part[1] if part else "-",
                      "page": caps.page, "usage": caps.usage, "in": caps.in_len, "out": caps.out_len,
                      "feature": caps.feature_len, "name": product.value})
    return found


def describe(i):
    return (f"{i['vid']}:{i['pid']} {i['part']:<12} page={i['page']:04X} usage={i['usage']:02X} "
            f"in={i['in']} out={i['out']} feature={i['feature']} {i['name']}")


def is_vendor_channel(i):
    if i["in"] == 0:
        # Windows gave no details. Only listen to makers known to be mice, never to a keyboard.
        return i["page"] == 0 and i["vid"] in MOUSE_VIDS
    return i["page"] >= 0xFF00 or i["page"] == 0x000A or (i["page"], i["usage"]) == (1, 0)


def listen(i, seconds, seen):
    """Collects the distinct messages one vendor channel sends on its own."""
    size = i["in"] or 64
    handle = mouse.k32.CreateFileW(i["path"], 0x80000000, 3, None, 3, 0x40000000, None)
    if handle in (None, C.c_void_p(-1).value):
        seen.append("could not open (another program may be using it)")
        return
    end = time.monotonic() + seconds
    while time.monotonic() < end and len(seen) < 15:
        buffer = C.create_string_buffer(size)
        left = max(int((end - time.monotonic()) * 1000), 1)
        if mouse._transfer(mouse.k32.ReadFile, handle, buffer, left, size):
            text = buffer.raw[:32].hex(" ")
            if text not in seen:
                seen.append(text)
        else:
            time.sleep(0.05)
    mouse.k32.CloseHandle(handle)


def advice(result, found):
    """Plain-language next steps."""
    if result:
        charging = " and charging" if result[1] else f": {result[0]}%"
        return (f"Working. Found {mice.name}{charging}.\n"
                "If the number looks wrong, press Copy report and send it with the number your "
                "mouse maker's software shows.")
    ids = {(i["vid"], i["pid"]) for i in found}
    if ids & {("249a", "5c2f"), ("248a", "5c2f"), ("248a", "5c2e"), ("1d57", "fa60")}:
        return ("Your mouse is supported but did not answer.\n"
                "1. Move the mouse to wake it.\n"
                "2. Close the mouse maker's software.\n"
                "3. Unplug the receiver, plug it back in, and run this check again.\n"
                "If it still fails, press Copy report and send it.")
    if any(vid == "1d57" for vid, _ in ids):
        return ("This looks like an Attack Shark mouse on a cable or an unknown receiver.\n"
                "Unplug the cable, use the 2.4 GHz receiver, and check again.\n"
                "If it still fails, press Copy report and send it.")
    return ("This mouse is not supported yet, or it is not connected.\n"
            "1. Plug in the 2.4 GHz receiver and move the mouse.\n"
            "2. Press Copy report, then Report on GitHub, and paste it there.\n"
            "Say which mouse you have. The report is what is needed to add it.")


def build_report(progress=lambda text: None):
    """Returns (advice, report). Takes about half a minute."""
    progress("Asking the mouse for its battery...")
    result = mice.read_battery()
    hid.problems.clear()
    found = interfaces()
    unreadable = sum(1 for i in found if i["in"] == 0 and i["page"] == 0)
    lines = [f"Mouse Battery {VERSION}, Windows {platform.version()}",
             f"Result: {(*result, mice.name) if result else 'no battery found'}",
             f"Bluetooth LE mice: {len(bluetooth.mouse_addresses())}",
             f"Devices Windows would not describe: {unreadable} of {len(found)}"]
    lines += sorted(set(hid.problems))[:5]
    lines += ["", "Devices:"]
    lines += [describe(i) for i in found] or ["none"]

    channels = [(i, []) for i in found if is_vendor_channel(i)]
    progress(f"Listening for {LISTEN_SECONDS} seconds. Move the mouse, and plug in its cable if you can...")
    threads = [threading.Thread(target=listen, args=(i, LISTEN_SECONDS, seen), daemon=True)
               for i, seen in channels]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for i, seen in channels:
        lines += ["", f"Messages from {i['vid']}:{i['pid']} {i['part']}:"] + (seen or ["nothing"])
    return advice(result, found), "\n".join(lines)


class Window:
    def __init__(self, root):
        self.root, self.report, self.status = root, "", "Starting..."
        root.title("Check my mouse")
        root.configure(bg=BG)
        root.bind("<Escape>", lambda e: root.destroy())
        self.advice = tk.Label(root, bg=BG, fg=INK, justify="left", anchor="w", wraplength=560,
                               font=("Segoe UI", 11))
        self.advice.pack(fill="x", padx=16, pady=(14, 8))
        self.text = tk.Text(root, bg=CARD, fg=MUTED, font=("Consolas", 9), width=80, height=16,
                            bd=0, padx=8, pady=8, wrap="none")
        self.text.pack(fill="both", expand=True, padx=16)
        bar = tk.Frame(root, bg=BG)
        bar.pack(anchor="e", padx=16, pady=12)
        self.copy = self.button(bar, "Copy report", self.copy_report)
        self.button(bar, "Report on GitHub", lambda: webbrowser.open(ISSUES))
        self.button(bar, "Close", root.destroy)
        self.copy.configure(state="disabled")

    def button(self, parent, text, command):
        button = tk.Button(parent, text=text, command=command, relief="flat", bd=0, padx=12, pady=4,
                           bg=CARD, fg=INK, activebackground=LINE, activeforeground=INK,
                           font=("Segoe UI", 10))
        button.pack(side="left", padx=(8, 0))
        return button

    def copy_report(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.report)
        self.root.update()
        self.copy.configure(text="Copied")

    def start(self):
        done = []

        def work():
            try:
                done.append(build_report(lambda text: setattr(self, "status", text)))
            except Exception as error:  # the report must appear even when a check fails
                done.append(("The check failed. Press Copy report and send it.", repr(error)))

        def poll():
            if not done:
                self.advice.configure(text=self.status)
                self.root.after(200, poll)
                return
            summary, self.report = done[0]
            self.advice.configure(text=summary)
            self.text.insert("1.0", self.report)
            self.text.configure(state="disabled")
            self.copy.configure(state="normal")

        threading.Thread(target=work, daemon=True).start()
        poll()


def main():
    C.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    Window(root).start()
    root.mainloop()


if __name__ == "__main__":
    main()
