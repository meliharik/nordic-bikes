"""What the pages about several cities draw, and every number they print.

    python site/make/compare.py norway --results results
    python site/make/compare.py hub --data data --context context --results results

It puts the numbers of the city pages side by side, so those have to be made first. The page about all five cities also
needs their cleaned rides, because it compares them in the one month that they share.
"""

import argparse
import json
from pathlib import Path

import citymap
import numpy as np
import pandas as pd
from pack import DATA, pack_steps, read, whole, write
from sklearn.linear_model import QuantileRegressor

from bikelab.cities import CITIES
from bikelab.geo import to_xy

NAMES = {"tartu": "Tartu", "helsinki": "Helsinki", "oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim"}
ONE_GRAPH, TWO_GRAPHS = "station graph", "station and route graph"
# the rows of the table at the end, from the page of each city
TABLE = """rides laststands perday maxdayn maxdate mindayn mindate peak recordn once avgmin avgkm farkm pair1min t0
rain_morning machine""".split()


def side_by_side(cities, folder):
    """The numbers of the city pages under names like oslo_rides."""
    F = {}
    for c in cities:
        f = json.loads((Path(folder) / f"{c}.facts.json").read_text())
        F.update({f"{c}_{k}": f[k] for k in TABLE + ["millions", "raindays"] if k in f})
    return F


# ---------- Norway
def norway(folder, a):
    cities = ["oslo", "bergen", "trondheim"]
    F, fall, total = side_by_side(cities, folder), [], 0
    for c in cities:
        study = read(a.results, c)
        total += study["overview"]["trips"]
        rides = {y["year"]: y["trips"] for y in study["years"]}
        of = {y: rides[y] / rides[2019] * 100 for y in range(2019, 2027)}
        fall.append([NAMES[c], [[y, round(v, 1), rides[y]] for y, v in of.items()]])
        F[f"{c}_26"], F[f"{c}_26raw"] = whole(of[2026]), round(of[2026], 1)
    F["rides3m"] = f"{total / 1e6:.0f}"
    return {"fall": fall, "names": [NAMES[c] for c in cities]}, F


# ---------- all five
def july(c, data):
    """July 2019, the one month that all five cities have."""
    begin, end = (int(pd.Timestamp(d).timestamp()) for d in ("2019-07-01", "2019-08-01"))
    t = pd.read_parquet(f"{data}/{c}/trips.parquet", columns=["t", "o"])
    t = t[(t.t >= begin) & (t.t < end)]
    stands = (np.bincount(t.o) >= 31).sum()
    work = ((t.t - begin) // 86400 % 7 < 5).to_numpy()  # it began on a Monday
    hour = ((t.t % 86400) // 3600).to_numpy()[work]
    share = np.bincount(hour, minlength=24) / work.sum() * 100
    return {"day": len(t) / 31, "stand": len(t) / 31 / stands, "hours": [round(float(v), 2) for v in share]}


def in_no_hurry(c, data):
    """Of 100 rides between two different stands, those that take more than half as long again as their way needs."""
    t = pd.read_parquet(f"{data}/{c}/trips.parquet", columns=["o", "d", "dur"])
    r = np.load(f"{data}/{c}/routes.npz")
    t = t[(t.o != t.d) & (t.dur < 3 * 3600)]
    t = t.sample(min(400_000, len(t)), random_state=0)
    metres, up, down = (r[k][t.o.to_numpy(), t.d.to_numpy()] for k in ("metres", "up", "down"))
    ok = np.isfinite(metres) & (metres > 250)
    metres, up, down, y = metres[ok], up[ok], down[ok], np.log(t.dur.to_numpy(float)[ok])
    x = np.column_stack([np.log(metres), np.log(metres) ** 2, up / metres * 100, down / metres * 100])
    some = np.random.default_rng(0).choice(len(y), 15000, replace=False)
    needed = QuantileRegressor(quantile=0.4, alpha=0, solver="highs").fit(x[some], y[some]).predict(x)
    return round(float((np.exp(y - needed) > 1.5).mean()) * 100, 1)


def two_graphs(results):
    """The stands of Tartu and the routes between them, for the drawing of the two graphs."""
    g = read(results, "graphs_tartu")
    centre = CITIES["tartu"].center

    def metres(lat, lon):
        x, y = to_xy(np.atleast_1d(lat), np.atleast_1d(lon), *centre)
        return np.column_stack([np.round(x), np.round(y)]).astype(int)

    stands = [[name, *metres(lat, lon)[0].tolist(), 0, 1] for name, lat, lon in g["stations"]]
    ways = []
    for *_, rides, _, _, _, _, path in g["routes"]:
        q = np.cumsum(np.reshape(path, (-1, 2)), axis=0) / 1e5
        ways.append([rides, pack_steps(metres(q[:, 0], q[:, 1]))])
    return stands, {"out": g["out"], "ways": ways, "near": g["route_near"]}


def hub(folder, a):
    F = side_by_side(NAMES, folder)
    study = {c: read(a.results, c) for c in NAMES}
    model = {c: read(a.results, f"forecast_{c}") for c in NAMES}
    borrowed = read(a.results, "transfer")
    month = {c: july(c, a.data) for c in NAMES}
    late = {c: in_no_hurry(c, a.data) for c in NAMES}
    F["allm"] = f"{sum(study[c]['overview']['trips'] for c in NAMES) / 1e6:.0f}"

    # how much of tomorrow each city shows. In Tartu it is the network that learned elsewhere
    percent = {c: model[c]["models"][TWO_GRAPHS]["r2"] * 100 for c in NAMES}
    best = {c: model[c]["ceiling"] * 100 for c in NAMES}
    last = max(borrowed["histories"], key=lambda q: q["days"])["models"]
    percent["tartu"], best["tartu"] = last["borrowed, two graphs"]["r2"] * 100, borrowed["ceiling"] * 100
    gain = {
        c: next(q["squared"][0] for q in model[c]["gain"] if (q["better"], q["worse"]) == (TWO_GRAPHS, ONE_GRAPH))
        for c in NAMES
    }
    for c in NAMES:
        early, evening = sum(month[c]["hours"][7:9]), sum(month[c]["hours"][18:])
        F.update({f"{c}_july": whole(month[c]["day"]), f"{c}_julyraw": round(month[c]["day"])})
        F.update({f"{c}_early": f"{early:.0f}", f"{c}_earlyraw": round(early, 1), f"{c}_eveningraw": round(evening, 1)})
        F.update({f"{c}_late": whole(late[c]), f"{c}_machine": whole(percent[c])})
        if c != "tartu":
            F[f"{c}_rainraw"] = int(F[f"{c}_rain_morning"])
    for word, name in (("borrowed", "borrowed, two graphs"), ("local", "local, two graphs"), ("usual", "usual level")):
        v = last[name]["r2"] * 100
        F[word], F[word + "raw"] = whole(v), round(v, 1)
    missed = read(a.results, "doubt_planted_bergen")["missed"]
    for word, name in (("found", TWO_GRAPHS), ("foundblind", "two graphs, streets hidden")):
        v = 100 * (1 - missed[name][0])
        F[word], F[word + "raw"] = whole(v), round(v, 1)

    stands, graph = two_graphs(a.results)
    D = {
        "names": list(NAMES.values()),
        "busy": [round(month[c]["stand"], 1) for c in NAMES],
        "busyraw": [round(month[c]["day"]) for c in NAMES],
        "rhythm": [month[c]["hours"] for c in NAMES],
        "hurry": [round(late[c]) for c in NAMES],
        "frost": [[NAMES[c], -int(F[f"{c}_t0"])] for c in ("oslo", "bergen", "trondheim", "helsinki")],
        "slope": [
            [NAMES[c], round(-study[c]["hill_balance"]["per_10m"], 1)]
            for c in ("bergen", "trondheim", "oslo", "helsinki", "tartu")
        ],
        "known": [
            [NAMES[c], round(percent[c], 1), round(best[c], 1)]
            for c in ("tartu", "helsinki", "oslo", "trondheim", "bergen")
        ],
        "stands": stands,
        "map": citymap.build("tartu", a.data, a.context),
        "graph": graph,
        "gain": {NAMES[c]: round(max(0, gain[c]), 2) for c in NAMES},
        "borrow": [
            [
                q["days"],
                *(
                    round(q["models"][m]["r2"] * 100, 1)
                    for m in ("borrowed, two graphs", "local, two graphs", "usual level")
                ),
            ]
            for q in borrowed["histories"]
            if q["days"] >= 3
        ],
    }
    return D, F


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("page", choices=["norway", "hub"])
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--results", default="results")
    q.add_argument("--out", default=DATA)
    a = q.parse_args()
    write(a.page, *{"norway": norway, "hub": hub}[a.page](a.out, a), a.out)
