"""Small helpers for everything that makes page data: numbers as short text, and numbers as people read them."""

import csv
import json
import shutil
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


def drawn(values):
    """Numbers for a drawing: precise enough that the label under a bar rounds to the same number as the text beside it."""
    return np.round(np.asarray(values, float), 2).tolist()


def tidy(rows):
    """Rows of a table with one decimal."""
    return [[round(v, 1) if isinstance(v, float) else v for v in row] for row in rows]


def hour_text(h):
    return f"{int(h)}:00 to {(int(h) + 1) % 24}:00"


def day_long(d):
    return d.strftime("%-d %B %Y")


def day_short(d):
    return d.strftime("%a %-d %b %Y")


def read(folder, name):
    return json.loads((Path(folder) / f"{name}.json").read_text())


def write(name, data, facts, folder=DATA, tables=None):
    """What a page draws, every number it prints, and the table behind each drawing for everybody who wants to check."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (Path(folder) / f"{name}.facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1))
    place = Path(folder) / name
    shutil.rmtree(place, ignore_errors=True)
    place.mkdir()
    for scene, (head, rows) in (tables or {}).items():
        with open(place / f"{scene}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(head)
            w.writerows(rows)
    size = len(json.dumps(data, ensure_ascii=False)) // 1000
    print(f"{name}: {size} kB, {len(facts)} numbers, {len(tables or {})} tables")


def likely(lo, hi, digits=0):
    """A range as people read it, the smaller number first: 22 to 31"""
    a, b = sorted((abs(lo), abs(hi))) if lo * hi > 0 else (lo, hi)
    return " to ".join(f"{round(v, digits) + 0.0:.{digits}f}".replace("-", "−") for v in (a, b))
