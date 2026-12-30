"""What the pages show about the forecasts: kinds of stands, pieces of knowledge, two graphs, and the contest of the methods."""

import numpy as np
import pandas as pd
from pack import drawn, likely, pack_steps, whole

from bikelab.cities import KINDS
from bikelab.geo import to_xy
from bikelab.plan import HORIZONS, INFRA, SEASON, SEEDS, SPRING, STATIC

NAMES = {"tartu": "Tartu", "helsinki": "Helsinki", "oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim"}
NO_GRAPH, ONE_GRAPH, TWO_GRAPHS = "network, no graph", "station graph", "station and route graph"
HIDDEN, SHUFFLED = "two graphs, streets hidden", "two graphs, streets shuffled"
HABIT, ADJUSTED, TREES = "usual level", "usual level, scaled by the last day", "boosted trees"
WORDS = ["no", "one", "two", "three", "four", "five", "six"]
KNOWLEDGE = {  # the names of the steps in the study, as the pages say them, long and short
    "the last hours and days": ("The last hours\nand days", "hours"),
    "the calendar": ("The calendar", "calendar"),
    "the weather": ("The weather", "weather"),
    "what is around": ("What is\naround", "place"),
}


PAST = [f"bikes that left {k}" for k in ("in this hour", *(f"{i} hours before" for i in range(1, 6)))]
INPUTS = [  # everything that a stand and a route look at, in the order of the network
    (
        "stand",
        "past",
        PAST
        + [f"bikes that came {k}" for k in ("in this hour", "1 hour before", "2 hours before")]
        + ["same hour yesterday", "same hour last week", "yesterday against the usual", "last week against the usual"]
        + ["the usual level", "the usual level against all stands"]
        + [f"last {k} hours of the {w} against the usual" for w in ("city", "stand") for k in (3, 24, 168)],
    ),
    (
        "stand",
        "hour",
        ["hour, first wave", "hour, second wave", "half day, first wave", "half day, second wave", "weekend", "Friday"]
        + ["holiday", "temperature", "rain", "any rain", "wind", "dark", "clouds", "snow on the ground", "season"]
        + [f"forecast made {h} hours before" for h in HORIZONS],
    ),
    ("stand", "surroundings", [k.replace("_m", ", metres away") for k in STATIC]),
    ("route", "way", ["length", "detour", "rides", "climb", "descent"]),
    ("route", "street", ["cycling infrastructure", "traffic stress", "main roads"]),
]


def tomorrow(q):
    """The share of the ups and downs that a forecast explains one day ahead, in percent."""
    q = q["by_horizon"]["24"]
    return (q["r2"] if isinstance(q, dict) else q) * 100


def sign(v, digits=1):
    v = round(v, digits)
    return f"{'−' if v < 0 else '+' if v > 0 else ''}{abs(v):.{digits}f}"


def signed(lo, hi, digits=1):
    """A likely range around zero as people read it: −0.11 to +0.04"""
    return f"{sign(lo, digits)} to {sign(hi, digits)}"


def gain(forecast, better, worse):
    """By how much one network has less squared error than another, in percent, with its likely range."""
    return next(q["squared"] for q in forecast["gain"] if (q["better"], q["worse"]) == (better, worse))


def kinds(study, D, F):
    """Stands sorted by their hours alone. I gave the kinds their names after looking at the map."""
    t = study["kinds"]
    of, around = {q["sid"]: q["kind"] for q in study["stations"]}, {}
    D["kinds"] = []
    for g in sorted(t["groups"], key=lambda g: -g["am_pull"]):
        name, role = KINDS[g["examples"][0]]
        some = [sid for sid, k in of.items() if k == g["id"]]
        around[role] = g["around"]
        D["kinds"].append({"name": name, "role": role, "hours": np.round(g["dep"], 2).tolist(), "stands": some})
    n = len(t["groups"])
    F.update(kinds=WORDS[n], kindstands=sum(len(q["stands"]) for q in D["kinds"]))
    F.update(kindsagree=f"{t['halves_agree'][str(n)]:.2f}", kindsborder=f"{t['silhouette'][str(n)]:.2f}")
    # do the names fit to what the map knows about the surroundings?
    size = {q["role"]: len(q["stands"]) for q in D["kinds"]}
    others = lambda what, role: (
        sum(around[r][what] * size[r] for r in size if r != role) / sum(size[r] for r in size if r != role)
    )
    times = lambda a, b: f"{a / b:.1f}".removesuffix(".0")
    F["homesmore"] = times(around["home"]["homes"], around["work"]["homes"])
    F["foodmore"] = times(around["centre"]["food"], others("food", "centre"))
    F["officesmore"] = times(around["work"]["offices"], others("offices", "work"))
    F["campusmore"] = times(around["work"]["campus"], around["centre"]["campus"])


def kinds_table(D, s):
    return (
        ["stand", "kind", "latitude", "longitude"],
        [
            [s.name[k], q["name"], round(float(s.lat[k]), 5), round(float(s.lon[k]), 5)]
            for q in D["kinds"]
            for k in q["stands"]
        ],
    )


def looks(knowledge, ceiling, D, F):
    """How far each new piece of knowledge lifts the forecast above the habit of a stand."""
    rest = knowledge["steps"][1:]
    v = [tomorrow(q) for q in knowledge["steps"]]
    fine = lambda x: round(float(x), 4)  # differences of these numbers are printed, so they keep more places
    D["looks"] = {
        "habit": fine(v[0]),
        "best": drawn(ceiling * 100),
        "steps": [[*KNOWLEDGE[q["name"]], fine(x)] for q, x in zip(rest, v[1:])],
    }
    for i, word in enumerate(("hours", "calendar", "weather", "around")):
        F[f"look_{word}"] = sign(v[i + 1] - v[i])
    F.update(look_all=sign(v[-1] - v[0]), look_habit=whole(v[0]), look_end=whole(v[-1]))
    F["look_closed"] = whole((v[-1] - v[0]) / (ceiling * 100 - v[0]) * 100)


def looks_table(knowledge):
    """Every step, one day ahead and as the average of all four horizons, with its likely gain."""
    rows = []
    for q in knowledge["steps"]:
        g = q.get("gain_day", ["", "", ""])
        rows.append(
            [q["name"], round(tomorrow(q), 1), round(q["r2"] * 100, 1), *(round(x, 2) if x != "" else "" for x in g)]
        )
    head = "machine_knows explained_one_day_ahead_percent explained_all_horizons_percent error_removed_percent likely_from likely_to"
    return head.split(), rows


def two_graphs(g, center, D):
    """The stands that the forecast knows, the partners of each, and the busiest routes with those that share their streets."""

    def metres(lat, lon):
        x, y = to_xy(np.atleast_1d(lat), np.atleast_1d(lon), *center)
        return np.column_stack([np.round(x), np.round(y)]).astype(int)

    ways = []
    for *_, rides, _, _, _, _, path in g["routes"]:
        q = np.cumsum(np.reshape(path, (-1, 2)), axis=0) / 1e5
        ways.append([rides, pack_steps(metres(q[:, 0], q[:, 1]))])
    D["graph"] = {
        "at": g["sid"],
        "out": [q[:4] for q in g["out"]],
        "ways": ways,
        "near": [q[:3] for q in g["route_near"]],
    }
    return metres


def graphs_table(g):
    name = [q[0] for q in g["stations"]]
    head = "from to rides km cycle_lane_share traffic_stress climb_m".split()
    return head, [[name[a], name[b], n, km, lane, stress, up] for a, b, n, km, lane, stress, up, _ in g["routes"]]


def streets_or_not(forecast, F):
    """One day ahead: the same network with the streets, without them, and without any graph."""
    m = forecast["models"]
    for word, name in (
        ("withstreets", TWO_GRAPHS),
        ("blindfold", HIDDEN),
        ("nograph", NO_GRAPH),
        ("onegraph", ONE_GRAPH),
        ("trees", TREES),
    ):
        v = tomorrow(m[name])
        F[word], F[word + "raw"] = whole(v), round(v, 1)
    for word, a, b in (
        ("streetgain", TWO_GRAPHS, HIDDEN),
        ("secondgain", TWO_GRAPHS, ONE_GRAPH),
        ("firstgain", ONE_GRAPH, NO_GRAPH),
    ):
        v, *ends = gain(forecast, a, b)
        digits = 1 if abs(v) >= 1 else 2
        F[word], F[word + "range"] = sign(v, digits), signed(*ends, digits)
    F["streetgainplain"] = F["streetgain"].lstrip("+−")
    F["shuffledgain"] = sign(shuffled(forecast), 1)
    F.update(routes=whole(forecast["routes"]), coverage=whole(forecast["route_coverage"] * 100))


def shuffled(forecast):
    """What street details handed to the wrong routes take off the error, against none at all."""
    real, against = (gain(forecast, TWO_GRAPHS, k)[0] / 100 for k in (HIDDEN, SHUFFLED))
    return (1 - (1 - real) / (1 - against)) * 100


# ---------- the page about the thesis
def thesis(a, read, D, F, T):
    """Every drawing of the page about the thesis, from the results of all cities."""
    from bikelab.twograph import Forecaster  # only this page counts the weights of the network, that needs PyTorch

    R = lambda name: read(a.results, name)
    model = {c: R(f"forecast_{c}") for c in NAMES}
    spring = {c: R(f"spring_{c}") for c in SPRING}
    know = {c: R(f"knowledge_{c}") for c in NAMES}
    study, extras = {c: R(c) for c in NAMES}, {c: R(f"extras_{c}") for c in NAMES}
    order = ["tartu", "helsinki", "oslo", "bergen", "trondheim"]
    season = lambda c, k: "in July" if c == "tartu" else ("in autumn", "in early summer")[k]

    # one stand, one week
    q = model["oslo"]["sample"]
    at, real, guess = (q["ahead_24"][k] for k in ("hour", "one", TWO_GRAPHS))
    guess = guess["one"]
    days = {
        d: [i for i, h in enumerate(at) if h // 24 == d and 5 <= h % 24 <= 23] for d in sorted({h // 24 for h in at})
    }
    days = {d: i for d, i in days.items() if len(i) >= 15}
    shown = list(days)[-7:]
    D["one"] = {"stand": q["station"], "hours": [at[i] % 24 for i in days[shown[0]]], "days": []}
    rows = []
    for d in shown:
        date = pd.Timestamp(d * 86400, unit="s")
        r, g = [int(real[i]) for i in days[d]], [round(guess[i], 1) for i in days[d]]
        D["one"]["days"].append(
            {"day": date.strftime("%A"), "date": date.day, "month": date.strftime("%B"), "real": r, "model": g}
        )
        rows += [[date.strftime("%Y-%m-%d"), at[i] % 24, int(real[i]), guess[i]] for i in days[d]]
    T["one"] = (["date", "hour", "bikes_left", "forecast_one_day_before"], rows)
    F.update(
        one=q["station"],
        one_most=max(r[2] for r in rows),
        one_month=pd.Timestamp(shown[-1] * 86400, unit="s").strftime("%B %Y"),
    )

    # what a lane along the way does
    D["lanes"] = []
    for c in NAMES:
        b, se = (study[c]["gravity"][k]["bike_share"] for k in ("coef", "se"))
        D["lanes"].append([NAMES[c], *drawn([100 * (np.exp(b + k * se) - 1) for k in (0, -1.96, 1.96)])])
        F[f"{c}_lane"], F[f"{c}_lanerange"] = whole(D["lanes"][-1][1]), likely(*D["lanes"][-1][2:])
    D["lanes"].sort(key=lambda q: q[1])
    F.update(
        lanelow=whole(D["lanes"][0][1]),
        lanehigh=whole(D["lanes"][-1][1]),
        lanelowcity=D["lanes"][0][0],
        lanehighcity=D["lanes"][-1][0],
    )
    T["lanes"] = (
        ["city", "more_rides_percent", "likely_from", "likely_to"],
        [[n, *(round(v, 1) for v in q)] for n, *q in D["lanes"]],
    )

    # learning, choosing, exam
    D["exam"], rows = [], []
    for k, dates in ((0, SEASON), (1, SPRING)):
        for c in order:
            if c not in dates:
                continue
            first, last, test, val = dates[c]
            first, last = pd.Timestamp(first), pd.Timestamp(last)
            exam, choose = last - pd.Timedelta(days=test - 1), last - pd.Timedelta(days=test + val - 1)
            learn = (choose - first).days
            say = lambda d: d.strftime("%-d %B %Y")
            D["exam"].append(
                {
                    "name": NAMES[c],
                    "season": season(c, k)[3:],
                    "learn": round(learn / 7, 2),
                    "choose": round(val / 7, 2),
                    "test": round(test / 7, 2),
                }
                | {"from": say(first), "val": say(choose), "exam": say(exam), "to": say(last)}
            )
            r = (spring if k else model)[c]
            rows.append(
                [
                    NAMES[c],
                    season(c, k)[3:],
                    *(d.strftime("%Y-%m-%d") for d in (first, choose, exam, last)),
                    r["stations"],
                    r["test_moments"],
                ]
            )
    T["exam"] = ("city season learns_from chooses_from tested_from until stands moments_forecast".split(), rows)
    asked = sum(r["stations"] * r["test_moments"] for r in [*model.values(), *spring.values()])
    s, moves = len(SEEDS), len(R("transfer")["histories"])
    # the ladder has five networks, in spring four, knowledge four, borrowing two that travel and four for every history
    trained = s * (5 * len(model) + 4 * len(spring) + 4 * len(know) + 2 + 4 * moves + 2 + 3)
    F.update(asked=f"{asked / 1e6:.1f}", networks=trained, exams=len(D["exam"]))
    F["examstands"] = whole(sum(r["stations"] for r in model.values()))
    net = Forecaster(15 + len(HORIZONS), len(STATIC), 5 + len(INFRA), 2)
    F["weights"] = whole(sum(p.numel() for p in net.parameters()))

    T["network"] = (["seen_by", "kind", "input"], [[a, b, x] for a, b, some in INPUTS for x in some])

    # the contest
    steps = [
        (HABIT, "The usual\nday", "habit"),
        (ADJUSTED, "Adjusted to\nyesterday", "adj."),
        (TREES, "Boosted\ntrees", "trees"),
        (NO_GRAPH, "Neural\nnetwork", "net"),
        (ONE_GRAPH, "+ graph\nof stands", "+1"),
        (TWO_GRAPHS, "+ graph\nof routes", "+2"),
    ]
    cities = [
        [NAMES[c], drawn([tomorrow(model[c]["models"][k]) for k, *_ in steps]), drawn(model[c]["ceiling"] * 100)]
        for c in order
    ]
    D["contest"] = {"names": [q[1] for q in steps], "short": [q[2] for q in steps], "cities": cities}
    every = ["same hour last week", HABIT, ADJUSTED, TREES, NO_GRAPH, ONE_GRAPH, TWO_GRAPHS, HIDDEN, SHUFFLED]
    rows = []
    for k, results in ((0, model), (1, spring)):
        for c in order:
            for name in every if c in results else []:
                if name in results[c]["models"]:
                    m = results[c]["models"][name]
                    rows.append(
                        [
                            NAMES[c],
                            season(c, k)[3:],
                            name,
                            *(round(v, 1) for v in (tomorrow(m), m["r2"] * 100, m["by_horizon"]["1"]["r2"] * 100)),
                        ]
                    )
            if c in results:
                rows.append(
                    [NAMES[c], season(c, k)[3:], "the best possible", *[round(results[c]["ceiling"] * 100, 1)] * 3]
                )
    T["contest"] = ("city season method explained_one_day_ahead_percent all_horizons one_hour_ahead".split(), rows)
    words = {
        HABIT: "habit",
        ADJUSTED: "adjusted",
        TREES: "trees",
        NO_GRAPH: "net",
        ONE_GRAPH: "one",
        TWO_GRAPHS: "two",
        HIDDEN: "blind",
    }
    for k, results in (("", model), ("_s", spring)):
        for c, r in results.items():
            for name, w in words.items():
                F[f"{c}_{w}{k}"] = f"{tomorrow(r['models'][name]):.1f}"
            F[f"{c}_best{k}"] = f"{r['ceiling'] * 100:.1f}"
            F[f"{c}_catch{k}"] = whole(tomorrow(r["models"][ADJUSTED]) - tomorrow(r["models"][HABIT]))
    big = [c for c in order if c != "tartu"]
    learns = lambda r: tomorrow(r["models"][TREES]) - tomorrow(r["models"][HABIT])
    pays, summer = {c: learns(model[c]) for c in big}, [learns(r) for r in spring.values()]
    top = max(pays, key=pays.get)
    rest = [v for c, v in pays.items() if c != top] + summer
    F.update(payslow=whole(min(rest)), paysrest=whole(max(rest)), payshigh=whole(pays[top]), payscity=NAMES[top])
    F.update(payslow_s=whole(min(summer)), payshigh_s=whole(max(summer)))
    for word, x, y in (("first", ONE_GRAPH, NO_GRAPH), ("second", TWO_GRAPHS, ONE_GRAPH)):
        v = [gain(r[c], x, y)[0] for r in (model, spring) for c in big if c in r]
        F[f"{word}most"], F[f"{word}low"], F[f"{word}high"] = f"{max(map(abs, v)):.1f}", sign(min(v)), sign(max(v))
        F[f"tartu_{word}"] = sign(gain(model["tartu"], x, y)[0])

    # the same network without the street details
    D["hidden"] = []
    for c in order:
        for k, results in ((0, model), (1, spring)):
            if c in results:
                D["hidden"].append(
                    [NAMES[c], *(round(v, 3) for v in gain(results[c], TWO_GRAPHS, HIDDEN)), season(c, k)[3:]]
                )
    T["hidden"] = (
        "city season error_removed_by_the_streets_percent likely_from likely_to error_removed_by_the_second_graph_percent likely_from likely_to".split(),
        [
            [
                n,
                when,
                v,
                lo,
                hi,
                *(round(x, 3) for x in gain((spring if "summer" in when else model)[n.lower()], TWO_GRAPHS, ONE_GRAPH)),
            ]
            for n, v, lo, hi, when in D["hidden"]
        ],
    )
    F["hiddenmost"] = f"{max(abs(q[1]) for q in D['hidden'] if q[0] != 'Tartu'):.2f}"
    tartu = next(q for q in D["hidden"] if q[0] == "Tartu")
    F.update(tartu_streets=f"{tartu[1]:.1f}", tartu_streetsrange=signed(tartu[2], tartu[3]))
    F["tartu_shuffled"] = (
        f"{gain(model['tartu'], TWO_GRAPHS, HIDDEN)[0] - gain(model['tartu'], TWO_GRAPHS, SHUFFLED)[0]:.1f}"
    )

    # a rule that I planted
    planted = R("doubt_planted_bergen")
    D["blind"] = []
    for name, long, short, word in (
        (HABIT, "The habit\nof the stand", "habit", "foundhabit"),
        (HIDDEN, "The machine,\nstreets hidden", "hidden", "foundblind"),
        (TWO_GRAPHS, "The machine\nwith streets", "streets", "found"),
    ):
        miss, half = planted["missed"][name]
        D["blind"].append([long, short, *drawn([100 * (1 - miss), 100 * (1 - miss - half), 100 * (1 - miss + half)])])
        F[word], F[word + "range"] = whole(100 * (1 - miss)), likely(100 * (1 - miss - half), 100 * (1 - miss + half))
    F["erased"] = whole(planted["erased"] * 100)
    T["blind"] = (
        ["forecast", "part_of_the_rule_found_percent", "likely_from", "likely_to"],
        [[q[0].replace("\n", " "), *(round(v, 1) for v in q[2:])] for q in D["blind"]],
    )
    reach = R("doubt_reach_trondheim")
    F.update(reachroutes=whole(reach["routes"]), reachshare=whole(reach["coverage"] * 100))
    F.update(reachgain=f"{reach['second'][0]:.1f}", reachrange=signed(*reach["second"][1:], 2))
    F["worth"] = f"{R('doubt_worth_helsinki')['worth'][0]:.2f}"

    # what each piece of knowledge adds
    D["pieces"] = {
        "names": [q[0] for q in KNOWLEDGE.values()],
        "short": [q[1] for q in KNOWLEDGE.values()],
        "cities": [],
    }
    rows = []
    for c in order:
        v = [tomorrow(q) for q in know[c]["steps"]]
        D["pieces"]["cities"].append([NAMES[c], drawn(v[0]), [round(b - a, 1) for a, b in zip(v, v[1:])]])
        head, some = looks_table(know[c])
        rows += [[NAMES[c], *r] for r in some]
    T["pieces"] = (["city", *head], rows)

    # stands without a past
    D["fresh"] = []
    for c in NAMES:
        q = extras[c]["newcomer"]
        around, streets = (q["steps"][k]["r2"] * 100 for k in ("what is around", "the streets"))
        D["fresh"].append([NAMES[c], *drawn([around, streets, *(100 * v for v in q["streets_add"])])])
        F[f"{c}_fresh"], F[f"{c}_freshrange"] = (
            sign(100 * q["streets_add"][0]),
            signed(*(100 * v for v in q["streets_add"][1:])),
        )
    D["fresh"].sort(key=lambda q: -q[1])
    T["fresh"] = (
        "city stands place_percent surroundings_percent streets_percent streets_shuffled_percent streets_add_points likely_from likely_to".split(),
        [
            [
                NAMES[c],
                extras[c]["newcomer"]["stations"],
                *(round(q["r2"] * 100, 1) for q in extras[c]["newcomer"]["steps"].values()),
                *(round(100 * v, 1) for v in extras[c]["newcomer"]["streets_add"]),
            ]
            for c in NAMES
        ],
    )

    # Tartu with a network from elsewhere
    borrowed = R("transfer")
    D["borrow"] = [
        [q["days"], *drawn([tomorrow(q["models"][m]) for m in ("borrowed, two graphs", "local, two graphs", HABIT)])]
        for q in borrowed["histories"]
        if q["days"] >= 3
    ]
    T["borrow"] = (
        ["days_of_local_rides", "trained_elsewhere", "trained_in_tartu", "the_usual_day"],
        [[q[0], *(round(v, 1) for v in q[1:])] for q in D["borrow"]],
    )
    last = max(borrowed["histories"], key=lambda q: q["days"])
    for word, name in (("borrowed", "borrowed, two graphs"), ("local", "local, two graphs"), ("usual", HABIT)):
        v = tomorrow(last["models"][name])
        F[word], F[word + "raw"] = whole(v), round(v, 1)
    F["borrowgain"], F["borrowrange"] = (
        f"{last['gain']['borrowed against usual level'][0]:.0f}",
        likely(*last["gain"]["borrowed against usual level"][1:]),
    )
    F["learned"] = f"{sum(study[c]['overview']['trips'] for c in NAMES) / 1e6:.0f}"
