"""How long will this ride take? Boosted trees against the simplest honest guesses."""

import lightgbm as lgb
import numpy as np

from .destination import PERIODS
from .util import day_number

NAMES = [
    "metres",
    "uphill",
    "downhill",
    "bike lanes",
    "main road",
    "traffic stress",
    "usual time of the pair",
    "rides on the pair",
    "usual pace of the start",
    "usual pace of the end",
    "hour",
    "day of week",
    "month",
    "holiday",
    "temperature",
    "rain",
    "wind",
    "dark",
    "electric",
]


def run(trips, routes, weather, n, key, seed=0, cap=500_000):
    a, b, c = (day_number(p) for p in PERIODS[key])
    x = trips[(trips["day"] >= a) & (trips["day"] <= c) & (trips["o"] != trips["d"]) & (trips["dur"] < 3 * 3600)]
    M = routes["metres"][x["o"], x["d"]]
    x = x[np.isfinite(M) & (M > 200)]
    tr = (x["day"] < b).to_numpy()
    o, d = x["o"].to_numpy("int64"), x["d"].to_numpy("int64")
    M = routes["metres"][o, d].astype(float)
    y = x["dur"].to_numpy(float) / 60
    pace = np.log(y / (M / 1000))
    # tables from training rides only, shrunk towards the city
    base = np.median(pace[tr])
    pace = np.clip(pace, base - 0.5, base + 0.5)  # long stops would drag the averages away from the typical ride

    def shrunk(k, size, w):
        s, m = np.bincount(k[tr], pace[tr], minlength=size), np.bincount(k[tr], minlength=size)
        return (s + w * base) / (m + w), m

    po, _ = shrunk(o, n, 20)
    pd_, _ = shrunk(d, n, 20)
    s, m = np.bincount((o * n + d)[tr], pace[tr], minlength=n * n), np.bincount((o * n + d)[tr], minlength=n * n)
    guess = (po[:, None] + pd_[None]).ravel() - base
    pair = (s + 5 * guess) / (m + 5)
    k = o * n + d
    # a training ride must not see itself in the table
    own = tr.astype(float)
    pair_x = (s[k] - own * pace + 5 * guess[k]) / (m[k] - own + 5)
    w = weather.set_index("t").reindex(x["t"].to_numpy("int64") // 3600 * 3600)
    g = lambda c: np.nan_to_num(w[c].to_numpy(float))
    X = np.column_stack(
        [
            M,
            routes["up"][o, d],
            routes["down"][o, d],
            routes["bike"][o, d],
            routes["main"][o, d],
            routes["stress"][o, d],
            pair_x,
            m[k] - own,
            po[o],
            pd_[d],
            x["hour"],
            x["dow"],
            x["month"],
            g("holiday"),
            g("temp"),
            g("rain"),
            g("wind"),
            g("dark"),
            (x["kind"] == "electric").to_numpy(float) if "kind" in x else np.zeros(len(x)),
        ]
    )
    t = np.log(y)
    rng = np.random.default_rng(seed)
    i = np.flatnonzero(tr)
    i = rng.choice(i, min(cap, len(i)), replace=False)
    late = x["day"].to_numpy()[i] >= b - max(3, (b - a) // 12)
    q = {
        "objective": "l1",
        "learning_rate": 0.08,
        "num_leaves": 63,
        "min_data_in_leaf": 200,
        "feature_fraction": 0.8,
        "bagging_fraction": 0.8,
        "bagging_freq": 1,
        "num_threads": 1,
        "verbose": -1,
        "seed": seed,
    }
    f = lgb.train(
        q,
        lgb.Dataset(X[i[~late]], t[i[~late]] - np.log(M[i[~late]] / 1000)),
        500,
        valid_sets=[lgb.Dataset(X[i[late]], t[i[late]] - np.log(M[i[late]] / 1000))],
        callbacks=[lgb.early_stopping(25, verbose=False)],
    )
    te = ~tr
    km = M[te] / 1000
    P = {
        "one speed for everybody": np.exp(base) * km,
        "usual time of the pair": np.exp(pair[k[te]]) * km,
        "boosted trees": np.exp(f.predict(X[te])) * km,
    }
    e = lambda p: {
        "off_by": float(np.median(np.abs(p - y[te]))),
        "mean_off": float(np.abs(p - y[te]).mean()),
        "within_2": float((np.abs(p - y[te]) <= 2).mean() * 100),
        "within_20pct": float((np.abs(p / y[te] - 1) <= 0.2).mean() * 100),
    }
    imp = f.feature_importance("gain")
    return {
        "rides": int(te.sum()),
        "train": int(len(i)),
        "median_min": float(np.median(y[te])),
        "models": {a: e(p) for a, p in P.items()},
        "importance": sorted([[a, float(v / imp.sum() * 100)] for a, v in zip(NAMES, imp)], key=lambda r: -r[1])[:8],
    }
