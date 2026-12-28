"""Sudden crowds: a stand that is quiet for weeks and then full for three hours was part of something.

    python -m bikelab.crowds helsinki --data data --context context --out results

First every stand and hour is compared with the same weekday and hour in the weeks around it. The strongest
surprises were then looked up by hand. DIARY holds the ones with a known reason.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import trips as T
from .exposure import street_lines
from .geo import haversine
from .util import clean_json

WEEKS = (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)

DIARY = {
    "helsinki": [
        {
            "key": "picnic",
            "from": "2024-05-01 08:00",
            "hours": 14,
            "way": "in",
            "stands": ["Kaivopuisto", "Laivasillankatu", "Ehrenströmintie"],
            "weeks": (2, 3, 4, 5),
        },  # the season opens in April, so only later weeks are a fair measure
        {
            "key": "gold",
            "from": "2019-05-26 18:00",
            "hours": 11,
            "way": "in",
            "stands": ["Eteläesplanadi", "Senaatintori"],
        },
        {
            "key": "moon",
            "from": "2018-07-27 17:00",
            "hours": 11,
            "way": "out",
            "stands": [
                "Hernesaarenranta",
                "Kaivopuisto",
                "Ehrenströmintie",
                "Liisanpuistikko",
                "Hietaniemenkatu",
                "Isoisänsilta",
            ],
        },
        {
            "key": "flow",
            "from": "2019-08-10 12:00",
            "hours": 16,
            "way": "both",
            "stands": ["Lintulahdenkatu", "Vilhonvuorenkatu"],
        },
        {
            "key": "stadium",
            "from": "2024-07-28 14:00",
            "hours": 12,
            "way": "both",
            "stands": ["Ooppera", "Olympiastadion"],
        },
        {"key": "rave", "from": "2020-08-01 19:00", "hours": 13, "way": "out", "stands": ["Isoisänsilta"]},
    ]
}

YEARLY = {
    "helsinki": {
        "picnic": {
            "way": "in",
            "hours": (10, 18),
            "days": 1,
            "stands": ["Kaivopuisto", "Laivasillankatu", "Ehrenströmintie"],
            "dates": {y: f"{y}-05-01" for y in range(2018, 2026)},
        },
        "flow": {
            "way": "in",
            "hours": (13, 24),
            "days": 3,
            "stands": ["Lintulahdenkatu", "Vilhonvuorenkatu"],
            "dates": {
                2018: "2018-08-10",
                2019: "2019-08-09",
                2020: "2020-08-14",
                2021: "2021-08-13",
                2022: "2022-08-12",
                2023: "2023-08-11",
                2024: "2024-08-09",
                2025: "2025-08-08",
            },
        },
    }
}

# The Kallio Block Party moves every year. The first Saturday of August, noon to ten in the evening.
PARTY = {
    "helsinki": {
        "center": (60.1862, 24.9510),
        "metres": 1500,
        "dates": ["2017-08-05", "2018-08-04", "2019-08-03", "2022-08-06", "2023-08-05", "2024-08-03", "2025-08-02"],
    }
}


def cubes(trips, n):
    """Departures and arrivals of every stand in every hour since the first day."""
    first = int(trips["t"].min() // 86400)
    hours = (int(trips["t"].max() // 86400) - first + 1) * 24
    h = (trips["t"].to_numpy() // 3600 - first * 24).astype("int64")
    f = lambda c: (
        np.bincount(trips[c].to_numpy("int64") * hours + h, minlength=n * hours).reshape(n, hours).astype("int32")
    )
    return first, f("o"), f("d")


def find(x, first, floor=70, times=3.5, window=3):
    """Windows of a few hours with far more rides than the same hours of the ten weeks around."""
    c = np.cumsum(np.pad(x, ((0, 0), (1, 0))), axis=1)
    s = c[:, window:] - c[:, :-window]
    out = []
    for i in range(len(s)):
        h = np.flatnonzero(s[i] >= floor)
        if len(h):
            usual = np.median([s[i][np.clip(h + 168 * k, 0, s.shape[1] - 1)] for k in WEEKS], axis=0)
            ok = ((s[i][h] + 1) / (usual + 4) >= times) & (usual >= 1)
            out += [(i, int(a) // 24 + first, int(a) % 24, int(s[i][a]), float(u)) for a, u in zip(h[ok], usual[ok])]
    f = pd.DataFrame(out, columns=["sid", "day", "hour", "n", "usual"])
    f["score"] = (f["n"] - f["usual"]) / np.sqrt(f["usual"] + 5)
    return f.sort_values("score", ascending=False).drop_duplicates(["sid", "day"]).reset_index(drop=True)


def around(x, sids, start, hours, weeks=WEEKS):
    """Rides per hour at a few stands and the median of the same hours in other weeks."""
    y = x[sids].sum(axis=0)
    return y[start : start + hours].tolist(), np.median(
        [y[start + 168 * k : start + 168 * k + hours] for k in weeks], axis=0
    ).tolist()


def run(key, data):
    trips, st = T.load(Path(data) / key)
    names = st["name"].str.strip()
    first, dep, arr = cubes(trips, len(st))
    del trips
    way = {"in": arr, "out": dep, "both": arr + dep}
    ids = lambda q: np.flatnonzero(names.isin(q))
    at = lambda s: int((pd.Timestamp(s) - pd.Timestamp(0)) // pd.Timedelta(hours=1)) - first * 24
    out = {"diary": {}, "yearly": {}, "party": []}
    for e in DIARY.get(key, []):
        n, usual = around(way[e["way"]], ids(e["stands"]), at(e["from"]), e["hours"], e.get("weeks", WEEKS))
        out["diary"][e["key"]] = {**e, "trips": n, "usual": usual}
    for k, e in YEARLY.get(key, {}).items():
        a, b = e["hours"]
        y = way[e["way"]][ids(e["stands"])].sum(axis=0)
        total = lambda s: int(sum(y[s + 24 * d + a : s + 24 * d + b].sum() for d in range(e["days"])))
        rows = []
        for year, date in e["dates"].items():
            s = at(date)
            rows.append(
                {
                    "year": year,
                    "trips": total(s),
                    "usual": float(
                        np.median([total(s + 168 * j) for j in ((2, 3, 4, 5) if k == "picnic" else (-3, -2, 2, 3))])
                    ),
                }
            )
        out["yearly"][k] = rows
    p = PARTY.get(key)
    if p:
        near = np.flatnonzero(haversine(st["lat"], st["lon"], *p["center"]) < p["metres"])
        for date in p["dates"]:
            s = at(date) + 12
            tot = lambda q: arr[near, q : q + 10].sum(axis=1)
            n, usual = tot(s), np.median([tot(s + 168 * j) for j in (-4, -3, -2, 2, 3, 4)], axis=0)
            out["party"].append(
                {"date": date, "stands": [[int(i), int(a), float(b)] for i, a, b in zip(near, n, usual) if a or b]}
            )
    top = (
        pd.concat([find(arr, first).assign(way="in"), find(dep, first).assign(way="out")])
        .sort_values("score", ascending=False)
        .head(400)
    )
    top["date"] = pd.to_datetime(top["day"] * 86400, unit="s").dt.strftime("%Y-%m-%d")
    out["found"] = top.assign(name=top["sid"].map(names))[["name", "date", "hour", "way", "n", "usual"]].to_dict(
        "records"
    )
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    for c in a.city:
        (Path(a.out) / f"crowds_{c}.json").write_text(
            json.dumps(clean_json(run(c, a.data)), ensure_ascii=False, separators=(",", ":"))
        )
        if c in PARTY:
            (Path(a.out) / f"party_{c}.json").write_text(
                json.dumps(street_lines(c, a.context, *PARTY[c]["center"], 1450), separators=(",", ":"))
            )
