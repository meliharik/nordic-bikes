"""Small helpers for everything that makes page data: numbers as short text, and numbers as people read them."""

import json
from pathlib import Path

import numpy as np

from bikelab.exposure import simplify

DATA = Path(__file__).resolve().parents[1] / "data"
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def pack(numbers):
    """Whole numbers as printable text, five bits a character. Small numbers become short, so callers pass differences."""
    out = []
    for v in numbers:
        v = int(v)
        v = (v << 1) ^ (v >> 63) if v < 0 else v << 1
        while v >= 32:
            out.append(chr((v & 31 | 32) + 63))
            v >>= 5
        out.append(chr(v + 63))
    return "".join(out)


def pack_steps(points):
    """Points as text: the first one, then the step to each next one."""
    points = np.asarray(points)
    return pack(np.diff(np.vstack([np.zeros((1, points.shape[1]), int), points]), axis=0).ravel())


def pack_line(xy, tolerance):
    """A line in whole metres, without the points nobody would miss. None if nothing is left of it."""
    xy = np.asarray(xy, float)
    if len(xy) > 2:
        xy = xy[simplify(xy, tolerance)]
    q = np.round(xy).astype(int)
    q = q[np.r_[True, (np.diff(q, axis=0) != 0).any(1)]]
    return pack_steps(q) if len(q) > 1 else None


def whole(v):
    """1234.5 as 1,234"""
    return f"{int(round(float(v))):,}"


def rounded(values, digits=1):
    return np.round(np.asarray(values, float), digits).tolist()


def hour_text(h):
    return f"{int(h)}:00 to {(int(h) + 1) % 24}:00"


def day_long(d):
    return d.strftime("%-d %B %Y")


def day_short(d):
    return d.strftime("%a %-d %b %Y")


def read(folder, name):
    return json.loads((Path(folder) / f"{name}.json").read_text())


def write(name, data, facts, folder=DATA):
    """What a page draws, and every number it prints."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (Path(folder) / f"{name}.facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1))
    print(f"{name}: {len(json.dumps(data, ensure_ascii=False)) // 1000} kB, {len(facts)} numbers")
