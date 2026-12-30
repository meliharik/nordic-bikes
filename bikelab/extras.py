"""The questions that go beyond the standard set: outages, football nights, price rules, strikes, the value of streets.

    python -m bikelab.extras oslo bergen trondheim --data data --context context --out results

Some questions make sense in one city only. The rest runs everywhere.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from . import (
    context as C,
    eta,
    flows,
    forecast as F,
    newcomers as N,
    places as P,
    stories,
    streets as S,
    trips as T,
    twograph as G,
    weather_model as W,
)
from .cities import CITIES
from .geo import haversine, to_xy
from .pipeline import RECENT, between
from .util import clean_json

LEFT = (2019, 2023)  # which rides disappeared between these two years
LIMIT = {
    "trondheim": (2024, 2025, 30, 60),
    "helsinki": (2023, 2024, 30, 60),
}  # before, after, old and new included minutes
STRIKE = {
    "helsinki": {
        "days": ["2021-09-16", "2021-09-17"],
        "week": [f"2021-09-{d}" for d in range(13, 22)],
        "normal": [f"2021-09-{d}" for d in ("01", "02", "03", "08", "09", "10", "14", "15", "21", "22", "23", "24")],
    }
}


def bike_kinds(r, routes, st):
    """Electric against regular bikes on the same hills in the same weeks. Only Tartu had both."""
    out = {}
    for kind, g in r.groupby("kind"):
        x = g[g["o"] != g["d"]]
        M = routes["metres"][x["o"], x["d"]]
        up, down = routes["up"][x["o"], x["d"]], routes["down"][x["o"], x["d"]]
        hill = flows.hill_balance(g, st, min_trips=150)
        out[kind] = {
            "trips": int(len(g)),
            "median_min": float(g["dur"].median() / 60),
            "median_km": float(np.median(M) / 1000),
            "speed": float(np.median(M / x["dur"].to_numpy() * 3.6)),
            "round": float((g["o"] == g["d"]).mean() * 100),
            "hill": {a: b for a, b in hill.items() if a != "dots"},
            "climb": flows.hill_speed(g, st, min_trips=8),
            "uphill_share": float((up > down + 5).mean() * 100),
            "downhill_share": float((down > up + 5).mean() * 100),
        }
    return out


def strike(trips, km, ctx, key, silent):
    q = STRIKE[key]
    out = stories.against(trips, km, q["days"], q["normal"])
    f = W.daily_frame(trips, C.daily_weather(C.hourly_weather(ctx, key)))
    f = f[~f["day"].isin(silent["days"])].reset_index(drop=True)
    return {**out, "week": W.on_dates(f, W.fit(f), q["week"])}


def without_a_past(key, r, st, routes, ctx):
    """How well can a stand be guessed that the model has never seen, and do its streets help?"""
    n = len(st)
    dep, arr = np.bincount(r["o"], minlength=n), np.bincount(r["d"], minlength=n)
    days = r.groupby("o")["day"].nunique().reindex(range(n)).fillna(0).to_numpy()
    st["per_day"] = (dep + arr) / 2 / np.maximum(1, days)
    st["active"] = days >= min(60, 0.3 * r["day"].nunique())
    center = np.average(np.column_stack([st["lat"], st["lon"]]), axis=0, weights=dep + 1e-9)
    feats = P.station_features(st, ctx, key)
    feats["center"], feats["elev"] = haversine(st["lat"], st["lon"], *center), st["elev"]
    sm = S.load_streets(ctx, key)
    node = cKDTree(sm.xy).query(np.column_stack(to_xy(st["lat"], st["lon"], *CITIES[key].center)))[1]
    ok, f, y = N.table(st, feats, routes, sm, node)
    return ok, f, N.value_of_streets(f, y)


def run(key, data, ctx, log=print):
    t0 = time.time()
    say = lambda s: log(f"  {key}: {s} ({time.time() - t0:.0f} s)")
    trips, st = T.load(Path(data) / key)
    n = len(st)
    routes = dict(np.load(Path(data) / key / "routes.npz"))
    km = routes["metres"] / 1000
    r = between(trips, *RECENT[key])
    years = set(trips["year"].unique().tolist())
    out = {"silent": stories.silent_hours(trips)}
    if key == "oslo":
        out["matches"] = stories.match_nights(trips)
    if CITIES[key].country == "NO":
        out["may17"] = stories.same_date(trips, 5, 17)
    if years >= set(LEFT):
        out["left"] = stories.what_left(trips, km, *LEFT, st)
    if key in LIMIT:
        out["limit"] = stories.limit_change(trips, *LIMIT[key])
    if key != "tartu":
        out["term"] = stories.term_start(trips, [y for y in range(2021, 2027) if y in years])
    if key == "helsinki":
        out["rail"] = stories.rail_ends(r, st, ctx, key)
    if key in STRIKE:
        out["strike"] = strike(trips, km, ctx, key, out["silent"])
    say("stories")
    out["wandering"] = stories.wandering(r, routes, n, groups=("member", "kind") if key == "tartu" else ())
    out["eta"] = eta.run(trips, routes, C.hourly_weather(ctx, key), n, key)
    if key == "tartu":
        out["kinds"] = bike_kinds(r, routes, st)
    say("ride times")

    ok, f, out["newcomer"] = without_a_past(key, r, st, routes, ctx)
    say("stands without a past")
    if key != "tartu":
        out["rain_streets"] = N.rain_and_streets(G.Batches(F.panel(key, data, ctx)), f, ok)
        say("streets in the rain")
    return clean_json(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for c in a.city:
        (Path(a.out) / f"extras_{c}.json").write_text(json.dumps(run(c, a.data, a.context), ensure_ascii=False))
