"""Smaller questions with sharp answers: silent hours, football nights, term start, scooters, price limits, wandering."""

import numpy as np
import pandas as pd

from .util import day_number

NORWAY_MATCHES = [  # kick off in Oslo time, sources are linked at the end of the Norway page
    ("Iraq", "2026-06-17 00:00", "4 : 1", 2.0),
    ("Senegal", "2026-06-23 02:00", "3 : 2", 2.0),
    ("France", "2026-06-26 21:00", "1 : 4", 2.0),
    ("Ivory Coast", "2026-06-30 19:00", "2 : 1", 2.0),
    ("Brazil", "2026-07-05 22:00", "2 : 1", 2.0),
    ("England", "2026-07-11 23:00", "1 : 2", 2.7),
]


def hourly(trips):
    d0, d1 = int(trips["day"].min()), int(trips["day"].max())
    k = (trips["day"].to_numpy("int64") - d0) * 24 + trips["hour"].to_numpy("int64")
    return d0, np.bincount(k, minlength=(d1 - d0 + 1) * 24).astype(float)


def match_nights(trips, matches=NORWAY_MATCHES, step=15):
    """Trips every quarter of an hour around each Norway match, next to the usual level for that clock time.

    The usual level is the median over the same days of the week in the round the clock season, without match days.
    """
    a, b = day_number("2026-06-11"), day_number("2026-08-10")
    x = trips[(trips["day"] >= a - 1) & (trips["day"] <= b)]
    q = (x["t"].to_numpy("int64") - (a - 1) * 86400) // (step * 60)
    per = 86400 // (step * 60)
    n = np.bincount(q, minlength=(b - a + 2) * per).astype(float)
    kick = [(pd.Timestamp(m[1]) - pd.Timestamp(0)) // pd.Timedelta(seconds=1) for m in matches]
    busy = {k // 86400 + j for k in kick for j in (-1, 0, 1)} | {day_number("2026-07-19"), day_number("2026-07-20")}
    out = []
    for m, k in zip(matches, kick):
        c = (k - (a - 1) * 86400) // (step * 60)
        i = np.arange(c - 4 * 60 // step, c + 6 * 60 // step)
        i = i[(i >= 0) & (i < len(n))]
        same = [i + 7 * per * w for w in range(-8, 9) if w]
        ok = [
            n[j]
            for j in same
            if j.min() >= per and j.max() < len(n) and not ({int(d) for d in j // per + a - 1} & busy)
        ]
        usual = np.median(ok, axis=0) if len(ok) >= 2 else np.full(len(i), np.nan)
        end = int(m[3] * 60 // step)
        z = c - i[0]
        after = n[c + end : c + end + 60 // step].sum()
        u = usual[z + end : z + end + 60 // step].sum()
        during, ud = n[c : c + end].sum(), usual[z : z + end].sum()
        out.append(
            {
                "opponent": m[0],
                "kick": m[1],
                "score": m[2],
                "hours": m[3],
                "step": step,
                "first": int(i[0] - c) * step,
                "trips": n[i].tolist(),
                "usual": np.round(usual, 1).tolist(),
                "weeks": len(ok),
                "after": float(after),
                "after_usual": float(u),
                "during": float(during),
                "during_usual": float(ud),
            }
        )
    return out


def silent_hours(trips, floor=12):
    """Open hours without a single trip although the neighbouring weeks had plenty: the feed or the system was down.

    A stray trip by a test bike does not count as life, so up to two trips in an hour still mean silence.
    """
    d0, n = hourly(trips)
    near = np.stack([np.roll(n, 168 * k) for k in (-3, -2, -1, 1, 2, 3)])
    exp = np.median(near, axis=0)
    exp[: 168 * 3], exp[-168 * 3 :] = 0, 0
    s = (n <= np.minimum(2, 0.05 * exp)) & (exp >= floor)
    e = np.flatnonzero(np.diff(np.r_[0, s.astype(int), 0]))
    runs = [(int(a), int(b)) for a, b in zip(e[::2], e[1::2]) if b - a >= 2]
    name = lambda h: pd.to_datetime((d0 * 24 + h) * 3600, unit="s").strftime("%Y-%m-%d %H:00")
    rows = [{"from": name(a), "hours": b - a, "missed": float(exp[a:b].sum())} for a, b in runs]
    days = sorted({(d0 * 24 + h) // 24 for a, b in runs for h in range(a, b)})
    return {
        "runs": len(rows),
        "hours": int(sum(r["hours"] for r in rows)),
        "missed": float(sum(r["missed"] for r in rows)),
        "longest": sorted(rows, key=lambda r: -r["missed"])[:12],
        "days": days,
    }


def term_start(trips, years):
    """Workday trips by week from early July to October, with the first week of August as 100."""
    x = trips[trips["year"].isin(years) & (trips["dow"] < 5)]
    d = x.groupby(["year", "day"]).size().reset_index(name="n")
    date = pd.to_datetime(d["day"], unit="D")
    d["week"] = (date.dt.dayofyear - 1) // 7
    w = d.groupby(["year", "week"])["n"].mean().unstack()
    w = w.loc[:, 26:40]
    base = w[[30, 31]].mean(axis=1)
    r = w.div(base, axis=0) * 100
    return {
        "weeks": [int(c) for c in r.columns],
        "index": r.median().round(1).tolist(),
        "years": [int(y) for y in r.index],
        "jump": float(r[[33, 34, 35]].mean(axis=1).median()),
    }


def what_left(trips, km, before, after, stations):
    """Which trips disappeared between two years: by distance, by hour, by day. Only stations open in both years count."""
    a, b = trips[trips["year"] == before], trips[trips["year"] == after]
    both = np.intersect1d(np.union1d(a["o"].unique(), a["d"].unique()), np.union1d(b["o"].unique(), b["d"].unique()))
    keep = np.zeros(len(stations), bool)
    keep[both] = True
    a, b = a[keep[a["o"]] & keep[a["d"]]], b[keep[b["o"]] & keep[b["d"]]]
    months = np.intersect1d(a["month"].unique(), b["month"].unique())
    a, b = a[a["month"].isin(months)], b[b["month"].isin(months)]
    edges = [0.001, 0.75, 1.25, 1.75, 2.5, 3.5, 5, 20]
    da, db = km[a["o"], a["d"]], km[b["o"], b["d"]]
    ha, hb = np.histogram(da, edges)[0], np.histogram(db, edges)[0]
    pct = lambda p, q: float((q / max(1, p) - 1) * 100)
    hour = lambda t, w: np.bincount(t.loc[(t["dow"] >= 5) == w, "hour"], minlength=24)
    return {
        "before": before,
        "after": after,
        "stations": int(keep.sum()),
        "all": pct(len(a), len(b)),
        "distance": [
            {"from": edges[i], "to": edges[i + 1], "change": pct(ha[i], hb[i]), "n": int(ha[i])} for i in range(len(ha))
        ],
        "workday": [pct(p, q) if p > 300 else None for p, q in zip(hour(a, False), hour(b, False))],
        "weekend": [pct(p, q) if p > 300 else None for p, q in zip(hour(a, True), hour(b, True))],
    }


def limit_change(trips, before, after, old, new):
    """What riders did when the included ride time changed: the shape of ride lengths in minutes, before and after."""
    out = {}
    for y in (before, after):
        m = trips.loc[(trips["year"] == y) & trips["month"].between(5, 9), "dur"].to_numpy() / 60
        h = np.histogram(m, np.arange(0, 91))[0] / len(m) * 100
        out[str(y)] = {
            "minutes": np.round(h, 4).tolist(),
            "median": float(np.median(m)),
            "over_old": float((m > old).mean() * 100),
            "between": float(((m > old) & (m <= new)).mean() * 100),
            "over_new": float((m > new).mean() * 100),
        }
    return out


def wandering(trips, routes, n, seed=0, cap=400_000, groups=()):
    """Split rides into direct and wandering ones by how much longer they take than the pair usually needs.

    A mixture of two bell curves on the log of time over expected time. Expected time comes from distance and
    climb of the cheapest route, fitted on medians, so a slow rider is not mistaken for a wanderer too easily.
    """
    from sklearn.linear_model import QuantileRegressor
    from sklearn.mixture import GaussianMixture

    x = trips[(trips["o"] != trips["d"]) & (trips["dur"] < 3 * 3600)]
    x = x.sample(min(cap, len(x)), random_state=seed)
    o, d = x["o"].to_numpy(), x["d"].to_numpy()
    M, up, down = routes["metres"][o, d], routes["up"][o, d], routes["down"][o, d]
    ok = np.isfinite(M) & (M > 250)
    x, M, up, down = x[ok], M[ok], up[ok], down[ok]
    y = np.log(x["dur"].to_numpy(float))
    A = np.column_stack([np.log(M), np.log(M) ** 2, up / M * 100, down / M * 100])
    s = np.random.default_rng(seed).choice(len(y), min(15_000, len(y)), replace=False)
    q = QuantileRegressor(quantile=0.4, alpha=0, solver="highs").fit(A[s], y[s])
    r = y - q.predict(A)
    r = np.clip(r, -1.2, 2.5)
    g = GaussianMixture(2, random_state=seed, means_init=[[0.0], [0.8]], n_init=1).fit(r[:, None])
    k = int(np.argmax(g.means_.ravel()))
    p = g.predict_proba(r[:, None])[:, k]
    p = np.where(r < g.means_.ravel()[1 - k], 0, p)  # a very fast ride is not a wander
    we = x["dow"].to_numpy() >= 5
    h = x["hour"].to_numpy()
    by = lambda m: [float(p[m & (h == i)].mean() * 100) if (m & (h == i)).sum() > 150 else None for i in range(24)]
    dep = np.bincount(x["o"], minlength=n)
    st = np.bincount(x["o"], p, minlength=n) / np.maximum(1, dep) * 100
    mon = x["month"].to_numpy()
    edges = np.round(np.arange(-1.2, 2.55, 0.1), 2)
    return {
        "share": float(p.mean() * 100),
        "longer": float(np.exp(g.means_.ravel()[k] - g.means_.ravel()[1 - k])),
        "workday": by(~we),
        "weekend": by(we),
        "month": [float(p[mon == i].mean() * 100) if (mon == i).sum() > 300 else None for i in range(1, 13)],
        "histogram": {"edges": edges.tolist(), "share": (np.histogram(r, edges)[0] / len(r) * 100).round(3).tolist()},
        "weights": g.weights_.tolist(),
        "means": g.means_.ravel().tolist(),
        "sds": np.sqrt(g.covariances_.ravel()).tolist(),
        "stations": [round(float(v), 1) if c > 150 else None for v, c in zip(st, dep)],
        "groups": {
            g: {
                str(k): {"share": float(p[(x[g] == k).to_numpy()].mean() * 100), "rides": int((x[g] == k).sum())}
                for k in x[g].dropna().unique()
            }
            for g in groups
        },
    }


def rail_ends(trips, stations, folder, key, metres=250):
    """How many rides touch a stand at a metro or train station, and how that changes over a workday."""
    from scipy.spatial import cKDTree

    from .cities import CITIES
    from .geo import to_xy
    from .places import poi_table

    p, *_ = poi_table(folder, key)
    p = p[p["kind"] == "rail"]
    xy = lambda q: np.column_stack(to_xy(q["lat"], q["lon"], *CITIES[key].center))
    gap = cKDTree(xy(p)).query(xy(stations))[0]
    rail = gap <= metres
    used = np.zeros(len(stations), bool)
    used[np.union1d(trips["o"].unique(), trips["d"].unique())] = True
    a, b = rail[trips["o"].to_numpy()], rail[trips["d"].to_numpy()]
    w = (trips["dow"] < 5).to_numpy()
    h = trips["hour"].to_numpy()
    share = lambda v: [float(v[w & (h == k)].mean() * 100) for k in range(24)]
    return {
        "metres": metres,
        "stands": int(used.sum()),
        "rail_stands": int((rail & used).sum()),
        "either": float((a | b).mean() * 100),
        "from": share(a),
        "to": share(b),
        "gap": np.round(gap).tolist(),
    }


def against(trips, km, days, normal):
    """An average day out of a few special ones next to an average normal day: by hour and by ride length."""
    x = trips["day"].to_numpy()
    a, b = trips[np.isin(x, [day_number(d) for d in days])], trips[np.isin(x, [day_number(d) for d in normal])]
    edges = [0.001, 1, 2, 3, 4, 5, 30]
    hour = lambda t, n: (np.bincount(t["hour"], minlength=24) / n).tolist()
    size = lambda t, n: (np.histogram(km[t["o"], t["d"]], edges)[0] / n).tolist()
    return {
        "days": list(days),
        "normal": list(normal),
        "hours": {"special": hour(a, len(days)), "normal": hour(b, len(normal))},
        "distance": [
            {"from": p, "to": q, "special": u, "normal": v}
            for p, q, u, v in zip(edges[:-1], edges[1:], size(a, len(days)), size(b, len(normal)))
        ],
    }


def same_date(trips, month, date):
    """Rides per hour on one date of the calendar in every year with normal traffic around it."""
    day = trips["day"].to_numpy()
    n = np.bincount(day - day.min())
    count = lambda d: int(n[d - day.min()]) if 0 <= d - day.min() < len(n) else 0
    out = {}
    for y in sorted(trips["year"].unique().tolist()):
        d = day_number(f"{y}-{month:02d}-{date:02d}")
        if min(count(d + k) for k in (-7, -3, 7)) > 50:
            out[str(y)] = np.bincount(trips.loc[day == d, "hour"], minlength=24).tolist()
    return out
