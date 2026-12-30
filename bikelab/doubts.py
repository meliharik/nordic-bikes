"""Could the forecasting test have missed the streets? Three ways to doubt a result that says nothing is there.

reach    The second graph holds only the busiest routes. What if it holds nearly all rides?
planted  Erase rides by a rule that only streets explain. How much of it does a network find, with and without them?
worth    Take the clearest street effect found in real rides. What would it be worth to a forecast that knew it?

python -m bikelab.doubts reach trondheim --data data --context context --out results
python -m bikelab.doubts planted bergen --data data --context context --out results
python -m bikelab.doubts worth helsinki --data data --context context --out results
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

from . import twograph as G
from .forecast import brief, paired, panel
from .plan import SEEDS
from .util import clean_json, read_json

TWO, HIDDEN, ONE = "station and route graph", "two graphs, streets hidden", "station graph"


def contest(A, runs, say, seeds=SEEDS, steps=1500):
    """Train the named networks on one panel and return their forecasts for the test weeks."""
    B, H = G.Batches(A), len(A.Y)
    te = B.samples(A.test_from, H)
    _, _, _, y, m = B.make(te)
    out = {}
    for name, graphs, infra in runs:
        ps = []
        for s in seeds:
            net, Cs = G.fit([(B, (0, A.val_from), (A.val_from, A.test_from))], graphs, infra, s, steps, batch=32)
            ps.append(G.predict(net, B, te, Cs[0]))
        out[name] = np.mean(ps, 0)
        say(f"{name}: " + brief(G.errors(out[name], y, m, te)))
    return B, te, y, m, out


def reach(key, data, ctx, say, n_routes=2400):
    A = panel(key, data, ctx, n_routes)
    say(f"{len(A.ro)} routes carrying {A.coverage:.0%} of the rides between two stands")
    B, te, y, m, p = contest(A, [(ONE, 1, "real"), (TWO, 2, "real"), (HIDDEN, 2, "none")], say)
    return {
        "city": key,
        "routes": len(A.ro),
        "coverage": A.coverage,
        "second": paired(p[TWO], p[ONE], y, m, te),
        "streets": paired(p[TWO], p[HIDDEN], y, m, te),
    }


def erase(trips, weather, routes, seed=0):
    """In rain a ride disappears with the share of its way that has no cycling infrastructure as the chance."""
    rain = weather.set_index("t")["rain"].reindex(trips["t"].to_numpy("int64") // 3600 * 3600).to_numpy() > 0.05
    gone = np.random.default_rng(seed).random(len(trips)) < bare(routes)[trips["o"], trips["d"]]
    return trips[~(rain & gone)]


def bare(routes):
    p = 1 - np.nan_to_num(routes["bike"], nan=0.0).clip(0, 1)
    np.fill_diagonal(p, p[~np.eye(len(p), dtype=bool)].mean())  # round trips have no way to look at
    return p


def missed(p, y, m, z):
    """What a forecast still misses of a known effect z on the log scale: one means all of it, zero nothing."""
    a = b = 0.0
    Z = np.broadcast_to(z, p.shape)
    for _ in range(40):  # Newton steps of a Poisson regression with the forecast as offset
        q = p * np.exp(a + b * Z) * m
        r = y * m - q
        h = np.array([[q.sum(), (q * Z).sum()], [(q * Z).sum(), (q * Z * Z).sum()]])
        step = np.linalg.solve(h, [r.sum(), (r * Z).sum()])
        a, b = a + step[0], b + step[1]
    return [float(b), float(1.96 * np.sqrt(np.linalg.inv(h)[1, 1]))]


def planted(key, data, ctx, say):
    whole = panel(key, data, ctx, extra=True)
    A = panel(key, data, ctx, change=erase)
    say(f"{1 - A.Y.sum() / whole.Y.sum():.1%} of the rides erased")
    B, te, y, m, p = contest(A, [(TWO, 2, "real"), (HIDDEN, 2, "none")], say)
    # the share of its rides that every stand loses in rain, known because the rule is mine
    keep = [whole.sid.tolist().index(s) for s in A.sid]
    trips = whole.T.sum(1)[keep]
    lost = (whole.T * bare(whole.routes)[np.ix_(whole.sid, whole.sid)]).sum(1)[keep] / trips
    z = np.log((1 - lost) / (1 - np.average(lost, weights=trips)))
    rain = A.G[te[:, 2], 9] > 0
    p["usual level"] = B.mu[te[:, 2]]
    return {
        "city": key,
        "erased": float(1 - A.Y.sum() / whole.Y.sum()),
        "rain_hours": float(rain.mean()),
        "lost": [float(np.quantile(lost, q)) for q in (0.1, 0.5, 0.9)],
        "missed": {n: missed(p[n][rain], y[rain], m[rain], z) for n in ("usual level", HIDDEN, TWO)},
        "streets": paired(p[TWO], p[HIDDEN], y, m, te),
    }


def worth(key, data, ctx, say, out):
    """The share of the squared error that vanishes if the effect of lanes in rain were known exactly."""
    x = read_json(out, f"extras_{key}")["rain_streets"]
    e = next(q for q in x["effects"] if q["key"] == "way_bike")
    A = panel(key, data, ctx)
    B = G.Batches(A)
    te = B.samples(A.test_from, len(A.Y))
    _, _, _, y, m = B.make(te)
    rain = A.G[te[:, 2], 9] > 0
    beta = np.log1p(np.array([e["effect"], e["hi"]]) / 100)
    square = ((B.mu[te[:, 2]] * x["kept"] / 100) ** 2 * m)[rain].sum()
    error = read_json(out, f"forecast_{key}")["models"][TWO]["rmse"] ** 2 * m.sum()
    share = (beta**2 * square / error * 100).tolist()
    say(f"an effect of {e['effect']:.1f}% per step, known exactly: {share[0]:.4f}% of the squared error")
    return {"city": key, "effect": e, "rain_hours": float(rain.mean()), "worth": share}


if __name__ == "__main__":
    q = argparse.ArgumentParser()
    q.add_argument("what", choices=["reach", "planted", "worth"])
    q.add_argument("city", nargs="+")
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--out", default="results")
    q.add_argument("--threads", type=int, default=2)
    q = q.parse_args()
    torch.set_num_threads(q.threads)
    out = Path(q.out)
    for c in q.city:
        t0 = time.time()
        say = lambda s: print(f"  {q.what} {c}: {s} ({time.time() - t0:.0f} s)", flush=True)
        if q.what == "worth":
            r = worth(c, q.data, q.context, say, out)
        else:
            r = {"reach": reach, "planted": planted}[q.what](c, q.data, q.context, say)
        say(json.dumps(clean_json(r)))
        (out / f"doubt_{q.what}_{c}.json").write_text(json.dumps(clean_json(r), separators=(",", ":")))
