"""Stores battery changes in history.csv and estimates the time left."""
import csv
import datetime
import json
import os
import sys

# The exe unpacks itself to a temporary folder, so its data goes somewhere that lasts.
if getattr(sys, "frozen", False):
    HERE = os.path.join(os.environ["LOCALAPPDATA"], "AJ159Battery")
    os.makedirs(HERE, exist_ok=True)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "history.csv")
FIELDS = ["time", "percent", "charging", "start"]
MIN_DROP = 3  # percent of observed use before an estimate is shown


SETTINGS = os.path.join(HERE, "settings.json")
LEVELS = (10, 15, 20, 30, 0)  # warning levels offered in the menu; 0 is off


def low_level():
    """The battery percentage that triggers the warning."""
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            level = json.load(f)["low"]
    except (OSError, ValueError, KeyError, TypeError):
        return 20
    return level if level in LEVELS else 20


def set_low_level(level):
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump({"low": level}, f)


def record(percent, charging, start=False, path=CSV):
    """Appends one row. percent is left empty while charging.

    start marks the first reading after the app or PC was away, so the gap before it
    is not counted as time the mouse was watched.
    """
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(FIELDS)
        writer.writerow([datetime.datetime.now().isoformat(timespec="seconds"),
                         "" if charging else percent, int(charging), int(start)])


def load(path=CSV):
    """Returns a list of (time, percent or None, charging, start)."""
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return [(datetime.datetime.fromisoformat(r["time"]),
                 int(r["percent"]) if r["percent"] else None,
                 r["charging"] == "1", r.get("start") == "1")
                for r in csv.DictReader(f)]


def hours_left(rows):
    """Hours until empty at the rate seen so far, or None if there is too little data."""
    segments, current = [], []
    for row in rows:
        if row[2] or row[3]:  # charging, or a gap in watching
            segments.append(current)
            current = []
        if not row[2]:
            current.append(row)
    segments.append(current)

    drop = hours = 0
    for segment in segments:
        # Measure from one change to another: the first row is partway through a percent.
        changes = segment[1:]
        # Flat and rising stretches count too; leaving them out overstates the drain.
        if len(changes) > 1:
            drop += changes[0][1] - changes[-1][1]
            hours += (changes[-1][0] - changes[0][0]).total_seconds() / 3600
    if drop < MIN_DROP or hours <= 0 or not rows or rows[-1][2]:
        return None
    return rows[-1][1] * hours / drop


def estimate_text(rows):
    if rows and rows[-1][2]:
        return "Charging"
    left = hours_left(rows)
    if left is None:
        return "Time left: still measuring"
    if left >= 48:
        return f"About {left / 24:.0f} days of use left"
    return f"About {max(left, 1):.0f} hours of use left"
