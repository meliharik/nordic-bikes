"""One real day of rides as drawable lines, small enough for a web page.

Only Tartu published GPS. Elsewhere the line between two stations is the route a careful cyclist would pick on
the street map: a little longer than the shortest one if that avoids main roads and climbs.

    python -m bikelab.exposure oslo --data data --context context --out results
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import streets as S
from .cities import CITIES
from .geo import to_xy
from .util import read_json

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


def day(key, trips, stations, folder, start, hours=24, cap=6000, tol=9.0, paths=None):
    """Rides that begin in the window, as [start in seconds, length in seconds, line, from, to]."""
    a = _seconds(start)
    x = trips[
        (trips["t"] >= a) & (trips["t"] < a + hours * 3600) & (trips["o"] != trips["d"]) & (trips["dur"] < 2 * 3600)
    ]
    total = len(x)
    if paths is not None:
        x = x[x.index.isin(paths["trip"])]
    if len(x) > cap:
        x = x.sample(cap, random_state=1)
    x = x.sort_values("t")
    st = S.load_streets(folder, key, walkable=paths is not None)
    lines, ix, rows = [], {}, []
    if paths is not None:
        where = {int(t): k for k, t in enumerate(paths["trip"])}
        for t, r in x.iterrows():
            k = where[int(t)]
            xy = st.xy[paths["nodes"][paths["start"][k] : paths["start"][k + 1]]]
            lines.append(encode(xy[simplify(xy, tol)]))
            rows.append([int(r["t"]) - a, int(r["dur"]), len(lines) - 1, int(r["o"]), int(r["d"])])
    else:
        need = np.unique(x["o"])
        la, lo = stations["lat"].to_numpy(), stations["lon"].to_numpy()
        _, node, trees = S.routes_between(st, la, lo)
        for r in x[["t", "dur", "o", "d"]].itertuples(index=False):
            p = (int(r.o), int(r.d))
            if p not in ix:
                q = np.array(S.path_nodes(trees[p[0]], node[p[1]]))
                xy = st.xy[q]
                ix[p] = len(lines)
                lines.append(encode(xy[simplify(xy, tol)]) if len(q) > 1 else "")
            if lines[ix[p]]:
                rows.append([int(r.t) - a, int(r.dur), ix[p], p[0], p[1]])
        del need
    return {
        "city": key,
        "start": start,
        "hours": hours,
        "total": int(total),
        "shown": len(rows),
        "grid": GRID,
        "center": CITIES[key].center,
        "gps": paths is not None,
        "lines": lines,
        "trips": np.array(rows).ravel().tolist(),
    }


def shoreline(key, folder, min_area=50_000, tol=18.0, box=None):
    """Lakes, rivers and the sea, simplified, for a little orientation on a black page."""
    o = read_json(folder, f"osm_{key}")
    out = []
    for _, _, rings in o["water"]:
        for _, g in rings:
            p = np.array(g, float).reshape(-1, 2)[:, ::-1] / 1e5
            if len(p) < 4:
                continue
            xy = np.column_stack(to_xy(p[:, 0], p[:, 1], *CITIES[key].center))
            closed = np.hypot(*(xy[0] - xy[-1])) < 5
            area = abs(np.dot(xy[:-1, 0], xy[1:, 1]) - np.dot(xy[1:, 0], xy[:-1, 1])) / 2 if closed else 1e9
            if area < min_area:
                continue
            q = xy[simplify(xy, tol)]
            if len(q) > 3 or not closed:
                out.append(encode(q))
    return out


def street_lines(key, folder, lat, lon, metres, tol=6.0):
    """All rideable streets around a point, joined by way, as a quiet background for a small map."""
    st = S.load_streets(folder, key)
    x, y = (float(v) for v in to_xy(lat, lon, *CITIES[key].center))
    near = np.hypot(st.xy[:, 0] - x, st.xy[:, 1] - y) < metres
    e = np.flatnonzero(near[st.u] & near[st.v])
    e = e[np.lexsort((e, st.way[e]))]
    out, main, cur = [], [], None
    for i in e:
        if cur and cur[0] == st.way[i] and cur[1][-1] == st.u[i]:
            cur[1].append(int(st.v[i]))
        else:
            cur = (st.way[i], [int(st.u[i]), int(st.v[i])])
            out.append(cur[1])
            main.append(int(st.stress[i] >= 3))
    return {"lines": [encode(st.xy[q][simplify(st.xy[q], tol)]) for q in out], "main": main}


DAY = {
    "oslo": "2026-07-11 06:00",
    "bergen": "2020-06-18 05:00",
    "trondheim": "2019-08-27 05:00",
    "helsinki": "2019-06-06 04:00",
    "tartu": "2019-07-26 05:00",
}


if __name__ == "__main__":
    import argparse

    from . import trips as T

    a = argparse.ArgumentParser(
        description="Write one day of rides and the shoreline of each city for the drawing at the top of the pages."
    )
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    for k in a.city:
        first = DAY[k][:10]
        trips, stations = T.load(Path(a.data) / k, first, str(pd.Timestamp(first) + pd.Timedelta(days=1)))
        paths = Path(a.data) / k / "paths.npz"
        if k == "tartu":  # the paths point at row numbers of the full table
            trips, stations = T.load(Path(a.data) / k)
        out = day(
            k, trips, stations, a.context, DAY[k], cap=6500, paths=dict(np.load(paths)) if paths.exists() else None
        )
        (Path(a.out) / f"day_{k}.json").write_text(json.dumps(out, separators=(",", ":")))
        (Path(a.out) / f"water_{k}.json").write_text(json.dumps(shoreline(k, a.context), separators=(",", ":")))
        print(k, DAY[k], out["shown"], "of", out["total"], "rides")
