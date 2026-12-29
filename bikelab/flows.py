"""Where bikes go: the pull of distance and hills, the daily tide, and the trucks that undo it."""

import numpy as np
import pandas as pd

from .geo import distance_matrix


def od_matrix(trips, n):
    return (
        np.bincount(trips["o"].to_numpy("int64") * n + trips["d"].to_numpy("int64"), minlength=n * n)
        .reshape(n, n)
        .astype(float)
    )


def gravity(T, X, names, rounds=60, tol=1e-7):
    """Poisson gravity model with a size for every origin and every destination.

    T is trips from i to j. X has one layer per covariate. The sizes are solved by balancing, the
    covariates by Newton steps, until both settle. Pairs from a station to itself are left out.
    """
    n = len(T)
    use = ~np.eye(n, dtype=bool) & (T.sum(1)[:, None] > 0) & (T.sum(0)[None] > 0)
    Y = np.where(use, T, 0)
    K = X.shape[0]
    b = np.zeros(K)
    a, c = np.ones(n), np.ones(n)
    y = Y[use]
    last = np.inf
    for _ in range(rounds):
        E = np.exp(np.tensordot(b, X, 1)) * use
        for _ in range(30):
            a = Y.sum(1) / np.maximum(1e-12, (E * c).sum(1))
            c = Y.sum(0) / np.maximum(1e-12, (E * a[:, None]).sum(0))
        mu = E * a[:, None] * c
        m = mu[use]
        # remove what the sizes already explain, then take one Newton step
        W = mu
        Z = np.stack([_demean(x, W, use) for x in X])
        Zm = np.stack([z[use] for z in Z])
        H = (Zm * m) @ Zm.T
        g = Zm @ (y - m)
        step = np.linalg.solve(H, g)
        b = b + np.clip(step, -1, 1)
        dev = 2 * np.sum(np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / np.maximum(m, 1e-12)), 0) - (y - m))
        if abs(last - dev) < tol * dev:
            break
        last = dev
    S = (Zm * (y - m) ** 2) @ Zm.T
    Hi = np.linalg.inv(H)
    se = np.sqrt(np.diag(Hi @ S @ Hi))
    null = _balance(Y, use)
    dev0 = 2 * np.sum(
        np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / np.maximum(null[use], 1e-12)), 0) - (y - null[use])
    )
    return {
        "coef": dict(zip(names, b.tolist())),
        "se": dict(zip(names, se.tolist())),
        "explained": float(1 - last / dev0),
        "fit": mu,
    }


def _demean(x, W, use):
    x = np.where(use, x, 0.0)
    for _ in range(40):
        r = (W * x).sum(1) / np.maximum(1e-12, W.sum(1))
        x = (x - r[:, None]) * use
        q = (W * x).sum(0) / np.maximum(1e-12, W.sum(0))
        x = (x - q) * use
        if np.abs(r).max() < 1e-9 and np.abs(q).max() < 1e-9:
            break
    return x


def _balance(Y, use):
    a, c = np.ones(len(Y)), np.ones(len(Y))
    for _ in range(100):
        a = Y.sum(1) / np.maximum(1e-12, (use * c).sum(1))
        c = Y.sum(0) / np.maximum(1e-12, (use * a[:, None]).sum(0))
    return use * a[:, None] * c


def hill_balance(trips, stations, min_trips=1500):
    """Do stations up high lose bikes? Net arrivals against height, one dot per station."""
    n = len(stations)
    out, inn = np.bincount(trips["o"], minlength=n), np.bincount(trips["d"], minlength=n)
    tot = out + inn
    ok = tot >= min_trips
    net = (inn - out) / np.maximum(1, tot) * 100
    z = stations["elev"].to_numpy(float)
    w = np.sqrt(tot[ok])
    A = np.column_stack([np.ones(ok.sum()), z[ok]])
    coef = np.linalg.lstsq(A * w[:, None], net[ok] * w, rcond=None)[0]
    r = np.corrcoef(z[ok], net[ok])[0, 1]
    rng = np.random.default_rng(0)
    bs = []
    idx = np.flatnonzero(ok)
    for _ in range(500):
        i = rng.choice(idx, len(idx))
        ww = np.sqrt(tot[i])
        bs.append(
            np.linalg.lstsq(np.column_stack([np.ones(len(i)), z[i]]) * ww[:, None], net[i] * ww, rcond=None)[0][1]
        )
    return {
        "per_10m": float(coef[1] * 10),
        "lo": float(np.quantile(bs, 0.025) * 10),
        "hi": float(np.quantile(bs, 0.975) * 10),
        "at_zero": float(coef[0]),
        "r": float(r),
        "dots": [
            {
                "sid": int(i),
                "name": stations["name"].iloc[i],
                "elev": round(float(z[i]), 1),
                "net": round(float(net[i]), 2),
                "trips": int(tot[i]),
            }
            for i in idx
        ],
    }


def hill_speed(trips, stations, min_trips=40):
    """Compare the same two stations in both directions: the only thing that changes is the slope."""
    n = len(stations)
    x = trips[(trips["o"] != trips["d"]) & (trips["dur"] < 3600)]
    k = x["o"].to_numpy("int64") * n + x["d"].to_numpy("int64")
    o = np.argsort(k, kind="stable")
    k, dur = k[o], x["dur"].to_numpy(float)[o]
    u, first, cnt = np.unique(k, return_index=True, return_counts=True)
    med = np.array([np.median(dur[a : a + c]) for a, c in zip(first[cnt >= min_trips], cnt[cnt >= min_trips])])
    u, cnt = u[cnt >= min_trips], cnt[cnt >= min_trips]
    M = dict(zip(u.tolist(), zip(med.tolist(), cnt.tolist())))
    z = stations["elev"].to_numpy(float)
    D = distance_matrix(stations["lat"], stations["lon"])
    rows = []
    for kk, (m, c) in M.items():
        i, j = divmod(kk, n)
        if i < j and j * n + i in M and D[i, j] > 500:
            m2, c2 = M[j * n + i]
            rows.append((z[j] - z[i], np.log(m / m2), D[i, j], min(c, c2)))
    r = np.array(rows)
    if len(r) < 20:
        return None
    up = np.abs(r[:, 0])
    ratio = np.where(r[:, 0] >= 0, r[:, 1], -r[:, 1])
    grade = up / r[:, 2] * 100
    rng = np.random.default_rng(0)
    pct = lambda v: float((np.exp(v) - 1) * 100)
    out = []
    for lo, hi in [(0, 0.5), (0.5, 1), (1, 1.5), (1.5, 2), (2, 3), (3, 4), (4, 6), (6, 12)]:
        v = ratio[(grade >= lo) & (grade < hi)]
        if len(v) < 12:
            continue
        again = np.median(rng.choice(v, (1000, len(v))), axis=1)
        a, b = np.quantile(again, [0.025, 0.975])
        out.append({"from": lo, "to": hi, "slower": pct(np.median(v)), "pairs": len(v), "low": pct(a), "high": pct(b)})
    return {"pairs": int(len(r)), "bands": out}


def tide(trips, n):
    """Net arrivals by hour on workdays, and how many bikes trucks must carry back."""
    wk = trips["dow"].to_numpy() < 5
    x = trips[wk]
    days = x["day"].nunique()
    dep = np.bincount(x["o"].to_numpy("int64") * 24 + x["hour"].to_numpy("int64"), minlength=n * 24).reshape(n, 24)
    at = x["t"].to_numpy("int64") + x["dur"].to_numpy("int64")
    arr = np.bincount(x["d"].to_numpy("int64") * 24 + (at % 86400) // 3600, minlength=n * 24).reshape(n, 24)
    return (arr - dep) / max(1, days)


def rebalancing(trips, n):
    """Two bounds on truck work, in bikes carried per hundred trips.

    The lower bound only undoes drift that never cancels out over the season. The upper bound resets every
    station to its opening level each night. The truth lies between them.
    """
    d0 = int(trips["day"].min())
    nd = int(trips["day"].max()) - d0 + 1
    k = lambda s: trips[s].to_numpy("int64") * nd + trips["day"].to_numpy("int64") - d0
    net = (np.bincount(k("d"), minlength=n * nd) - np.bincount(k("o"), minlength=n * nd)).reshape(n, nd)
    nightly = np.maximum(0, net).sum()
    yr = pd.to_datetime((np.arange(nd) + d0) * 86400, unit="s")
    month = (yr.year * 12 + yr.month).to_numpy()
    drift = sum(np.maximum(0, net[:, month == m].sum(1)).sum() for m in np.unique(month))
    return {"lower": float(drift / len(trips) * 100), "upper": float(nightly / len(trips) * 100)}


def communities(T, stations, seed=3):
    """Groups of stations that mostly trade bikes with each other."""
    import networkx as nx

    n = len(T)
    W = T + T.T
    np.fill_diagonal(W, 0)
    G = nx.Graph()
    i, j = np.nonzero(np.triu(W))
    G.add_weighted_edges_from(zip(i.tolist(), j.tolist(), W[i, j].tolist()))
    best = max(
        (nx.community.louvain_communities(G, seed=s, resolution=1.0) for s in range(seed, seed + 12)),
        key=lambda c: nx.community.modularity(G, c),
    )
    best = sorted(best, key=len, reverse=True)
    lab = np.full(n, -1)
    for c, m in enumerate(best):
        lab[list(m)] = c
    inside = sum(T[np.ix_(list(m), list(m))].sum() for m in best) / T.sum()
    return lab, {"groups": len(best), "modularity": float(nx.community.modularity(G, best)), "inside": float(inside)}


def openings(trips, stations, near=400, far=(1000, 2500), window=28, gap=3):
    """When a new station opens, do its neighbours lose trips? Neighbours against stations further away, before and after."""
    n = len(stations)
    d0 = int(trips["day"].min())
    nd = int(trips["day"].max()) - d0 + 1
    dep = (
        np.bincount(trips["o"].to_numpy("int64") * nd + trips["day"].to_numpy("int64") - d0, minlength=n * nd)
        .reshape(n, nd)
        .astype(float)
    )
    day_total = dep.sum(0)
    openday = day_total > 0.05 * np.quantile(day_total, 0.99)
    active = dep > 0
    first = np.where(active.any(1), active.argmax(1), nd)
    last = nd - 1 - active[:, ::-1].argmax(1)
    D = distance_matrix(stations["lat"], stations["lon"])
    rows = []
    for s in range(n):
        f = first[s]
        if f < 90 or last[s] - f < 60 or f + gap + window >= nd:
            continue
        a, b = np.arange(f - gap - window, f - gap), np.arange(f + gap, f + gap + window)
        a, b = a[openday[a]], b[openday[b]]
        if len(a) < 20 or len(b) < 20 or dep[s, b].mean() < 3:
            continue
        old = (first < f - 60) & (last > f + 60)
        nb, ct = old & (D[s] < near) & (D[s] > 0), old & (D[s] > far[0]) & (D[s] < far[1])
        if nb.sum() < 1 or ct.sum() < 4 or dep[nb][:, a].sum() < 100:
            continue
        r = (
            np.log(dep[nb][:, b].sum() / len(b))
            - np.log(dep[nb][:, a].sum() / len(a))
            - np.log(dep[ct][:, b].sum() / len(b))
            + np.log(dep[ct][:, a].sum() / len(a))
        )
        rows.append((s, r, dep[s, b].mean(), dep[nb][:, a].sum() / len(a)))
    if len(rows) < 8:
        return None
    r = np.array([x[1] for x in rows])
    rng = np.random.default_rng(0)
    bs = [rng.choice(r, len(r)).mean() for _ in range(2000)]
    p = lambda v: float((np.exp(v) - 1) * 100)
    lost = np.mean([-(np.exp(x[1]) - 1) * x[3] for x in rows])
    return {
        "n": len(rows),
        "effect": p(r.mean()),
        "lo": p(np.quantile(bs, 0.025)),
        "hi": p(np.quantile(bs, 0.975)),
        "new_station_per_day": float(np.mean([x[2] for x in rows])),
        "neighbours_lose_per_day": float(lost),
    }
