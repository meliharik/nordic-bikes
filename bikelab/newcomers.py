"""Does it help to know the streets? Two tests that need no neural network.

First: predict how busy a station is without ever having seen it. This is where street data should matter
most, because a station with a history already carries its streets inside its own numbers.

Second: when it rains, do stations with good cycling streets around them keep more of their riders?
"""

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SURROUND = [
    "offices",
    "shops",
    "food",
    "night",
    "campus",
    "schools",
    "culture",
    "rail",
    "tram",
    "parks",
    "waterside",
    "sport",
    "hotels",
    "homes",
    "water_m",
]
STREETS = ["way_bike", "way_stress", "way_main", "near_bike", "near_stress"]
STEPS = [
    ("place in the city", ["center", "elev", "near"]),
    ("what is around", SURROUND),
    ("how busy the neighbours are", ["pull", "nearest"]),
    ("the streets", STREETS),
]


def reach(metres, scale=1500.0, lo=300.0):
    """Weight of every other station as a destination: rides fade with distance, and nobody rides 100 metres."""
    w = np.exp(-metres / scale) * (metres > lo)
    np.fill_diagonal(w, 0)
    return w


def table(stations, feats, routes, streets, node):
    """One row per active station: surroundings, and what the way to the other stations is like."""
    ok = np.flatnonzero((stations["active"] & (stations["per_day"] > 0.5)).to_numpy())
    M = np.where(np.isfinite(routes["metres"]), routes["metres"], 1e6)[np.ix_(ok, ok)].astype(float)
    w = reach(M)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    g = lambda k: (routes[k][np.ix_(ok, ok)] * w).sum(1)
    f = feats.iloc[ok][["center", "elev", "near"] + SURROUND].reset_index(drop=True).copy()
    f["way_bike"], f["way_stress"], f["way_main"] = g("bike"), g("stress"), g("main")
    from scipy.spatial import cKDTree

    mid = (streets.xy[streets.u] + streets.xy[streets.v]) / 2
    hit = cKDTree(mid).query_ball_point(streets.xy[node[ok]], 400)
    L = streets.length
    f["near_bike"] = [float((L[i] * streets.bike[i]).sum() / max(L[i].sum(), 1)) for i in hit]
    f["near_stress"] = [float((L[i] * streets.stress[i]).sum() / max(L[i].sum(), 1)) for i in hit]
    return ok, f, M, np.log(stations["per_day"].to_numpy(float)[ok])


def neighbours(M, y, train):
    """Demand around a station, from the stations that already exist."""
    w = np.exp(-M / 600.0)
    np.fill_diagonal(w, 0)
    w = w * train[None, :]
    pull = (w @ np.exp(y)) / np.maximum(w.sum(1), 1e-9)
    k = np.where(train[None, :] & (M > 0), M, 1e9).argmin(1)
    return np.log(np.maximum(pull, 0.05)), y[k]


def shape(X):
    return np.where(X > 3, np.log1p(np.maximum(X, 0)), X)


def value_of_streets(ok, f, M, y, rounds=12, folds=5, seed=0):
    """Explained variance for unseen stations as one block of knowledge after another is added."""
    n = len(y)
    names = [s[0] for s in STEPS] + ["the streets, shuffled"]
    res = {k: [] for k in names}
    pred = {k: np.zeros(n) for k in names}
    rng = np.random.default_rng(seed)
    for r in range(rounds):
        fake = f[STREETS].to_numpy()[rng.permutation(n)]
        P = {k: np.zeros(n) for k in names}
        for tr, te in KFold(folds, shuffle=True, random_state=seed + r).split(y):
            t = np.zeros(n, bool)
            t[tr] = True
            pull, nearest = neighbours(M, y, t)
            g = f.assign(pull=pull, nearest=nearest)
            cols = []
            for k in names:
                if k == "the streets, shuffled":
                    X = np.hstack([shape(g[cols[: -len(STREETS)]].to_numpy(float)), fake])
                else:
                    cols = cols + dict(STEPS)[k]
                    X = shape(g[cols].to_numpy(float))
                a = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 3, 17))).fit(X[tr], y[tr])
                b = ExtraTreesRegressor(250, min_samples_leaf=3, max_features=0.5, n_jobs=1, random_state=r).fit(
                    X[tr], y[tr]
                )
                P[k][te] = 0.5 * a.predict(X[te]) + 0.5 * b.predict(X[te])
        for k in names:
            res[k].append(1 - ((y - P[k]) ** 2).sum() / ((y - y.mean()) ** 2).sum())
            pred[k] += P[k] / rounds
    out = {k: {"r2": float(np.mean(v)), "sd": float(np.std(v))} for k, v in res.items()}
    ea, eb = (y - pred["the streets"]) ** 2, (y - pred["how busy the neighbours are"]) ** 2
    i = rng.integers(0, n, (4000, n))
    d = (eb[i].sum(1) - ea[i].sum(1)) / ((y - y.mean()) ** 2).sum()
    return {
        "stations": n,
        "steps": out,
        "streets_add": [
            float((eb.sum() - ea.sum()) / ((y - y.mean()) ** 2).sum()),
            float(np.quantile(d, 0.025)),
            float(np.quantile(d, 0.975)),
        ],
    }


def rain_and_streets(B, f_all, ok, seed=0):
    """How much of its usual level a station keeps in the rain, against the streets around it.

    B holds the forecasting panel of the city: hourly departures and the usual level, refreshed nightly.
    """
    P = B.P
    rain = P.G[:, 8] > 0.29
    dry = (P.G[:, 9] == 0) & np.r_[True, P.G[:-1, 9] == 0]
    use = P.open & (np.arange(len(P.Y)) > 28 * 24)
    a, b = use & rain, use & dry
    y1, m1, y0, m0 = P.Y[a].sum(0), B.mu[a].sum(0), P.Y[b].sum(0), B.mu[b].sum(0)
    keep = (m1 > 25) & (y1 > 5)
    r = np.log((y1[keep] / m1[keep]) / (y0[keep] / m0[keep]))
    pos = {s: k for k, s in enumerate(ok)}
    idx = [(k, pos[s]) for k, s in enumerate(P.sid[keep]) if s in pos]
    r, j = r[[k for k, _ in idx]], [p for _, p in idx]
    w = m1[keep][[k for k, _ in idx]]
    X = f_all.iloc[j]
    Z = X[["way_bike", "way_main", "center", "elev", "campus", "offices", "homes"]].to_numpy(float)
    Z = (shape(Z) - shape(Z).mean(0)) / np.maximum(shape(Z).std(0), 1e-9)
    A = np.column_stack([np.ones(len(r)), Z])

    def solve(i):
        s = np.sqrt(w[i])
        return np.linalg.lstsq(A[i] * s[:, None], r[i] * s, rcond=None)[0]

    c = solve(np.arange(len(r)))
    rng = np.random.default_rng(seed)
    bs = np.array([solve(rng.integers(0, len(r), len(r))) for _ in range(1500)])
    pct = lambda v: float((np.exp(v) - 1) * 100)
    names = ["way_bike", "way_main", "center", "elev", "campus", "offices", "homes"]
    return {
        "stations": len(r),
        "rain_hours": int(a.sum()),
        "kept": float(np.exp(np.average(r, weights=w)) * 100),
        "effects": [
            {
                "key": k,
                "effect": pct(c[1 + i]),
                "lo": pct(np.quantile(bs[:, 1 + i], 0.025)),
                "hi": pct(np.quantile(bs[:, 1 + i], 0.975)),
            }
            for i, k in enumerate(names)
        ],
        "dots": [
            {
                "sid": int(ok[p]),
                "bike": round(float(X["way_bike"].iloc[q]) * 100, 1),
                "kept": round(float(np.exp(v) * 100), 1),
                "size": round(float(ww), 0),
            }
            for q, (p, v, ww) in enumerate(zip(j, r, w))
        ],
    }
