"""Counting things carefully. Every function returns plain Python data that can go straight to JSON."""

import numpy as np
import pandas as pd

R = lambda v, k=3: np.round(np.asarray(v, float), k).tolist()


def open_days(trips, floor=0.02):
    """Days when the system was really running: at least two percent of the busiest day."""
    n = np.bincount(trips["day"] - trips["day"].min())
    days = np.arange(len(n)) + trips["day"].min()
    ok = n >= max(20, floor * np.quantile(n, 0.995))
    return pd.Series(n[ok], index=days[ok])


def overview(trips, stations):
    od = open_days(trips)
    return {
        "trips": int(len(trips)),
        "first": str(pd.to_datetime(trips["t"].min(), unit="s").date()),
        "last": str(pd.to_datetime(trips["t"].max(), unit="s").date()),
        "stations": int(len(stations)),
        "open_days": int(len(od)),
        "per_open_day": float(od.mean()),
        "busiest_day": str(pd.to_datetime(int(od.idxmax()) * 86400, unit="s").date()),
        "busiest_n": int(od.max()),
        "median_min": float(trips["dur"].median() / 60),
        "round_share": float((trips["o"] == trips["d"]).mean()),
        "hours_ridden": float(trips["dur"].sum() / 3600),
    }


def by_year(trips):
    out = []
    for y, g in trips.groupby("year"):
        od = open_days(g)
        wk = g["dow"].to_numpy() < 5
        h = g["hour"].to_numpy()
        rush = ((h >= 6) & (h < 9)) | ((h >= 15) & (h < 18))
        out.append(
            {
                "year": int(y),
                "trips": int(len(g)),
                "stations": int(np.unique(np.concatenate([g["o"].unique(), g["d"].unique()])).size),
                "open_days": int(len(od)),
                "per_day": float(od.mean()),
                "median_min": float(g["dur"].median() / 60),
                "round_share": float((g["o"] == g["d"]).mean()),
                "rush_share": float(rush[wk].mean()),
                "morning_share": float(((h >= 6) & (h < 9))[wk].mean()),
                "weekend_ratio": weekend_ratio(g),
                "night_share": float(((h >= 22) | (h < 5)).mean()),
            }
        )
    return out


def weekend_ratio(g):
    """Average weekend day divided by average workday."""
    n = g.groupby("day").size()
    dow = (n.index.to_numpy() + 3) % 7
    n = n[n >= max(20, 0.02 * n.quantile(0.995))]
    dow = (n.index.to_numpy() + 3) % 7
    a, b = n[dow >= 5].mean(), n[dow < 5].mean()
    return float(a / b) if b else None


def month_matrix(trips):
    y0, y1 = int(trips["year"].min()), int(trips["year"].max())
    k = (trips["year"].to_numpy("int64") - y0) * 12 + trips["month"].to_numpy("int64") - 1
    m = np.bincount(k, minlength=(y1 - y0 + 1) * 12).reshape(-1, 12)
    return {"years": list(range(y0, y1 + 1)), "trips": m.tolist()}


def week_matrix(trips):
    """Average trips for each hour of the week, over days when the system was open."""
    od = open_days(trips)
    g = trips[trips["day"].isin(od.index)]
    m = (
        np.bincount(g["dow"].to_numpy("int64") * 24 + g["hour"].to_numpy("int64"), minlength=168)
        .reshape(7, 24)
        .astype(float)
    )
    days = np.bincount((od.index.to_numpy() + 3) % 7, minlength=7)
    return R(m / days[:, None], 2)


def day_profiles(trips):
    """Share of the day's trips in each quarter hour, workdays against weekends."""
    q = (trips["t"].to_numpy("int64") % 86400) // 900
    we = trips["dow"].to_numpy() >= 5
    a = np.bincount(q[~we], minlength=96) / max(1, (~we).sum())
    b = np.bincount(q[we], minlength=96) / max(1, we.sum())
    return {"workday": R(a * 100, 3), "weekend": R(b * 100, 3)}


def yearly_profiles(trips):
    out = {}
    wk = trips[trips["dow"] < 5]
    for y, g in wk.groupby("year"):
        if len(g) > 20000:
            out[int(y)] = R(np.bincount(g["hour"], minlength=24) / len(g) * 100, 3)
    return out


def daily_series(trips):
    d0 = int(trips["day"].min())
    n = np.bincount(trips["day"].to_numpy("int64") - d0)
    return {"start": str(pd.to_datetime(d0 * 86400, unit="s").date()), "trips": n.tolist()}


def duration_shape(trips, top=90):
    """Trips per minute of length. Free time limits show up as cliffs."""
    m = np.minimum(trips["dur"].to_numpy("int64") // 60, top)
    out = {"all": R(np.bincount(m, minlength=top + 1)[:top] / len(m) * 100, 4)}
    for y, g in trips.groupby("year"):
        if len(g) > 20000:
            k = np.minimum(g["dur"].to_numpy("int64") // 60, top)
            out[int(y)] = R(np.bincount(k, minlength=top + 1)[:top] / len(k) * 100, 4)
    return out


def limit_bunching(trips, limit):
    """Compare trips just under a time limit with trips just over it, year by year."""
    out = {}
    for y, g in trips.groupby("year"):
        m = g["dur"].to_numpy("int64") / 60
        under, over = ((m >= limit - 3) & (m < limit)).sum(), ((m >= limit) & (m < limit + 3)).sum()
        if under + over > 200:
            out[int(y)] = float(under / max(1, over))
    return out


def round_trips(trips):
    r = (trips["o"] == trips["d"]).to_numpy()
    h, wk = trips["hour"].to_numpy("int64"), trips["dow"].to_numpy() < 5
    f = lambda m: R(np.bincount(h[m & r], minlength=24) / np.maximum(1, np.bincount(h[m], minlength=24)) * 100, 2)
    mon = trips["month"].to_numpy("int64")
    return {
        "workday": f(wk),
        "weekend": f(~wk),
        "month": R(np.bincount(mon[r], minlength=13)[1:] / np.maximum(1, np.bincount(mon, minlength=13)[1:]) * 100, 2),
        "median_min_round": float(trips.loc[r, "dur"].median() / 60),
        "median_min_other": float(trips.loc[~r, "dur"].median() / 60),
    }
