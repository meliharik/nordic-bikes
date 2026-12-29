"""The parts of each page that need a human eye: names for the station groups, the story behind odd days, sources."""

import numpy as np
import pandas as pd

TYPE_NAMES = {  # named after the first example station, so a rerun with other groups fails loudly
    "Helga Helgesens plass": "Homes with cafes",
    "Torggata": "Inner city",
    "Vippetangen vest": "Offices",
    "Alexander Kiellands Plass": "Homes",
    "Huk 2": "Beach and museums",
    "Busstasjonen 1 Nord": "Bus station and arena",
    "St. Jakobs Plass": "Offices",
    "John Lunds plass": "University hill",
    "Torgallmenningen": "City centre",
    "Nykirken": "Homes",
    "Sompasaari": "Homes",
    "Itämerentori": "Stations and hubs",
    "Arielinkatu": "Beaches, parks, stadium",
    "Aalto-yliopisto (M), Korkeakouluaukio": "Campus and offices",
    "Ympyrätalo": "Late nights in Kallio and around",
    "Lademoparken": "Homes, later start",
    "Studentersamfundet": "Centre and student life",
    "Høyskoleringen": "Campus",
    "Skansen": "Homes",
    "Pirbadet": "Harbour and station",
}


def types(P, order=lambda g: -g["am_pull"]):
    for c in P.values():
        for g in c["types"]["groups"]:
            g["label"] = TYPE_NAMES[g["examples"][0]]
        c["types"]["groups"].sort(key=order)


def lines(R, key, *names):
    return {f"{n}_{key}.json": R(f"{n}_{key}") for n in names if R(f"{n}_{key}")}


def on(c, date):
    """Rides on a day and what the day model expected."""
    for s in ("busy", "quiet"):
        for d in c["odd"][s]:
            if d["date"] == date:
                return d
    return None


def daily(c, date):
    i = (pd.Timestamp(date) - pd.Timestamp(c["daily"]["start"])).days
    return c["daily"]["trips"][i]


def norway(R, P):
    types(P)
    o, b, t = P["oslo"], P["bergen"], P["trondheim"]
    M = o["matches"]
    half = 0
    for m in M:
        z = -m["first"] // m["step"]
        m["day"] = pd.Timestamp(m["kick"]).strftime("%-d %B")
        m["clock"] = m["kick"][11:]
        half += m["trips"][z + 3] > m["trips"][z + 2]
        # the busiest hour that starts within an hour of the planned end
        w = 60 // m["step"]
        s = z + 7
        best = max(range(s, s + 6), key=lambda i: sum(m["trips"][i : i + w]))
        m["rush"], m["rush_usual"] = sum(m["trips"][best : best + w]), sum(m["usual"][best : best + w])
        m["rush_from"] = (pd.Timestamp(m["kick"]) + pd.Timedelta(minutes=m["first"] + best * m["step"])).strftime(
            "%H:%M"
        )
        m["times"] = m["rush"] / max(1, m["rush_usual"])
    left = {k: P[k]["left"] for k in P}
    short = [left[k]["distance"][0]["change"] for k in P]
    far = [
        np.average([q["change"] for q in left[k]["distance"][5:]], weights=[q["n"] for q in left[k]["distance"][5:]])
        for k in P
    ]
    ctx = {
        "o": o,
        "b": b,
        "t": t,
        "M": M,
        "half": half,
        "short": sorted(short),
        "far": sorted(far),
        "total": sum(c["overview"]["trips"] for c in P.values()),
        "on": on,
        "daily": daily,
        "year": lambda c, y: next(q for q in c["years"] if q["year"] == y),
        "exp": lambda v: float((np.exp(v) - 1) * 100),
        "temp": lambda c, x: curve(c["weather"]["temp"], x),
        "rain": lambda c, x: curve(c["weather"]["rain"], x),
        "band": lambda c, a: next((q["slower"] for q in c["slope"]["bands"] if q["from"] == a), None),
    }
    dm = o["dest"]["models"]
    best = "habit and network" if "habit and network" in dm else "neural network"
    gain = [
        (P[k]["dest"]["models"][best]["top5"] - P[k]["dest"]["models"]["habit, updated nightly"]["top5"]) * 100
        for k in P
    ]
    ctx["net_words"] = f"between {min(gain):.1f} and {max(gain):.1f} points more" if min(gain) > 0 else "almost nothing"
    ctx["fc_text"] = graph_words(P)
    files = {}
    for k in P:
        files.update(lines(R, k, "day", "water", "demo"))
    return {"ctx": ctx, "pack": {"start": {k: start_station(R(f"demo_{k}"), P[k]) for k in P}}, "files": files}


def helsinki(R, P):
    types(P)
    h, crowd = P["helsinki"], R("crowds_helsinki")
    C = crowd["diary"]
    clock = lambda e, i: pd.Timestamp(e["from"]) + pd.Timedelta(hours=i)

    def peak(k, n=1):
        """The strongest hours of a diary entry: when they began, rides, usual rides."""
        e = C[k]
        i = max(range(len(e["trips"]) - n + 1), key=lambda i: sum(e["trips"][i : i + n]) - sum(e["usual"][i : i + n]))
        return {
            "at": clock(e, i).strftime("%H:%M"),
            "n": sum(e["trips"][i : i + n]),
            "usual": sum(e["usual"][i : i + n]),
        }

    names = {s["sid"]: s for s in h["stations"]}
    party = [
        {
            "date": p["date"],
            "year": int(p["date"][:4]),
            "stands": [
                [names[i]["name"], names[i]["lat"], names[i]["lon"], a, u] for i, a, u in p["stands"] if i in names
            ],
        }
        for p in crowd["party"]
    ]
    others = {k: R(f"extras_{k}")["left"]["workday"] for k in ("oslo", "bergen")}
    gap = h["rail"]["gap"]
    pairs = {}
    for q in R("helsinki")["top_routes"]:
        k = tuple(sorted((q["a"], q["b"])))
        pairs.setdefault(
            k,
            {
                "a": q["from"],
                "b": q["to"],
                "km": q["km"],
                "trips": q["trips"] + q["back"],
                "rail": [gap[q["a"]] <= h["rail"]["metres"], gap[q["b"]] <= h["rail"]["metres"]],
            },
        )
    pairs = sorted(pairs.values(), key=lambda q: -q["trips"])
    ctx = {
        "h": h,
        "crowd": crowd,
        "peak": peak,
        "yearly": crowd["yearly"],
        "on": on,
        "daily": daily,
        "pairs": pairs,
        "oslo_left": others["oslo"],
        "bergen": R("bergen"),
        "oslo": R("oslo"),
        "year": lambda y: next(q for q in h["years"] if q["year"] == y),
        "exp": lambda v: float((np.exp(v) - 1) * 100),
        "at": lambda v, a, b: float(np.mean([q for q in v[a:b] if q is not None])),
        "temp": lambda x: curve(h["weather"]["temp"], x),
        "band": lambda a: next((q["slower"] for q in h["slope"]["bands"] if q["from"] == a), None),
        "week": {q["date"]: q for q in h["strike"]["week"]},
    }
    if "dest" in h:
        dm = h["dest"]["models"]
        ctx["net_gain"] = (dm["habit and network"]["top5"] - dm["habit, updated nightly"]["top5"]) * 100
    if "forecast" in h:
        ctx["fc_text"] = graph_words(P)
    d = R("demo_helsinki")
    pack = {
        "crowd": {k: crowd[k] for k in ("diary", "yearly")},
        "party": party,
        "others": r_round(others),
        "explained": [
            [n, r["weather"]["explained"], c]
            for n, r, c in (
                ("Helsinki", R("helsinki"), "#c69612"),
                ("Oslo", R("oslo"), "#2d69de"),
                ("Bergen", R("bergen"), "#1daa8d"),
                ("Trondheim", R("trondheim"), "#db2c2f"),
            )
        ],
    }
    if d:
        pack["start"] = {"helsinki": start_station(d, h, least=600)}
    return {
        "ctx": ctx,
        "pack": pack,
        "files": {**lines(R, "helsinki", "day", "water", "demo"), "kallio.json": R("party_helsinki")},
    }


def r_round(x):
    return {k: [None if v is None else round(v, 1) for v in q] for k, q in x.items()}


def start_station(demo, c, slot="1", least=60):
    """A busy station whose morning rides are fairly predictable, to open the demo with."""
    name = {str(s["sid"]): s for s in c["stations"]}
    ok = [
        (sum(q[1] for q in v[slot][1:6]), k) for k, v in demo.items() if slot in v and v[slot][0] >= least and k in name
    ]
    return name[max(ok)[1]]["name"] if ok else name[next(iter(demo))]["name"]


def graph_words(P):
    """Say what the graphs added, city by city, from the paired tests on whole days."""
    F = {k: c["forecast"] for k, c in P.items() if "forecast" in c}
    if not F:
        return ""
    g = lambda f, a, b: next(q["squared"] for q in f["gain"] if q["better"] == a and q["worse"] == b)
    one = {k: g(f, "station graph", "network, no graph") for k, f in F.items()}
    two = {k: g(f, "station and route graph", "station graph") for k, f in F.items()}
    return small_gains(one, two)


def small_gains(one, two):
    """The graphs in words, for cities where they move the error by less than one percent."""
    top = lambda q: max(abs(v[0]) for v in q.values())
    if max(top(one), top(two)) >= 1:
        raise SystemExit("The graphs matter more than before. The sentences about them need a human.")
    t = (
        "On top of that the graphs add next to nothing. Letting stands listen to the stands they trade bikes with moves "
        f"the squared error by less than {math_ceil(top(one))}%, a second graph of the routes between them, with climbs, "
        f"bike lanes and traffic, by less than {math_ceil(top(two))}%."
    )
    sure = [(NAMES5[k], v[0], n) for n, q in (("first", one), ("second", two)) for k, v in q.items() if v[1] > 0]
    if len(sure) == 1:
        t += f" Only the {sure[0][2]} graph in {sure[0][0]} is clear of chance, and it is worth {sure[0][1]:.1f}%."
    elif sure:
        t += " Clear of chance, and still tiny: " + join([f"the {n} graph in {c} ({v:.1f}%)" for c, v, n in sure]) + "."
    return t


def curve(q, x):
    i = int(np.argmin(np.abs(np.array(q["x"]) - x)))
    return q["mid"][i]


def line(points, center):
    """Latitude and longitude pairs as an encoded line on the metre grid."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from bikelab.exposure import encode, simplify
    from bikelab.geo import to_xy

    p = np.array(points)
    xy = np.column_stack(to_xy(p[:, 0], p[:, 1], *center))
    return encode(xy[simplify(xy, 6.0)])


def tartu(R, P):
    t, more, routes, rides = P["tartu"], R("tartu_more"), R("tartu/routes"), R("tartu/route_demo")
    for g in t["types"]["groups"]:
        g["label"] = ""
    others = {k: R(f"extras_{k}") for k in ("oslo", "bergen", "trondheim", "helsinki")}
    wander = {k: v["wandering"] for k, v in others.items() if v}
    wander["tartu"] = t["wandering"]
    hills = {k: R(k)["hill_balance"] for k in ("oslo", "bergen", "trondheim", "helsinki")}
    demo = [
        {
            **{k: q[k] for k in ("start", "o", "d")},
            "km": round(q["km"], 2),
            "short": round(q["short_overlap"]),
            "fit": round(q["model_overlap"]),
            "guess": q["guess"],
            **{k: line(q[k], t["center"]) for k in ("ridden", "shortest", "model")},
        }
        for q in rides
    ]
    L = routes["ladder"]
    trondheim = next(y["trips"] for y in R("trondheim")["years"] if y["year"] == 2023)
    ctx = {
        "t": t,
        "more": more,
        "q": routes,
        "L": L,
        "wander": wander,
        "hills": hills,
        "trondheim_2023": trondheim,
        "transfer": R("transfer"),
        "borrow": borrow_words(R("transfer"), t["forecast"]["models"]),
        "head": lambda f: next(h for h in routes["heading"] if round(h["after"]) == f),
        "fc": t.get("forecast"),
    }
    pack = {
        "more": more,
        "routes": routes,
        "rides": demo,
        "wander": {k: r_(v) for k, v in wander.items()},
        "transfer": R("transfer"),
    }
    files = {**lines(R, "tartu", "day", "water", "demo"), "streets.json": R("tartu/streets")}
    return {"ctx": ctx, "pack": pack, "files": files}


def borrow_words(T, ladder):
    """What a model trained in other cities is worth in Tartu. The pattern is checked, the numbers are filled in."""
    if not T:
        return {}
    row = {h["days"]: {k: v["r2"] * 100 for k, v in h["models"].items()} for h in T["histories"]}
    home, away, tuned = "local, two graphs", "borrowed, two graphs", "tuned, two graphs"
    ahead = [
        d for d in sorted(row) if all(row[e][away] > max(row[e][home], row[e]["usual level"]) for e in row if e >= d)
    ]
    z = max(row)
    if not ahead or row[z][away] - max(row[z][home], row[z]["usual level"]) < 1:
        raise SystemExit("Borrowing no longer wins in Tartu. The text about it needs a human.")
    worse = sum(q[tuned] < q[away] for q in row.values()) >= len(row) - 1
    names = {1: "one day", 2: "two days", 3: "three days", 7: "a week"}
    gain = T["histories"][-1]["gain"]
    home_by, rule_by = gain["borrowed against local"], gain["borrowed against usual level"]
    if min(home_by[1], rule_by[1]) <= 0:
        raise SystemExit("The gain from borrowing is no longer clear of chance. The text about it needs a human.")
    note = (
        f"One week of testing. With all {z} days its squared error is {home_by[0]:.0f}% lower than that of the network "
        f"trained in Tartu (likely range {home_by[1]:.0f} to {home_by[2]:.0f}%) and {rule_by[0]:.0f}% lower than the "
        f"usual level ({rule_by[1]:.0f} to {rule_by[2]:.0f}%)."
    )
    if min(row[1][home], row[2][home]) < 0:
        note += " With one or two days, networks trained or tuned in Tartu do worse than a plain average and fall off the chart."
    return {
        "title": "The best model for Tartu has never been there"
        if row[z][away] > max(v["r2"] for v in ladder.values()) * 100
        else "Learning elsewhere beats a month at home",
        "one": "So I let the same network learn elsewhere, on millions of rides in Oslo, Bergen, Trondheim and Helsinki, "
        f"and then forecast Tartu without any training there. After {names[ahead[0]]} of local rides to look at, it "
        "beats the plain rule and every network trained in Tartu.",
        "two": f"With all {z} days before the test it explains {row[z][away]:.0f}% of the change, the rule "
        f"{row[z]['usual level']:.0f}% and the network trained in Tartu {row[z][home]:.0f}%."
        + (
            " Extra training in Tartu made it worse, probably because a few weeks teach it the weather of just those weeks."
            if worse
            else ""
        ),
        "note": note,
    }


def r_(w):
    return {
        "share": round(w["share"], 1),
        "workday": w["workday"],
        "weekend": w["weekend"],
        "histogram": w["histogram"],
    }


FIVE = ("oslo", "bergen", "trondheim", "helsinki", "tartu")


def hub(R, P):
    import math

    A, X, F = {k: R(k) for k in FIVE}, {k: R(f"extras_{k}") for k in FIVE}, {k: R(f"forecast_{k}") for k in FIVE}
    F = {k: v for k, v in F.items() if v}
    pc = lambda v: (math.exp(v) - 1) * 100
    band = lambda g, c: [pc(g["coef"][c] + z * 1.96 * g["se"][c]) for z in (0, -1, 1)]
    C = {}
    for k in FIVE:
        a, x = A[k], X[k]
        y = max(a["years"], key=lambda q: q["trips"])
        z = a["years"][-1]
        C[k] = {
            "trips": a["overview"]["trips"],
            "first": a["overview"]["first"],
            "last": a["overview"]["last"],
            "stands": sum(q["active"] for q in a["stations"]),
            "median": a["overview"]["median_min"],
            "best": y["year"],
            "best_trips": y["trips"],
            "per_stand": z["per_day"] / z["stations"],
            "rush": z["rush_share"] * 100,
            "weekend": z["weekend_ratio"] * 100,
            "wander": x["wandering"]["share"],
            "hill": [a["hill_balance"][q] for q in ("per_10m", "lo", "hi")],
            "trucks": [a["rebalancing"]["lower"], a["rebalancing"]["upper"]],
            "lane": band(a["gravity"], "bike_share"),
            "main": band(a["gravity"], "main_share"),
            "week": r_mat(a["week"]),
            "pull": [[round(q[0], 2), round(q[1], 1)] for q in a["gravity"]["curve"] if q[0] < 5.01],
            "newcomer": {n: q["r2"] * 100 for n, q in x["newcomer"]["steps"].items()},
            "streets_add": [v * 100 for v in x["newcomer"]["streets_add"]],
            "newcomers": x["newcomer"]["stations"],
        }
        if a.get("weather"):
            C[k]["temp"] = {q: [round(v, 1) for v in a["weather"]["temp"][q]] for q in ("x", "mid", "lo", "hi")}
            C[k]["rain"] = {n: round(v["steady"], 1) for n, v in a["rain"]["slots"].items()}
        if "rain_streets" in x:
            C[k]["rain_lane"] = next(
                [e["effect"], e["lo"], e["hi"]] for e in x["rain_streets"]["effects"] if e["key"] == "way_bike"
            )
    gain = lambda f, a, b: next(q["squared"] for q in f["gain"] if q["better"] == a and q["worse"] == b)
    two = "station and route graph"
    G = {
        k: {
            "first": gain(f, "station graph", "network, no graph"),
            "second": gain(f, two, "station graph"),
            "streets": gain(f, two, "two graphs, streets hidden"),
            "shuffled": gain(f, two, "two graphs, streets shuffled"),
        }
        for k, f in F.items()
    }
    fc = {
        k: {
            "models": {
                m: {
                    "r2": round(v["r2"] * 100, 2),
                    "h": {h: round(q["r2"] * 100, 2) for h, q in v["by_horizon"].items()},
                    "miss": round(v["city_miss"], 1),
                }
                for m, v in f["models"].items()
            },
            "gain": G[k],
            "ceiling": round(f["ceiling"] * 100, 1),
            "mean": f["mean"],
            "stations": f["stations"],
            "routes": f["routes"],
            "coverage": f["route_coverage"],
            "train": f["train_moments"],
            "from": f["from"],
            "to": f["to"],
        }
        for k, f in F.items()
    }
    sure = lambda g: [NAMES5[k] for k in G if G[k][g][1] > 0]
    T = R("transfer")
    doubts = doubt_words(R, F)
    ctx = {
        "C": C,
        "F": fc,
        "G": G,
        "T": T,
        "FIVE": FIVE,
        "sure": sure,
        "join": join,
        "total": sum(c["trips"] for c in C.values()),
        "below": join([NAMES5[k] for k in FIVE if F[k]["models"]["same hour last week"]["r2"] < 0]),
        "borrow": borrow_words(T, F["tartu"]["models"]),
        "doubts": doubts,
        "lo": lambda g, i=0: min(v[g][i] for v in G.values()),
        "hi": lambda g, i=0: max(v[g][i] for v in G.values()),
        "tmin": lambda t: min(-curve(A[k]["weather"]["temp"], t) for k in FIVE if A[k].get("weather")),
        "tmax": lambda t: max(-curve(A[k]["weather"]["temp"], t) for k in FIVE if A[k].get("weather")),
    }
    files = {}
    for k in FIVE:
        files.update(lines(R, k, "day", "water", "graphs"))
    ctx.update(hub_words(C, fc, G, T))
    spread = [v for q in G.values() for g in ("first", "second", "streets") for v in q[g]] or [0, 1]
    from build import CENTER

    return {
        "ctx": ctx,
        "pack": {
            "five": C,
            "forecast": fc,
            "transfer": T,
            "doubts": {k: v for k, v in doubts.items() if k != "luck"},
            "centers": CENTER,
            "gain_axis": [min(-1, math.floor(min(spread))), max(2, math.ceil(max(spread)))],
        },
        "files": files,
    }


def doubt_words(R, F):
    """Three attempts to break the result that street details add nothing, and how much luck is in the rest."""
    planted, reach, worth = R("doubt_planted_bergen"), R("doubt_reach_trondheim"), R("doubt_worth_helsinki")
    if not (planted or reach or worth):
        return {}
    out = {}
    if planted:
        found = lambda n: 100 * (1 - planted["missed"][n][0])
        out["planted"] = {
            "erased": planted["erased"] * 100,
            "habit": found("usual level"),
            "blind": found("two graphs, streets hidden"),
            "seeing": found("station and route graph"),
            "sure": "" if planted["streets"][1] > 0 else ", and the difference could be chance",
        }
    if reach:
        small = next(
            q["squared"]
            for q in F["trondheim"]["gain"]
            if (q["better"], q["worse"]) == ("station and route graph", "station graph")
        )
        big, clear = reach["second"], reach["second"][1] > 0
        out["reach"] = {
            "routes": reach["routes"],
            "coverage": reach["coverage"] * 100,
            "before": F["trondheim"]["route_coverage"] * 100,
            "oslo": F["oslo"]["route_coverage"] * 100,
            "small": small,
            "big": big,
            "streets": reach["streets"],
            "say": f"The gain moved from {small[0]:.1f}% to {big[0]:.1f}%"
            + (", now clear of chance and still small." if clear else ", and chance alone could still make it."),
        }
    if worth:
        out["worth"] = {
            "effect": worth["effect"]["effect"],
            "share": f"{worth['worth'][0]:.2f}",
            "top": f"{worth['worth'][1]:.2f}",
        }
    two = "station and route graph"
    luck = {k: (1 - f["ceiling"]) / (1 - f["models"][two]["r2"]) * 100 for k, f in F.items() if k != "tartu"}
    out["luck"] = (
        f"If riders decide independently of each other, {min(luck.values()):.0f} to {max(luck.values()):.0f}% of the "
        "error that is left in the four cities with long records is the luck of single riders. No model can remove it."
    )
    return out


def hub_words(C, F, G, T):
    """Sentences that depend on how the experiments came out."""
    if not G:
        return {}
    num = lambda v, d=1: f"{abs(v):.{d}f}"
    big = [k for k in G if k != "tartu"]
    m = lambda k, n: F[k]["models"][n]["r2"]
    use = "station and route graph"
    one = f"What a stand usually does at this hour already explains between {min(m(k, 'usual level') for k in G):.0f} and {max(m(k, 'usual level') for k in G):.0f}% of the change. In the four cities with long records training pays: the networks and the boosted trees add between {min(m(k, use) - m(k, 'usual level') for k in big):.0f} and {max(m(k, use) - m(k, 'usual level') for k in big):.0f} points. In Tartu, with three weeks to learn from, no trained model beats the habit."
    two = small_gains({k: G[k]["first"] for k in big}, {k: G[k]["second"] for k in big})
    if "tartu" in G:
        q = G["tartu"]
        two += (
            f" In Tartu they do help the network, by {num(q['first'][0])}% and another {num(q['second'][0])}%, "
            "but only back to where the plain habit already was."
        )
    s = {k: G[k]["streets"] for k in big}
    top = max(abs(v[0]) for v in s.values())
    t = G.get("tartu", {}).get("streets")
    pl = f"In the four cities with long records the forecast does not notice: the error changes by less than {math_ceil(top)}%. "
    if t:
        pl += (
            f"In Tartu the real details help by {num(t[0])}%"
            + (", " if t[1] > 0 else ", which could be chance, ")
            + f"but details handed out at random help almost as much ({num(G['tartu']['streets'][0] - G['tartu']['shuffled'][0])}%)."
        )
    u = [k for k in FIVE if C[k]["streets_add"][1] > 0]
    r = [k for k in FIVE if C[k].get("rain_lane") and C[k]["rain_lane"][1] > 0]
    un = (
        f"Even there the effect is small. For new stands it is clear only in {join([NAMES5[k] for k in u])}, where lanes and traffic add {num(C[u[0]]['streets_add'][0])} points. "
        if len(u) == 1
        else "Even there the effect is small. "
    )
    un += f"In steady rain it is clear only in {join([NAMES5[k] for k in r])}." if r else ""
    title = "Training pays, the graphs hardly do"
    return {
        "result_title": title,
        "result_one": one,
        "result_two": two,
        "placebo": pl,
        "unseen": un,
    }


MINUS = chr(8722)


def math_ceil(v):
    """Round up to one decimal, for sentences that say less than."""
    import math

    return f"{max(0.1, math.ceil(v * 10 + 1e-9) / 10):.1f}"


NAMES5 = {"oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim", "helsinki": "Helsinki", "tartu": "Tartu"}


def join(ks):
    return ks[0] if len(ks) == 1 else ", ".join(ks[:-1]) + " and " + ks[-1] if ks else ""


def r_mat(m):
    return [[round(v, 1) for v in q] for q in m]


EXTRA = {"hub": hub, "norway": norway, "helsinki": helsinki, "tartu": tartu}
