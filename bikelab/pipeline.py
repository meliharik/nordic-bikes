"""Run every descriptive and explanatory analysis for one city and write the numbers to JSON.

python -m bikelab.pipeline oslo --data data --context context --out results
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import context as C, describe as D, flows as F, places as P, stories, trips as T, weather_model as W
from .cities import CITIES
from .geo import haversine
from .util import clean_json

RECENT = {
    "oslo": ("2025-04-01", "2026-10-31"),
    "bergen": ("2024-04-01", "2026-10-31"),
    "trondheim": ("2025-04-01", "2026-10-31"),
    "helsinki": ("2024-04-01", "2025-10-31"),
    "tartu": ("2019-07-01", "2019-07-31"),
}


def between(trips, a, b):
    day = lambda s: int((pd.Timestamp(s) - pd.Timestamp(0)).days)
    return trips[(trips["day"] >= day(a)) & (trips["day"] <= day(b))]


def run(key, data, ctx, log=print):
    t0 = time.time()
    step = lambda s: log(f"  {key}: {s} ({time.time() - t0:.0f} s)")
    trips, st = T.load(Path(data) / key)
    n = len(st)
    routes = dict(np.load(Path(data) / key / "routes.npz"))
    hourly = C.hourly_weather(ctx, key)
    daily = C.daily_weather(hourly)
    out = {
        "city": key,
        "name": CITIES[key].name,
        "cleaning": json.loads((Path(data) / key / "cleaning.json").read_text()),
    }

    out["overview"] = D.overview(trips, st)
    out["years"] = D.by_year(trips)
    out["months"] = D.month_matrix(trips)
    out["week"] = D.week_matrix(trips)
    out["profiles"] = D.day_profiles(trips)
    out["yearly_profiles"] = D.yearly_profiles(trips)
    out["daily"] = D.daily_series(trips)
    out["durations"] = D.duration_shape(trips)
    out["limits"] = {str(k): D.limit_bunching(trips, k) for k in (30, 45, 60)}
    out["round"] = D.round_trips(trips)
    step("counted")

    out["silent"] = stories.silent_hours(trips)
    f = W.daily_frame(trips, daily)
    f = f[~f["day"].isin(out["silent"]["days"])].reset_index(drop=True)  # days with an outage say nothing about riders
    if len(f) > 200:
        m = W.fit(f)
        kn = m["knots"]
        rng = lambda v, a, b, k: np.round(np.linspace(a, b, k), 2)
        out["weather"] = {
            "days": int(len(f)),
            "explained": W.explained(f, m),
            "temp": W.effect_curve(m, "temp", rng("temp", kn["temp"]["lo"], kn["temp"]["hi"], 40), 15.0),
            "rain": W.effect_curve(m, "rain", rng("rain", 0, kn["rain"]["hi"], 30), 0.0),
            "wind": W.effect_curve(m, "wind", rng("wind", kn["wind"]["lo"], kn["wind"]["hi"], 30), 10.0),
            "snow_5cm": W.linear_effect(m, "fresh_snow", 5),
            "cloud": W.linear_effect(m, "cloud", 100),
            "day_off": W.linear_effect(m, "day_off", 1),
            "away": W.linear_effect(m, "away", 1),
            "dow": [0.0] + [W.linear_effect(m, f"dow_{d}")[0] for d in range(1, 7)],
        }
        out["weather"] |= W.normal_years(trips, daily, m)
        lo, hi, _ = W.odd_days(f, m)
        out["odd_days"] = {"quiet": lo, "busy": hi}
        hol = C.holiday_table(CITIES[key].country, sorted(trips["year"].unique().tolist()))
        out["holidays"] = W.holiday_effects(f, W.fit(f, drop=("day_off",)), hol)
        step("weather model")
    out["rain"] = W.rain_by_moment(trips, hourly)
    step("rain by hour")

    a, b = RECENT[key]
    r = between(trips, a, b)
    span = r["day"].nunique()
    dep, arr = np.bincount(r["o"], minlength=n), np.bincount(r["d"], minlength=n)
    active_days = r.groupby("o")["day"].nunique().reindex(range(n)).fillna(0).to_numpy()
    st["per_day"] = (dep + arr) / 2 / np.maximum(1, active_days)
    st["active"] = active_days >= min(60, 0.3 * span)
    cen = np.average(np.column_stack([st["lat"], st["lon"]]), axis=0, weights=dep + 1e-9)
    st["center"] = haversine(st["lat"], st["lon"], *cen)
    feats = P.station_features(st, ctx, key)
    feats["center"], feats["elev"] = st["center"], st["elev"]
    ok = st["active"] & (st["per_day"] > 0.5)
    use = [c for c in feats.columns if feats.loc[ok, c].std() > 0]
    out["demand"], surprise = P.explain_demand(feats[ok].assign(y=st.loc[ok, "per_day"]), "y", use)
    s = st[ok].assign(ratio=surprise)
    out["demand"]["over"] = s.nlargest(8, "ratio")[["name", "sid", "per_day", "ratio"]].to_dict("records")
    out["demand"]["under"] = s.nsmallest(8, "ratio")[["name", "sid", "per_day", "ratio"]].to_dict("records")
    few = min(400, 0.002 * len(r))
    # five groups show the details of a city. three are the most that two halves of the weeks agree on in every city
    lab, groups, sil = P.station_types(r, n, min_trips=few)
    st["kind"], three, _ = P.station_types(r, n, k=3, min_trips=few)
    for some, of in ((groups, lab), (three, st["kind"])):
        for g in some:
            mm = of == g["id"]
            g["around"] = {c: float(feats.loc[mm, c].mean()) for c in feats.columns}
            g["examples"] = st[mm].nlargest(5, "per_day")["name"].tolist()
    out["types"] = {"groups": groups, "silhouette": sil}
    out["kinds"] = {"groups": three, "silhouette": sil, "halves_agree": P.halves_agree(r, n, few)}
    step("stations")

    Tm = F.od_matrix(r, n)
    dist = routes["metres"] / 1000
    k = [0.5, 1.0, 1.5, 2.5, 4.0]
    seg = (
        [np.minimum(dist, k[0])]
        + [np.clip(dist - lo, 0, hi - lo) for lo, hi in zip(k[:-1], k[1:])]
        + [np.maximum(0, dist - k[-1])]
    )
    # Uphill minus downhill is the height gap of the two stations, which the station sizes already absorb.
    # What a gravity model can see is how hilly the road is, so climb and descent enter as one number.
    X = np.stack(seg + [(routes["up"] + routes["down"]) / 10, routes["bike"], routes["main"]]).astype(float)
    names = [f"km_{i}" for i in range(len(seg))] + ["hilly_10m", "bike_share", "main_share"]
    g = F.gravity(Tm, X, names)
    curve = [
        [
            float(d),
            float(
                np.exp(
                    sum(
                        g["coef"][f"km_{i}"] * s0
                        for i, s0 in enumerate(
                            [min(d, k[0])]
                            + [min(max(d - lo, 0), hi - lo) for lo, hi in zip(k[:-1], k[1:])]
                            + [max(0, d - k[-1])]
                        )
                    )
                )
            ),
        ]
        for d in np.arange(0.3, 7.01, 0.1)
    ]
    top = max(c[1] for c in curve)
    out["gravity"] = {
        "coef": g["coef"],
        "se": g["se"],
        "explained": g["explained"],
        "curve": [[c[0], c[1] / top * 100] for c in curve],
    }
    out["hill_balance"] = F.hill_balance(r, st, min_trips=min(1500, 0.004 * len(r)))
    out["hill_speed"] = F.hill_speed(r, st)
    out["rebalancing"] = F.rebalancing(r, n)
    tide = F.tide(r, n)
    com, info = F.communities(Tm, st)
    out["communities"] = info
    op = F.openings(trips, st)
    out["openings"] = op
    big = [
        (int(i), int(j))
        for i, j in zip(*np.unravel_index(np.argsort(-(Tm * ~np.eye(n, dtype=bool)).ravel())[:15], (n, n)))
    ]
    out["top_routes"] = [
        {
            "from": st["name"].iloc[i],
            "to": st["name"].iloc[j],
            "a": i,
            "b": j,
            "trips": int(Tm[i, j]),
            "back": int(Tm[j, i]),
            "km": float(dist[i, j]),
            "climb": float(st["elev"].iloc[j] - st["elev"].iloc[i]),
        }
        for i, j in big
    ]
    step("flows")

    if CITIES[key].has_distance:
        out["ridden"] = ridden(r, st, routes)
    st["type"], st["community"], st["net"] = (
        lab,
        com,
        np.where(dep + arr > 0, (arr - dep) / np.maximum(1, dep + arr) * 100, 0),
    )
    rt = np.bincount(r["o"][(r["o"] == r["d"]).to_numpy()], minlength=n) / np.maximum(1, dep) * 100
    out["stations"] = [
        {
            "sid": int(i),
            "name": q["name"],
            "lat": round(q["lat"], 6),
            "lon": round(q["lon"], 6),
            "elev": q["elev"],
            "active": bool(q["active"]),
            "per_day": round(float(q["per_day"]), 2),
            "type": int(q["type"]),
            "kind": int(q["kind"]),
            "community": int(q["community"]),
            "net": round(float(q["net"]), 2),
            "round": round(float(rt[i]), 1),
            "tide": np.round(tide[i], 2).tolist(),
        }
        for i, q in st.iterrows()
    ]
    step("done")
    return clean_json(out), trips, st, feats


def ridden(r, st, routes):
    """What the bike's own odometer says: speed by hour, and how direct people ride."""
    x = r[(r["dist"] > 300) & (r["dur"] > 90)]
    v = x["dist"].to_numpy(float) / x["dur"].to_numpy(float) * 3.6
    ok = (v > 3) & (v < 35)
    x, v = x[ok], v[ok]
    we = x["dow"].to_numpy() >= 5
    h = x["hour"].to_numpy()
    base = routes["metres"][x["o"], x["d"]]
    other = (x["o"] != x["d"]).to_numpy() & (base > 400)
    ratio = x["dist"].to_numpy(float) / np.maximum(1, base)
    med = lambda m, a: [None if (m & (h == k)).sum() < 80 else float(np.median(a[m & (h == k)])) for k in range(24)]
    return {
        "speed_workday": med(~we, v),
        "speed_weekend": med(we, v),
        "detour_workday": med(~we & other, ratio),
        "detour_weekend": med(we & other, ratio),
        "median_speed": float(np.median(v)),
        "median_detour": float(np.median(ratio[other])),
        "direct_share": float((ratio[other] < 1.15).mean() * 100),
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for c in a.city:
        res, *_ = run(c, a.data, a.context)
        (Path(a.out) / f"{c}.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
