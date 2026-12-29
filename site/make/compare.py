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
from pack import DATA, DAYS, drawn, likely, pack_steps, read, tidy, whole, write
from sklearn.linear_model import QuantileRegressor

from bikelab.cities import CITIES
from bikelab.geo import to_xy

NAMES = {"tartu": "Tartu", "helsinki": "Helsinki", "oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim"}
ONE_GRAPH, TWO_GRAPHS = "station graph", "station and route graph"
# the rows of the table at the end, from the page of each city
TABLE = """rides published laststands perday maxdayn maxdate mindayn mindate peak recordn once avgmin halfmin avgkm farkm
pair1min t0 t0range rain_morning rain_morning_range per10 per10range climb1 climb1range vanlow vanhigh tidebikes tidehour
weathermost machine usual adjusted ceiling""".split()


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
        fall.append([NAMES[c], [[y, drawn(v), rides[y]] for y, v in of.items()]])
        F[f"{c}_26"], F[f"{c}_26raw"] = whole(of[2026]), round(of[2026], 1)
    F["rides3m"] = f"{total / 1e6:.0f}"
    before, after = (sum(q[i][2] for _, q in fall) for i in (0, -1))
    F["gone"] = whole((1 - after / before) * 100)

    # the share of workday rides that start in rush hour, from the first full year on
    study_of = {c: read(a.results, c) for c in cities}
    study = {c: {y["year"]: y for y in study_of[c]["years"]} for c in cities}
    F["weathermax"] = whole(max(abs(y["weather"]) for c in cities for y in study_of[c]["weather"]["years"]))
    years, hops = list(range(2019, 2027)), []
    rush = [[NAMES[c], [[y, drawn(study[c][y]["rush_share"] * 100)] for y in years]] for c in cities]
    for c in cities:
        for y in (2019, 2020, 2023, 2026):
            v = study[c][y]["rush_share"] * 100
            F[f"{c}_rush{y}"], F[f"{c}_rush{y}raw"] = whole(v), round(v, 1)
        left = read(a.results, f"extras_{c}")["left"]["distance"]
        hops.append([NAMES[c], [[b["from"], b["to"], drawn(b["change"])] for b in left]])
        F[f"{c}_short"], F[f"{c}_long"] = whole(-left[0]["change"]), whole(-left[-1]["change"])
        F[f"{c}_shortraw"], F[f"{c}_longraw"] = round(-left[0]["change"], 1), round(-left[-1]["change"], 1)
        F[f"{c}_rush"], F[f"{c}_free"] = (whole(study[c][2026][k] * 100) for k in ("rush_share", "weekend_ratio"))
        usual = {y["year"]: y for y in study_of[c]["weather"]["years"]}
        F[f"{c}_calm"] = whole(usual[2026]["normal"] / usual[2019]["normal"] * 100)
    for word, k in (("short", 0), ("long", -1)):
        loss = [-q[k][2] for _, q in hops]
        F[f"{word}range"] = likely(min(loss), max(loss))
    D = {"fall": fall, "rush": rush, "hops": hops, "names": [NAMES[c] for c in cities]}
    T = {
        "fall": (
            ["city", "year", "rides", "when_2019_is_100"],
            tidy([name, y, n, v] for name, q in fall for y, v, n in q),
        ),
        "commute": (
            ["city", "year", "rush_hour_share_percent"],
            tidy([name, y, v] for name, q in rush for y, v in q),
        ),
        "hops": (
            ["city", "from_km", "to_km", "change_2019_to_2023_percent"],
            [[name, x if x > 0.01 else 0, y if y < 20 else "", round(v, 1)] for name, q in hops for x, y, v in q],
        ),
    }
    return D, F, T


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
    return float((np.exp(y - needed) > 1.5).mean()) * 100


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
    tomorrow = lambda q: q["by_horizon"]["24"]["r2"] * 100  # the forecast made one day before
    percent = {c: tomorrow(model[c]["models"][TWO_GRAPHS]) for c in NAMES}
    best = {c: model[c]["ceiling"] * 100 for c in NAMES}
    last = max(borrowed["histories"], key=lambda q: q["days"])["models"]
    percent["tartu"], best["tartu"] = tomorrow(last["borrowed, two graphs"]), borrowed["ceiling"] * 100
    gain = {
        c: next(q["squared"][0] for q in model[c]["gain"] if (q["better"], q["worse"]) == (TWO_GRAPHS, ONE_GRAPH))
        for c in NAMES
    }
    for c in NAMES:
        early, evening = sum(month[c]["hours"][7:9]), sum(month[c]["hours"][18:])
        F.update({f"{c}_july": whole(month[c]["day"]), f"{c}_julyraw": round(month[c]["day"])})
        F.update({f"{c}_early": f"{early:.0f}", f"{c}_earlyraw": round(early, 1), f"{c}_eveningraw": round(evening, 1)})
        F.update({f"{c}_late": whole(late[c]), f"{c}_machine": whole(percent[c])})
        F.update({f"{c}_stand": whole(month[c]["stand"]), f"{c}_ceiling": whole(best[c])})
        if c != "tartu":
            F[f"{c}_rainraw"] = int(F[f"{c}_rain_morning"])
    for word, name in (("borrowed", "borrowed, two graphs"), ("local", "local, two graphs"), ("usual", "usual level")):
        v = tomorrow(last[name])
        F[word], F[word + "raw"] = whole(v), round(v, 1)
    F["gainmost"] = f"{max(gain[c] for c in NAMES if c != 'tartu'):.1f}"
    missed = read(a.results, "doubt_planted_bergen")["missed"]
    for word, name in (("found", TWO_GRAPHS), ("foundblind", "two graphs, streets hidden")):
        v = 100 * (1 - missed[name][0])
        F[word], F[word + "raw"] = whole(v), round(v, 1)

    # an average week of each city, as shares of its own rides
    weeks = []
    for c in NAMES:
        w = np.array(study[c]["week"])
        weeks.append([NAMES[c], np.round(w / w.sum() * 1000, 1).ravel().tolist()])

    # what the same slope costs: rides between the same two stands, up against down
    kinds = read(a.results, "extras_tartu")["kinds"]
    slopes = {NAMES[c]: study[c]["hill_speed"]["bands"] for c in ("oslo", "bergen", "trondheim", "helsinki")}
    slopes |= {
        "Tartu, regular": kinds["regular"]["climb"]["bands"],
        "Tartu, electric": kinds["electric"]["climb"]["bands"],
    }
    climb = [
        [
            name,
            [[(b["from"] + b["to"]) / 2, *drawn([b[k] for k in ("slower", "low", "high")]), b["pairs"]] for b in bands],
        ]
        for name, bands in slopes.items()
        for bands in [[b for b in bands if b["to"] <= 3]]
    ]
    for name, word in [(NAMES[c], c) for c in ("oslo", "bergen", "trondheim", "helsinki")] + [
        ("Tartu, regular", "regular"),
        ("Tartu, electric", "electric"),
    ]:
        b = next(b for b in slopes[name] if b["from"] == 1)
        F[f"{word}_up"], F[f"{word}_uprange"] = whole(b["slower"]), likely(b["low"], b["high"])
        F[f"{word}_upraw"] = round(b["slower"], 1)
    for c in NAMES:
        last_year = study[c]["years"][-1]
        F[f"{c}_rush"], F[f"{c}_rushraw"] = (
            whole(last_year["rush_share"] * 100),
            round(last_year["rush_share"] * 100, 1),
        )
        F[f"{c}_free"], F[f"{c}_freeraw"] = (
            whole(last_year["weekend_ratio"] * 100),
            round(last_year["weekend_ratio"] * 100, 1),
        )
        if c != "tartu":
            F[f"{c}_weather"] = f"{max(abs(y['weather']) for y in study[c]['weather']['years']):.0f}"
    F["pairsall"] = whole(sum(study[c]["hill_speed"]["pairs"] for c in NAMES))

    stands, graph = two_graphs(a.results)
    D = {
        "names": list(NAMES.values()),
        "busy": drawn([month[c]["stand"] for c in NAMES]),
        "busyraw": [round(month[c]["day"]) for c in NAMES],
        "rhythm": [month[c]["hours"] for c in NAMES],
        "hurry": [round(late[c]) for c in NAMES],
        "frost": [[NAMES[c], -int(F[f"{c}_t0"])] for c in ("oslo", "bergen", "trondheim", "helsinki")],
        "slope": [
            [NAMES[c], drawn(-study[c]["hill_balance"]["per_10m"])]
            for c in ("bergen", "trondheim", "oslo", "helsinki", "tartu")
        ],
        "known": [
            [NAMES[c], *drawn([percent[c], best[c]])] for c in ("tartu", "helsinki", "oslo", "trondheim", "bergen")
        ],
        "stands": stands,
        "map": citymap.build("tartu", a.data, a.context),
        "graph": graph,
        "gain": {NAMES[c]: round(max(0, gain[c]), 2) for c in NAMES},
        "borrow": [
            [
                q["days"],
                *drawn(
                    [tomorrow(q["models"][m]) for m in ("borrowed, two graphs", "local, two graphs", "usual level")]
                ),
            ]
            for q in borrowed["histories"]
            if q["days"] >= 3
        ],
        "weeks": weeks,
        "weekrush": [int(F[f"{c}_rush"]) for c in NAMES],
        "climb": climb,
    }
    ranks = [ONE_GRAPH, TWO_GRAPHS, "boosted trees", "network, no graph", "two graphs, streets hidden", "usual level"]
    T = {
        "busy": (
            ["city", "rides_a_day_at_each_stand", "rides_a_day"],
            tidy(zip(D["names"], D["busy"], D["busyraw"])),
        ),
        "rhythm": (["hour", *D["names"]], [[h, *(r[h] for r in D["rhythm"])] for h in range(24)]),
        "weeks": (
            ["city", "weekday", *(f"{h}:00" for h in range(24))],
            [[name, DAYS[d], *w[24 * d : 24 * d + 24]] for name, w in weeks for d in range(7)],
        ),
        "hurry": (["city", "rides_in_no_hurry_percent"], tidy([NAMES[c], late[c]] for c in NAMES)),
        "frost": (
            ["city", "rides_at_freezing_point_percent", "steady_rain_on_a_workday_morning_percent"],
            [[name, v, -int(F[f"{name.lower()}_rain_morning"])] for name, v in D["frost"]],
        ),
        "slope": (
            ["city", "bikes_lost_for_ten_metres_of_height_percent", "likely_from", "likely_to"],
            [
                [name, *(round(-study[name.lower()]["hill_balance"][k], 2) for k in ("per_10m", "hi", "lo"))]
                for name, _ in D["slope"]
            ],
        ),
        "climb": (
            ["city", "slope_percent", "extra_time_uphill_percent", "likely_from", "likely_to", "pairs_of_stands"],
            [[name, v[0], *tidy([v[1:]])[0]] for name, q in climb for v in q],
        ),
        "known": (
            ["city", "best_possible_percent", *(k.replace(" ", "_").replace(",", "") for k in ranks)],
            [
                [
                    NAMES[c],
                    round(model[c]["ceiling"] * 100, 1),
                    *(round(tomorrow(model[c]["models"][k]), 1) for k in ranks),
                ]
                for c in NAMES
            ],
        ),
        "graphs": (
            ["stand", *(f"partner_{k}" for k in range(1, 5))],
            [[s[0], *(stands[j][0] for j in q[:4])] for s, q in zip(stands, graph["out"])],
        ),
        "gain": (["city", "error_removed_by_the_graph_of_routes_percent"], [[k, v] for k, v in D["gain"].items()]),
        "borrow": (
            ["days_of_local_rides", "trained_elsewhere", "trained_in_tartu", "the_usual_day"],
            tidy(D["borrow"]),
        ),
    }
    return D, F, T


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("page", choices=["norway", "hub"])
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--results", default="results")
    q.add_argument("--out", default=DATA)
    a = q.parse_args()
    data, facts, tables = {"norway": norway, "hub": hub}[a.page](a.out, a)
    write(a.page, data, facts, a.out, tables)
