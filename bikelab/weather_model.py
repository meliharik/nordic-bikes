"""How much of a day is weather? A Poisson model of daily trips with smooth weather effects.

Every half month of every year gets its own level. That absorbs growth, season and price changes, so the
weather curves come only from comparing days that lie at most two weeks apart.

Snow enters as snowfall over three days. Snow depth from a weather grid was tried first and dropped: the
grid cells of Oslo and Trondheim include forest hills that stay white weeks after the streets are clear.
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from patsy import dmatrix

from .describe import open_days


def daily_frame(trips, daily):
    n = open_days(trips).rename("n").rename_axis("day").reset_index()
    f = n.merge(daily, on="day")
    date = pd.to_datetime(f["day"] * 86400, unit="s")
    f["ym"] = date.dt.strftime("%Y-%m") + np.where(date.dt.day <= 15, "a", "b")
    keep = f.groupby("ym")["n"].transform("size") >= 6
    return f[keep].reset_index(drop=True)


SPLINES = {"temp": 5, "rain": 4, "wind": 3}


def _design(f, knots):
    parts, names = [], []
    for v in SPLINES:
        b = np.asarray(
            dmatrix(
                f"cr(x, knots={knots[v]['k']}, lower_bound={knots[v]['lo']}, upper_bound={knots[v]['hi']}) - 1",
                {"x": np.clip(f[v], knots[v]["lo"], knots[v]["hi"])},
            )
        )
        b = b[:, 1:]
        parts.append(b)
        names += [f"{v}_{i}" for i in range(b.shape[1])]
    for d in range(1, 7):
        parts.append((f["dow"].to_numpy() == d).astype(float)[:, None])
        names.append(f"dow_{d}")
    for v in ("day_off", "away", "fresh_snow", "cloud", "daylight"):
        parts.append(f[v].to_numpy(float)[:, None])
        names.append(v)
    return np.hstack(parts), names


def fit(f, drop=()):
    knots = {}
    for v, k in SPLINES.items():
        x = f[v].to_numpy(float)
        lo, hi = (0.0, np.quantile(x, 0.985)) if v == "rain" else np.quantile(x, [0.01, 0.99])
        inner = (
            np.quantile(x[x > 0.2], np.linspace(0, 1, k + 1)[1:-1])
            if v == "rain"
            else np.quantile(x, np.linspace(0, 1, k + 1)[1:-1])
        )
        knots[v] = {"k": [float(q) for q in np.unique(np.round(inner, 3))], "lo": float(lo), "hi": float(hi)}
    X, names = _design(f, knots)
    keep = [i for i, n in enumerate(names) if n.split("_")[0] not in drop and n not in drop]
    X, names = X[:, keep], [names[i] for i in keep]
    fe = pd.get_dummies(f["ym"]).to_numpy(float)
    A = np.hstack([X, fe])
    m = sm.GLM(f["n"].to_numpy(float), A, family=sm.families.Poisson()).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
    return {"model": m, "names": names, "knots": knots, "k": X.shape[1], "A": A}


def effect_curve(fitted, var, grid, ref):
    """Trips relative to a reference value, in percent, with a 95 percent band."""
    names, knots = fitted["names"], fitted["knots"]
    base = {v: [0.0] * (len(grid) + 1) for v in SPLINES}
    g = pd.DataFrame({**base, "dow": 0, "day_off": 0.0, "away": 0.0, "fresh_snow": 0.0, "cloud": 0.0, "daylight": 0.0})
    g[var] = list(grid) + [ref]
    X, all_names = _design(g, knots)
    idx = [i for i, n in enumerate(all_names) if n in names]
    X = X[:, idx]
    D = X[:-1] - X[-1]
    b = fitted["model"].params[: fitted["k"]]
    V = fitted["model"].cov_params()[: fitted["k"], : fitted["k"]]
    m, s = D @ b, np.sqrt(np.maximum(0, np.einsum("ij,jk,ik->i", D, V, D)))
    pct = lambda z: np.round((np.exp(z) - 1) * 100, 2).tolist()
    return {
        "x": [float(v) for v in grid],
        "ref": float(ref),
        "mid": pct(m),
        "lo": pct(m - 1.96 * s),
        "hi": pct(m + 1.96 * s),
    }


def linear_effect(fitted, name, per=1.0):
    i = fitted["names"].index(name)
    b, s = fitted["model"].params[i] * per, fitted["model"].bse[i] * abs(per)
    return [float((np.exp(v) - 1) * 100) for v in (b, b - 1.96 * s, b + 1.96 * s)]


def explained(f, fitted):
    """Share of day to day variation explained inside each month, first by the calendar, then with weather."""
    n = f["n"].to_numpy(float)
    y = np.log(n)
    within = y - f.groupby("ym")["n"].transform(lambda s: np.log(s).mean()).to_numpy()
    cal = fit(f, drop=("temp", "rain", "wind", "fresh_snow", "cloud", "daylight"))
    r = lambda m: float(1 - np.sum((y - np.log(m["model"].fittedvalues)) ** 2) / np.sum(within**2))
    return {"calendar": r(cal), "calendar_and_weather": r(fitted)}


WEATHER = ("temp", "rain", "wind", "fresh_snow", "cloud")


def normal_years(trips, daily, fitted, draws=500, seed=0):
    """Every year twice: as it was, and as it would have been with normal weather.

    Normal is the average weather of the same weeks over all years of the study. The model above compares days that lie
    at most two weeks apart. Using it for whole years assumes that the cost of single rainy days adds up, so months()
    checks that before anybody believes it.
    """
    d = daily.dropna(subset=[*WEATHER, "daylight", "dow"])
    d = d[(d["day"] >= trips["day"].min()) & (d["day"] <= trips["day"].max())].reset_index(drop=True)
    date = pd.to_datetime(d["day"] * 86400, unit="s")
    first = int(trips["day"].min())
    n = np.bincount(trips["day"].to_numpy("int64") - first, minlength=int(d["day"].max()) - first + 1)
    n = n[d["day"].to_numpy("int64") - first].astype(float)

    X, names = _design(d, fitted["knots"])
    use = [i for i, v in enumerate(names) if v.split("_")[0] in WEATHER or v in WEATHER]
    at = [fitted["names"].index(names[i]) for i in use]
    X, b = X[:, use], fitted["model"].params[at]
    V = fitted["model"].cov_params()[np.ix_(at, at)]
    season = np.minimum(date.dt.dayofyear.to_numpy(), 365) - 1
    year = date.dt.year.to_numpy()
    years = np.unique(year)

    def against_normal(b):
        """How much more or less the weather of each day gave than usual at that time of the year."""
        w = np.exp(X @ b)
        usual = np.bincount(season, w, 365) / np.maximum(1, np.bincount(season, minlength=365))
        ring = np.r_[usual[-15:], usual, usual[:15]]
        return w / np.convolve(ring, np.ones(31) / 31, "valid")[season]

    known = np.array([n[year == y].sum() for y in years])
    total = (
        trips.groupby("year").size().reindex(years).to_numpy(float)
    )  # also the rides of days without a weather record
    extra = lambda b: (
        (known / np.array([(n / r)[year == y].sum() for r in [against_normal(b)] for y in years]) - 1) * 100
    )
    mid = extra(b)
    rng = np.random.default_rng(seed)
    many = np.array([extra(v) for v in rng.multivariate_normal(b, V, draws)])
    lo, hi = np.quantile(many, [0.025, 0.975], axis=0)
    out = [
        {
            "year": int(y),
            "trips": int(total[i]),
            "normal": float(total[i] / (1 + mid[i] / 100)),
            "weather": float(mid[i]),
            "lo": float(lo[i]),
            "hi": float(hi[i]),
        }
        for i, y in enumerate(years)
    ]
    return {"years": out, "check": _months(n, against_normal(b), date)}


def _months(n, ratio, date):
    """Do whole months move as the sum of their days says? One means yes, zero means that rides are only put off."""
    f = pd.DataFrame({"n": n, "w": n / ratio, "y": date.dt.year, "m": date.dt.month})
    f = f[f["n"] > 0.02 * np.quantile(n, 0.995)]
    g = f.groupby(["y", "m"]).agg(n=("n", "sum"), w=("w", "sum"), days=("n", "size")).reset_index()
    g = g[g["days"] >= 24].reset_index(drop=True)
    y, x = np.log(g["n"] / g["days"]), np.log(g["n"] / g["w"])
    # a month is compared with the same month one year before and after, so growth and season drop out
    key = {(a, b): i for i, (a, b) in enumerate(zip(g["y"], g["m"]))}
    trio = [(key[a, b], key[a - 1, b], key[a + 1, b]) for a, b in key if (a - 1, b) in key and (a + 1, b) in key]
    if len(trio) < 20:
        return None
    k = np.array(trio)
    dy, dx = (v.to_numpy()[k[:, 0]] - (v.to_numpy()[k[:, 1]] + v.to_numpy()[k[:, 2]]) / 2 for v in (y, x))
    fit = sm.RLM(dy, sm.add_constant(dx), M=sm.robust.norms.HuberT()).fit()
    return {"months": len(trio), "slope": float(fit.params[1]), "se": float(fit.bse[1])}


def odd_days(f, fitted, top=14):
    ratio = f["n"].to_numpy(float) / fitted["model"].fittedvalues
    e = f.assign(ratio=ratio, expected=fitted["model"].fittedvalues)
    e["date"] = pd.to_datetime(e["day"] * 86400, unit="s").dt.strftime("%Y-%m-%d")
    e = e[e["expected"] > 0.25 * e["expected"].median()]
    cols = ["date", "n", "expected", "ratio", "temp", "rain", "wind", "fresh_snow", "holiday", "dow"]
    lo, hi = e.nsmallest(top, "ratio")[cols], e.nlargest(top, "ratio")[cols]
    return lo.round(3).to_dict("records"), hi.round(3).to_dict("records"), e


def on_dates(f, fitted, dates):
    """Rides on given days next to what weekday, season and weather would give."""
    e = f.assign(
        expected=fitted["model"].fittedvalues, date=pd.to_datetime(f["day"] * 86400, unit="s").dt.strftime("%Y-%m-%d")
    )
    rank = (e["n"] / e["expected"]).rank(ascending=False)
    return [
        {"date": r.date, "n": int(r.n), "expected": float(r.expected), "rank": int(rank[i]), "of": len(e)}
        for i, r in zip(e.index, e.itertuples())
        if r.date in dates
    ]


def holiday_effects(f, fitted_no_holiday, table):
    e = f.assign(ratio=f["n"].to_numpy(float) / fitted_no_holiday["model"].fittedvalues)
    names = {int((d - pd.Timestamp(0)).days): n for d, n in table.items()}
    e["name"] = e["day"].map(names)
    g = e.dropna(subset=["name"]).groupby("name")["ratio"]
    out = [
        {"name": k, "years": int(v.size), "effect": float((np.exp(np.log(v).mean()) - 1) * 100)}
        for k, v in g
        if v.size >= 2
    ]
    return sorted(out, key=lambda r: r["effect"])


def rain_by_moment(trips, hourly, min_expected=5):
    """Compare each rainy hour with dry hours at the same time of the week in the weeks around it."""
    d0, d1 = int(trips["day"].min()), int(trips["day"].max())
    H = (d1 - d0 + 1) * 24
    n = np.bincount((trips["day"].to_numpy("int64") - d0) * 24 + trips["hour"].to_numpy("int64"), minlength=H).astype(
        float
    )
    od = set(open_days(trips).index.tolist())
    w = hourly[(hourly["day"] >= d0) & (hourly["day"] <= d1)].copy()
    w["i"] = (w["day"] - d0) * 24 + w["hour"]
    rain = np.full(H, np.nan)
    rain[w["i"]] = w["rain"]
    hol = np.zeros(H, bool)
    hol[w["i"]] = w["holiday"].to_numpy() == 1
    is_open = np.repeat([d in od for d in range(d0, d1 + 1)], 24)
    ok = is_open & ~hol & ~np.isnan(rain)
    wet_near = np.nan_to_num(rain) + np.roll(np.nan_to_num(rain), 1)
    dry = ok & (wet_near < 0.05)
    num, den = np.zeros(H), np.zeros(H)
    for k in range(-4, 5):
        if k == 0:
            continue
        s = 168 * k
        src = slice(max(0, -s), min(H, H - s))
        dst = slice(max(0, s), min(H, H + s))
        num[dst] += np.where(dry[src], n[src], 0)
        den[dst] += dry[src]
    exp = np.where(den >= 3, num / np.maximum(den, 1), np.nan)
    use = ok & (exp >= min_expected)
    hr = np.arange(H) % 24
    dow = (np.repeat(np.arange(d0, d1 + 1), 24) + 3) % 7
    slots = {
        "workday 7 to 9": (dow < 5) & (hr >= 7) & (hr < 9),
        "workday 10 to 14": (dow < 5) & (hr >= 10) & (hr < 14),
        "workday 15 to 18": (dow < 5) & (hr >= 15) & (hr < 18),
        "workday 19 to 23": (dow < 5) & (hr >= 19) & (hr < 23),
        "weekend 11 to 18": (dow >= 5) & (hr >= 11) & (hr < 18),
    }
    bands = [("light", 0.1, 0.5), ("steady", 0.5, 1.5), ("heavy", 1.5, 99)]
    out, ranges = {}, {}
    base = use & (rain < 0.05)
    day = np.arange(H) // 24
    # whole days are drawn again and again, because the hours of one wet day are not independent of each other
    draws = np.random.default_rng(0).multinomial(d1 - d0 + 1, np.ones(d1 - d0 + 1) / (d1 - d0 + 1), 1000)
    per_day = lambda m, v: np.bincount(day[m], v[m], d1 - d0 + 1)
    for name, m in slots.items():
        dry_n, dry_e = per_day(base & m, n), per_day(base & m, exp)
        out[name], ranges[name] = {}, {}
        for b, lo, hi in bands:
            wet = use & m & (rain >= lo) & (rain < hi)
            if wet.sum() < 8:
                continue
            wet_n, wet_e = per_day(wet, n), per_day(wet, exp)
            loss = lambda w: ((w @ wet_n) / (w @ wet_e) / ((w @ dry_n) / (w @ dry_e)) - 1) * 100
            out[name][b] = float(loss(np.ones(len(dry_n))))
            ranges[name][b] = np.quantile(loss(draws), [0.025, 0.975]).tolist()
    ev = _spell(n, exp, use, np.nan_to_num(rain), hr)
    return {"slots": out, "ranges": ranges, "spell": ev}


def _spell(n, exp, use, rain, hr):
    """Trips around the start of a rain spell that follows at least four dry hours, daytime only."""
    H = len(n)
    start = [i for i in range(6, H - 9) if rain[i] >= 0.3 and rain[i - 4 : i].max() < 0.05 and 9 <= hr[i] <= 17]
    rows = []
    for k in range(-4, 8):
        j = np.array(start) + k
        m = use[j]
        rows.append(
            [k, float((n[j[m]].sum() / exp[j[m]].sum() - 1) * 100), float(rain[j].mean())]
            if m.sum() > 20
            else [k, None, None]
        )
    return {"n": len(start), "hours": rows}
