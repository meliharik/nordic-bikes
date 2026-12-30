"""The forecasting experiments: one graph against two, does the street matter, and can a city borrow a model.

python -m bikelab.forecast ladder trondheim --data data --context context --out results
python -m bikelab.forecast knowledge trondheim --data data --context context --out results
python -m bikelab.forecast spring trondheim --data data --context context --out results
python -m bikelab.forecast transfer --data data --context context --out results
python -m bikelab.forecast graphs tartu oslo --data data --context context --out results
"""

import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
import torch

from . import context as C, places as P, streets as S, trips as T, twograph as G
from .exposure import simplify
from .geo import haversine
from .util import clean_json

SEEDS = (0, 1, 2)
warnings.filterwarnings("ignore", message=".*[Ss]parse.*")


def panel(key, data, ctx, n_routes=600, extra=False, change=None, season=None):
    """Load a city and build everything the models need, including which routes share streets.

    `change` may alter the rides before anything is counted, for experiments with a known answer.
    `season` replaces the usual dates, to test on other weeks.
    """
    trips, st = T.load(Path(data) / key, *(season or G.SEASON[key])[:2])
    w = C.hourly_weather(ctx, key)
    f = P.station_features(st, ctx, key)
    dep = T.departures(Path(data) / key, len(st))
    c = np.average(np.column_stack([st["lat"], st["lon"]]), axis=0, weights=dep)
    f["center"], f["elev"] = haversine(st["lat"], st["lon"], *c), st["elev"]
    sm = S.load_streets(ctx, key)
    routes, node, trees = S.routes_between(sm, st["lat"].to_numpy(), st["lon"].to_numpy())
    if change:
        trips = change(trips, w, routes)
    A = G.Panel(key, trips, st, w, routes, f, n_routes, season)
    A.link_routes(sm, trees, node)
    A.names = st["name"].iloc[A.sid].tolist()
    A.latlon = st[["lat", "lon"]].iloc[A.sid].to_numpy()
    if extra:
        A.streets, A.trees, A.node, A.routes = sm, trees, node, routes
    return A


def simple(B, te):
    """Forecasts that need no training."""
    A, tau = B.P, te[:, 2]
    usual = B.mu[tau]
    return {
        "same hour last week": np.maximum(A.Y[np.maximum(0, tau - 168)], 0.05),
        "usual level": usual,
        "usual level, scaled by the last day": usual * np.exp(B.lag[te[:, 0], :, 1]),
    }


RUNS = [
    ("network, no graph", 0, "real"),
    ("station graph", 1, "real"),
    ("station and route graph", 2, "real"),
    ("two graphs, streets hidden", 2, "none"),
    ("two graphs, streets shuffled", 2, "shuffled"),
]
PAIRS = [
    ("station graph", "network, no graph"),
    ("station and route graph", "station graph"),
    ("station and route graph", "network, no graph"),
    ("station and route graph", "two graphs, streets hidden"),
    ("station and route graph", "two graphs, streets shuffled"),
    ("station and route graph", "boosted trees"),
    ("boosted trees", "usual level"),
]


SPRING = {  # the same contest in early summer, to see if the answer depends on the weeks of the test
    "oslo": ("2025-03-01", "2026-06-14", 35, 28),
    "bergen": ("2025-03-01", "2026-06-14", 35, 28),
    "trondheim": ("2025-03-20", "2026-06-14", 35, 28),
    "helsinki": ("2024-04-01", "2025-06-15", 35, 28),
}


def ladder(key, data, ctx, log=print, seeds=SEEDS, steps=1500, season=None, runs=RUNS):
    t0 = time.time()
    say = lambda s: log(f"  {key}: {s} ({time.time() - t0:.0f} s)")
    A = panel(key, data, ctx, season=season)
    B = G.Batches(A)
    H = len(A.Y)
    tr, va, te = B.samples(0, A.val_from), B.samples(A.val_from, A.test_from), B.samples(A.test_from, H)
    _, _, _, y, m = B.make(te)
    say(
        f"{A.N} stations, {len(A.ro)} routes carrying {A.coverage:.0%} of trips, {len(tr)} training moments, {len(te)} test moments"
    )
    a, b, test, val = season or G.SEASON[key]
    out = {
        "city": key,
        "stations": A.N,
        "routes": len(A.ro),
        "route_coverage": A.coverage,
        "train_moments": len(tr),
        "test_moments": len(te),
        "mean": float(y[m > 0].mean()),
        "ceiling": G.ceiling(y, m),
        "from": a,
        "to": b,
        "test_days": test,
        "models": {},
        "seeds": len(seeds),
    }
    keep = simple(B, te)
    keep["boosted trees"], out["trees"] = G.boosted(B, tr, va, te)
    each = {}
    for name, p in keep.items():
        out["models"][name] = G.errors(p, y, m, te)
        say(f"{name}: " + brief(out["models"][name]))
    for name, g, infra in runs:
        ps = []
        for s in seeds:
            net, Cs = G.fit(
                [(B, (0, A.val_from), (A.val_from, A.test_from))], g, infra, s, steps, batch=32 if A.N < 150 else 18
            )
            ps.append(G.predict(net, B, te, Cs[0]))
        keep[name] = np.mean(ps, 0)
        each[name] = [G.errors(p, y, m, te)["r2"] for p in ps]
        out["models"][name] = {**G.errors(keep[name], y, m, te), "each_seed": each[name]}
        say(f"{name}: " + brief(out["models"][name]) + f" seeds {np.round(each[name], 4).tolist()}")
    out["gain"] = [
        {
            "better": a,
            "worse": b,
            "squared": paired(keep[a], keep[b], y, m, te),
            "deviance": paired(keep[a], keep[b], y, m, te, G.deviance),
        }
        for a, b in PAIRS
        if a in keep and b in keep
    ]
    for g in out["gain"]:
        say(
            f"{g['better']} against {g['worse']}: "
            + ", ".join(f"{v:.2f}" for v in g["squared"])
            + " | deviance "
            + ", ".join(f"{v:.2f}" for v in g["deviance"])
        )
    out["sample"] = sample(A, {k: keep[k] for k in ("usual level", "boosted trees", "station and route graph")}, te)
    say("done")
    return clean_json(out)


# what a network may look at, one block of columns more in every step
CALENDAR, WEATHER = [0, 1, 2, 3, 4, 5, 6, 11, 14], [7, 8, 9, 10, 12, 13]
KNOWLEDGE = [
    ("the last hours and days", CALENDAR + WEATHER, False),
    ("the calendar", WEATHER, False),
    ("the weather", [], False),
    ("what is around", [], True),
]


class Blind(G.Batches):
    """Model inputs with some columns of the hour (calendar, weather) hidden."""

    def __init__(self, P, hide):
        super().__init__(P)
        self.hide = hide

    def make(self, s):
        X, g, b, y, m = super().make(s)
        g[:, self.hide] = 0
        return X, g, b, y, m


def knowledge(key, data, ctx, log=print, seeds=SEEDS, steps=1500):
    """What does each block of knowledge add to the habit of a stand? The network without a graph, trained four times."""
    t0 = time.time()
    say = lambda s: log(f"  knowledge {key}: {s} ({time.time() - t0:.0f} s)")
    A = panel(key, data, ctx)
    H = len(A.Y)
    out = {"city": key, "seeds": len(seeds), "steps": []}
    last = None
    for name, hide, around in [("the habit", None, False), *KNOWLEDGE]:
        B = Blind(A, hide or [])
        te = B.samples(A.test_from, H)
        _, _, _, y, m = B.make(te)
        if hide is None:
            p = B.mu[te[:, 2]]
        else:
            ps = []
            for s in seeds:
                C1 = G.city_tensors(A)
                if not around:
                    C1["S"] = torch.zeros_like(C1["S"])
                window = [(B, (0, A.val_from), (A.val_from, A.test_from))]
                net, _ = G.fit(window, 0, "real", s, steps, batch=32 if A.N < 150 else 18, tensors=[C1])
                ps.append(G.predict(net, B, te, C1))
            p = np.mean(ps, 0)
        e = G.errors(p, y, m, te)
        day = te[:, 1] == G.HORIZONS.index(24)
        row = {"name": name, "r2": e["r2"], "by_horizon": {h: v["r2"] for h, v in e["by_horizon"].items()}}
        if last is not None:
            row["gain"] = paired(p, last, y, m, te)
            row["gain_day"] = paired(p[day], last[day], y[day], m[day], te[day])
        out["steps"].append(row)
        last = p
        say(f"{name}: " + brief(e))
    return clean_json(out)


def brief(e):
    return f"rmse {e['rmse']:.4f} explained {e['r2']:.4f} deviance {e['deviance']:.4f} city {e['city_miss']:.1f}%"


def paired(a, b, y, m, te, loss=lambda p, y: (p - y) ** 2, rounds=4000):
    """How much smaller is the error of a than of b, in percent, with a band from resampling whole days."""
    day = te[:, 2] // 24
    u, inv = np.unique(day, return_inverse=True)
    ea = np.bincount(inv, (loss(a, y) * m).sum(1))
    eb = np.bincount(inv, (loss(b, y) * m).sum(1))
    i = np.random.default_rng(0).integers(0, len(u), (rounds, len(u)))
    r = 1 - ea[i].sum(1) / eb[i].sum(1)
    return [
        float((1 - ea.sum() / eb.sum()) * 100),
        float(np.quantile(r, 0.025) * 100),
        float(np.quantile(r, 0.975) * 100),
    ]


def sample(A, preds, te, days=10):
    """The last test days as a time line, for the whole city and for its busiest station."""
    k = int(A.Y[A.test_from :].sum(0).argmax())
    out = {"station": A.names[k], "days": days}
    for h in (1, 24):
        q = te[:, 1] == G.HORIZONS.index(h)
        tau = te[q, 2]
        late = tau >= len(A.Y) - days * 24
        t = tau[late]
        o = {"hour": (t + A.d0 * 24).tolist(), "city": A.Y[t].sum(1).tolist(), "one": A.Y[t, k].tolist()}
        for n, p in preds.items():
            p = p[q][late]
            o[n] = {"city": np.round(p.sum(1), 1).tolist(), "one": np.round(p[:, k], 2).tolist()}
        out[f"ahead_{h}"] = o
    return out


def transfer(sources, target, data, ctx, log=print, seeds=SEEDS, histories=(1, 2, 3, 7, 14, 24), steps=2400, nets=None):
    """Can a city with a few days of data borrow a model trained elsewhere?

    Local: trained on the target's own short history. Borrowed: trained on other cities, never on the target.
    Tuned: borrowed, then a few careful steps on the short history. All of them start from the same usual
    level, which keeps learning every night from the target's own finished days. `nets` can hold networks
    from an earlier round, by number of graphs and seed.
    """
    t0 = time.time()
    say = lambda s: log(f"  transfer: {s} ({time.time() - t0:.0f} s)")
    src = [panel(k, data, ctx) for k in sources]
    X = panel(target, data, ctx)
    SB = [G.Batches(a) for a in src]
    prior = np.mean([b.shape48 for b in SB], 0)
    prior = np.where(np.tile(X.open_hour, 2), prior, 0)
    prior = prior / max(prior[np.tile(X.open_hour, 2)].mean(), 1e-9)
    H, first_test = len(X.Y), X.test_from // 24
    say(f"{len(src)} source cities, target {target} with {X.N} stations")
    nets = {} if nets is None else nets
    for g in (1, 2):
        for s in seeds:
            if (g, s) in nets:
                continue
            nets[g, s] = G.fit(
                [(b, (0, b.P.val_from), (b.P.val_from, b.P.test_from)) for b in SB], g, "real", s, steps
            )[0]
            say(f"trained elsewhere, graphs {g}, seed {s}")
    out = {"sources": list(sources), "target": target, "test_days": X.days - first_test, "histories": []}
    for days in histories:
        B = G.Batches(X, first_test - days, prior)
        te = B.samples(X.test_from, H)
        _, _, _, y, m = B.make(te)
        a, cut = X.test_from - days * 24, X.test_from - max(5, days * 24 // 5)
        usual = B.mu[te[:, 2]]
        row = {"days": days, "models": {"usual level": G.errors(usual, y, m, te)}}
        for g, name in ((1, "one graph"), (2, "two graphs")):
            res = {k: [] for k in ("local", "borrowed", "tuned")}
            C1 = [G.city_tensors(X)]
            for s in seeds:
                w = [(B, (a, cut), (cut, X.test_from))]
                res["borrowed"].append(G.predict(nets[g, s], B, te, C1[0]))
                res["local"].append(
                    G.predict(G.fit(w, g, "real", s, 300 + 80 * days, check=50, tensors=C1)[0], B, te, C1[0])
                )
                res["tuned"].append(
                    G.predict(
                        G.fit(
                            w,
                            g,
                            "real",
                            s,
                            100 + 30 * days,
                            lr=3e-4,
                            check=25,
                            start=nets[g, s].state_dict(),
                            tensors=C1,
                        )[0],
                        B,
                        te,
                        C1[0],
                    )
                )
            for k, p in res.items():
                row["models"][f"{k}, {name}"] = {
                    **G.errors(np.mean(p, 0), y, m, te),
                    "each_seed": [G.errors(q, y, m, te)["r2"] for q in p],
                }
        foreign = np.mean(res["borrowed"], 0)  # two graphs
        row["gain"] = {
            "borrowed against usual level": paired(foreign, usual, y, m, te),
            "borrowed against local": paired(foreign, np.mean(res["local"], 0), y, m, te),
        }
        out["histories"].append(row)
        out["ceiling"] = G.ceiling(y, m)
        out["sample"] = sample(X, {"usual level": usual, "station and route graph": foreign}, te, out["test_days"])
        say(f"{days} days: " + ", ".join(f"{k} {v['r2']:.3f}" for k, v in row["models"].items()))
    return clean_json(out)


def graphs(key, data, ctx, n_routes=260):
    """The two graphs of a city in a form a web page can draw."""
    A = panel(key, data, ctx, n_routes, extra=True)
    st = A.streets
    lines = []
    for a, b in zip(A.sid[A.ro], A.sid[A.rd]):
        p = np.array(S.path_nodes(A.trees[a], A.node[b]))
        q = simplify(st.xy[p], 9.0)
        c = np.round(np.column_stack([st.lat[p][q], st.lon[p][q]]) * 1e5).astype(int)
        lines.append(np.vstack([c[:1], np.diff(c, axis=0)]).ravel().tolist())
    top = lambda nb, k=5: [
        [int(j) for j, w in zip(i[np.argsort(-w)][:k], np.sort(w)[::-1][:k]) if w > 0] for i, w in zip(*nb)
    ]
    r = A.route_raw
    return {
        "city": key,
        "sid": A.sid.tolist(),
        "stations": [[n, round(float(a), 5), round(float(b), 5)] for n, (a, b) in zip(A.names, A.latlon)],
        "out": top(A.out_to),
        "alike": top(A.alike),
        "routes": [
            [
                int(a),
                int(b),
                int(f),
                round(float(k) / 1000, 2),
                round(float(bk), 2),
                round(float(sr), 2),
                round(float(up)),
                g,
            ]
            for a, b, f, k, bk, sr, up, g in zip(A.ro, A.rd, r[:, 2], r[:, 0], r[:, 5], r[:, 6], r[:, 3], lines)
        ],
        "route_near": top(A.route_near),
        "coverage": round(A.coverage, 3),
    }


if __name__ == "__main__":
    q = argparse.ArgumentParser()
    q.add_argument("what", choices=["ladder", "knowledge", "spring", "transfer", "graphs"])
    q.add_argument("city", nargs="*")
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--out", default="results")
    q.add_argument("--threads", type=int, default=2)
    q = q.parse_args()
    torch.set_num_threads(q.threads)
    out = Path(q.out)
    out.mkdir(parents=True, exist_ok=True)
    talk = lambda s: print(s, flush=True)
    dump = lambda name, x: (out / f"{name}.json").write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    if q.what == "ladder":
        for c in q.city:
            dump(f"forecast_{c}", ladder(c, q.data, q.context, talk))
    elif q.what == "knowledge":
        for c in q.city:
            dump(f"knowledge_{c}", knowledge(c, q.data, q.context, talk))
    elif q.what == "spring":
        for c in q.city:
            # the shuffled streets are left out: in autumn they never differed from the hidden ones
            dump(f"spring_{c}", ladder(c, q.data, q.context, talk, season=SPRING[c], runs=RUNS[:4]))
    elif q.what == "graphs":
        for c in q.city:
            dump(f"graphs_{c}", graphs(c, q.data, q.context))
    else:
        dump("transfer", transfer(["oslo", "bergen", "trondheim", "helsinki"], "tartu", q.data, q.context, talk))
