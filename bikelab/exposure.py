"""One real day of rides as drawable lines, small enough for a web page.

The data only knows where a ride starts and ends. The line between two stations is the route a careful cyclist would
pick on the street map: a little longer than the shortest one if that avoids main roads and climbs. Tartu published GPS
tracks, so its day is drawn from those, in tartu-bike-analysis.

    python -m bikelab.exposure oslo --data data --context context --out results
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import streets as S
from .cities import CITIES

GRID = 4.0  # metres per step of the encoded lines


def encode(xy):
    """Google's polyline idea on a metre grid: differences, zigzag, five bits per character."""
    q = np.round(np.asarray(xy) / GRID).astype(int)
    d = np.vstack([q[:1], np.diff(q, axis=0)])
    d = d[np.r_[True, np.abs(d[1:]).sum(1) > 0]]
    out = []
    for v in d.ravel().tolist():
        v = (v << 1) ^ (v >> 63)
        while v >= 32:
            out.append(chr((32 | (v & 31)) + 63))
            v >>= 5
        out.append(chr(v + 63))
    return "".join(out)


def simplify(xy, tol):
    """Douglas and Peucker, returning the indices to keep."""
    keep = np.zeros(len(xy), bool)
    keep[[0, -1]] = True
    stack = [(0, len(xy) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        p, d = xy[a + 1 : b] - xy[a], xy[b] - xy[a]
        L = np.hypot(*d)
        h = np.abs(d[0] * p[:, 1] - d[1] * p[:, 0]) / L if L > 0 else np.hypot(*p.T)
        k = int(h.argmax())
        if h[k] > tol:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.flatnonzero(keep)


def _seconds(s):
    return int((pd.Timestamp(s) - pd.Timestamp(0)) / pd.Timedelta(seconds=1))


def day(key, trips, stations, folder, start, hours=24, cap=6500, tol=9.0):
    """Rides that begin in the window, as [start in seconds, length in seconds, line, from, to]."""
    a = _seconds(start)
    x = trips[
        (trips["t"] >= a) & (trips["t"] < a + hours * 3600) & (trips["o"] != trips["d"]) & (trips["dur"] < 2 * 3600)
    ]
    total = len(x)
    if len(x) > cap:
        x = x.sample(cap, random_state=1)
    x = x.sort_values("t")
    st = S.load_streets(folder, key)
    _, node, trees = S.routes_between(st, stations["lat"].to_numpy(), stations["lon"].to_numpy())
    lines, ix, rows = [], {}, []
    for r in x[["t", "dur", "o", "d"]].itertuples(index=False):
        p = (int(r.o), int(r.d))
        if p not in ix:
            q = np.array(S.path_nodes(trees[p[0]], node[p[1]]))
            xy = st.xy[q]
            ix[p] = len(lines)
            lines.append(encode(xy[simplify(xy, tol)]) if len(q) > 1 else "")
        if lines[ix[p]]:
            rows.append([int(r.t) - a, int(r.dur), ix[p], p[0], p[1]])
    return {
        "city": key,
        "start": start,
        "hours": hours,
        "total": int(total),
        "shown": len(rows),
        "grid": GRID,
        "center": CITIES[key].center,
        "lines": lines,
        "trips": np.array(rows).ravel().tolist(),
    }


DAY = {
    "oslo": "2026-07-11 06:00",
    "bergen": "2020-06-18 05:00",
    "trondheim": "2019-08-27 05:00",
    "helsinki": "2019-06-06 04:00",
}


if __name__ == "__main__":
    import argparse

    from . import trips as T

    a = argparse.ArgumentParser(description="Write one day of rides in each city for the moving map of its page.")
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    for k in a.city:
        first = DAY[k][:10]
        trips, stations = T.load(Path(a.data) / k, first, str(pd.Timestamp(first) + pd.Timedelta(days=1)))
        out = day(k, trips, stations, a.context, DAY[k])
        (Path(a.out) / f"day_{k}.json").write_text(json.dumps(out, separators=(",", ":")))
        print(k, DAY[k], out["shown"], "of", out["total"], "rides")
