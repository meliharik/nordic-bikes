"""Download and clean the official open data.

    python -m bikelab.sources norway data/
    python -m bikelab.sources helsinki data/

Urban Sharing publishes one CSV per month for Oslo, Bergen and Trondheim. HSL does the same for Helsinki
and Espoo. Both are read month by month so that memory use stays low.
"""

import io
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from . import trips as T
from .cities import CITIES

URBAN = "https://data.urbansharing.com/{site}/trips/v1/{y}/{m:02d}.csv"
SITES = {
    "oslo": ("oslobysykkel.no", (2019, 4)),
    "bergen": ("bergenbysykkel.no", (2018, 6)),
    "trondheim": ("trondheimbysykkel.no", (2018, 5)),
}
HSL = "https://dev.hsl.fi/citybikes/od-trips-{y}/{y}-{m:02d}.csv"
HSL_STATIONS = "https://opendata.arcgis.com/datasets/726277c507ef4914b0aec3cbcfcbfafc_0.csv"
HSL_FEED = "https://gbfs.theta.fifteen.eu/gbfs/3.0/helsinki/en/station_information.json"
UNKNOWN = -1


def fetch(url):
    """Return the body, or None when the month was never published (Trondheim closes in winter)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bikelab"}), timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return None
        raise


def parse_urban(body):
    """One Urban Sharing month: trips in UTC plus the stations seen in it."""
    c = pd.read_csv(io.BytesIO(body), dtype={"start_station_id": str, "end_station_id": str})
    utc = pd.to_datetime(c["started_at"].str[:19], format="%Y-%m-%d %H:%M:%S")
    x = pd.DataFrame(
        {
            "utc": (utc - pd.Timestamp(0)) // pd.Timedelta(seconds=1),
            "dur": c["duration"].astype("int64"),
            "a": c["start_station_id"],
            "b": c["end_station_id"],
        }
    )
    s = pd.concat(
        [
            c[[f"{p}_station_{k}" for k in ("id", "name", "description", "latitude", "longitude")]].set_axis(
                ["id", "name", "about", "lat", "lon"], axis=1
            )
            for p in ("start", "end")
        ]
    ).drop_duplicates("id")
    return x, s


def parse_hsl(body):
    """One HSL month: trips in local time, with the distance the bike measured."""
    c = pd.read_csv(io.BytesIO(body), dtype={"Departure station id": str, "Return station id": str})
    c.columns = [k.strip().lstrip("\ufeff") for k in c.columns]
    t = pd.to_datetime(c["Departure"], format="ISO8601")
    num = lambda k: pd.to_numeric(c[k], errors="coerce").fillna(-1).astype("int64")
    x = pd.DataFrame(
        {
            "t": (t - pd.Timestamp(0)) // pd.Timedelta(seconds=1),
            "dur": num("Duration (sec.)"),
            "dist": num("Covered distance (m)"),
            "a": c["Departure station id"],
            "b": c["Return station id"],
        }
    )
    gap = x["dur"] < 0  # the file of October 2021 has an empty duration column, but both time stamps
    if gap.any():
        end = pd.to_datetime(c.loc[gap, "Return"], format="ISO8601")
        x.loc[gap, "dur"] = ((end - t[gap]) // pd.Timedelta(seconds=1)).clip(lower=0).astype("int64")
    s = pd.concat(
        [
            c[["Departure station id", "Departure station name"]].set_axis(["id", "name"], axis=1),
            c[["Return station id", "Return station name"]].set_axis(["id", "name"], axis=1),
        ]
    ).drop_duplicates("id")
    return x, s


def station_table(stations, key):
    """Stations inside the city, in a fixed order that gives every trip file the same numbering."""
    south, west, north, east = CITIES[key].bbox
    s = stations.drop_duplicates("id", keep="last")
    s = s[s["lat"].between(south, north) & s["lon"].between(west, east)].sort_values("id").reset_index(drop=True)
    s.insert(1, "sid", np.arange(len(s)))
    return s


def clean(raw, stations, rep, false_start=180, longest=3 * 3600):
    """Shared cleaning for one chunk. `raw` holds t, utc, dur, a, b (station ids) and maybe dist."""

    def note(k, v):
        rep[k] = rep.get(k, 0) + int(v)

    note("rows published", len(raw))
    idx = dict(zip(stations["id"], stations["sid"]))

    def number(c):
        c = c.astype("category")
        m = np.array([idx.get(k, UNKNOWN) for k in c.cat.categories] + [UNKNOWN], "int16")
        return m[c.cat.codes.to_numpy()]

    x = pd.DataFrame(
        {
            "t": raw["t"].to_numpy("int64"),
            "utc": raw["utc"].to_numpy("int64"),
            "dur": raw["dur"].to_numpy("int32"),
            "o": number(raw["a"]),
            "d": number(raw["b"]),
        }
    )
    if "dist" in raw:
        x["dist"] = raw["dist"].to_numpy("int32")
    n = len(x)
    x = x.drop_duplicates([c for c in x.columns if c != "utc"])
    note("exact duplicates", n - len(x))
    known = (x["o"] >= 0) & (x["d"] >= 0)
    note("unknown, test or out of town station", (~known).sum())
    x = x[known]
    same = x["o"] == x["d"]
    fs = (same & (x["dur"] < false_start)) | (x["dur"] < 60)
    if "dist" in x:
        fs |= same & (x["dist"] >= 0) & (x["dist"] < 10)
    note("false starts", fs.sum())
    x = x[~fs]
    long = x["dur"] > longest
    note("longer than three hours", long.sum())
    x = x[~long].sort_values("utc", kind="stable").reset_index(drop=True)
    note("trips kept", len(x))
    return x


def hsl_positions(names):
    """Positions come from two HSL files: the open data list and the live feed, which knows the newest stations.

    The 2016 pilot used letter codes. Those stations are matched to the later network by name.
    """
    p = pd.read_csv(io.BytesIO(fetch(HSL_STATIONS)), dtype={"ID": str})
    pos = {i.zfill(3): (y, x) for i, x, y in zip(p["ID"], p["x"], p["y"])}
    for s in json.loads(fetch(HSL_FEED))["data"]["stations"]:
        pos.setdefault(s["station_id"], (s["lat"], s["lon"]))
    key = lambda n: re.sub(r"[^a-zåäö]", "", str(n).lower())
    by_name = {key(n): pos[i] for i, n in zip(names["id"], names["name"]) if i in pos}
    for i, n in zip(names["id"], names["name"]):
        if i not in pos and key(n) in by_name:
            pos[i] = by_name[key(n)]
    names = names[names["id"].isin(pos)].copy()
    names["lat"], names["lon"] = zip(*(pos[i] for i in names["id"]))
    return names


def build_urban(key, out, last=None):
    site, (y, m) = SITES[key]
    end = pd.Timestamp(last) if last else pd.Timestamp.now()
    parts, st = [], []
    while (y, m) <= (end.year, end.month):
        body = fetch(URBAN.format(site=site, y=y, m=m))
        if body:
            x, s = parse_urban(body)
            parts.append(x)
            st.append(s)
            print(key, y, m, len(x))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    stations, rep, done = station_table(pd.concat(st), key), {}, []
    for raw in parts:
        raw["t"] = np.asarray(T.utc_to_local(raw["utc"], CITIES[key].tz))
        done.append(clean(raw, stations, rep))
    T.save(pd.concat(done, ignore_index=True), stations, Path(out) / key, rep)
    print(rep)


def build_helsinki(out, years=range(2016, pd.Timestamp.now().year + 1)):
    parts, st = [], []
    for y in years:
        for m in range(3, 12):
            body = fetch(HSL.format(y=y, m=m))
            if body:
                x, s = parse_hsl(body)
                parts.append(x)
                st.append(s)
                print("helsinki", y, m, len(x))
    stations = station_table(hsl_positions(pd.concat(st).drop_duplicates("id", keep="last")), "helsinki")
    rep, done = {}, []
    for raw in parts:
        raw["utc"] = np.asarray(T.local_to_utc(raw["t"], CITIES["helsinki"].tz))
        done.append(clean(raw, stations, rep))
    T.save(pd.concat(done, ignore_index=True), stations, Path(out) / "helsinki", rep)
    print(rep)


if __name__ == "__main__":
    what, folder = sys.argv[1], sys.argv[2]
    for k in SITES if what == "norway" else [what]:
        build_helsinki(folder) if k == "helsinki" else build_urban(k, folder)
