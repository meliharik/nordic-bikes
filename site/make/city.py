"""Everything the page of one city draws, and every number it prints.

    python site/make/city.py oslo bergen trondheim --data data --context context --results results

It needs the cleaned rides from bikelab.prepare and the result files from bikelab.run, and writes two files into
site/data: <city>.json for the drawings and <city>.facts.json for the numbers in the text.
"""

import argparse
import sys
from pathlib import Path

import citymap
import numpy as np
import pandas as pd
from pack import DATA, DAYS, MONTHS, day_long, day_short, hour_text, read, rounded, whole, write

from bikelab.cities import CITIES
from bikelab.geo import to_xy

HOUR, DAY = 3600, 86400
# years in which every month of the season was open
TYPICAL = {
    "oslo": range(2021, 2027),
    "bergen": range(2019, 2026),
    "trondheim": range(2021, 2027),
    "helsinki": range(2018, 2026),
}
SUMMER_ONLY = {"trondheim": (4, 10)}  # the quietest day is looked for in the months when all stands are out
LAST_DAY = {"bergen": "2026-10-31"}  # after that the stands were taken away one by one


class City:
    def __init__(self, key, data, context, results):
        self.key, self.folder, self.context = key, Path(data) / key, context
        self.result = lambda name: read(results, name)
        self.trips = t = pd.read_parquet(self.folder / "trips.parquet")
        self.stands = s = pd.read_csv(self.folder / "stations.csv").set_index("sid")
        self.metres = np.load(self.folder / "routes.npz")["metres"]
        self.study, self.extras = self.result(key), self.result(f"extras_{key}")
        self.x, self.y = to_xy(s.lat.to_numpy(), s.lon.to_numpy(), *CITIES[key].center)
        self.o, self.d = t.o.to_numpy(), t.d.to_numpy()
        self.day, self.hour = (t.t // DAY).to_numpy(), ((t.t % DAY) // HOUR).to_numpy()
        # rides on every day of the calendar, and the days on which the city was open
        self.first = self.day.min()
        self.count = np.bincount(self.day - self.first)
        self.dates = pd.to_datetime((self.first + np.arange(len(self.count))) * DAY, unit="s")
        self.open = self.count >= max(20, 0.02 * np.quantile(self.count, 0.995))

    def name(self, i):
        return self.stands.name[i]


def when(seconds):
    return pd.to_datetime(seconds, unit="s")


def most_at_once(start, length):
    """The largest number of bikes on the road at the same time, and when that was."""
    at = np.r_[start, start + length]
    step = np.r_[np.ones(len(start), "int8"), -np.ones(len(start), "int8")]
    order = np.lexsort((step, at))
    out = np.cumsum(step[order].astype(int))
    i = int(out.argmax())
    return int(out[i]), at[order][i]


# ---------- when
def days(c, D, F):
    n, dates = c.count, c.dates
    silent = set(c.study["silent"]["days"])  # days on which the counting stood still
    ok = np.array([int(c.first + i) not in silent for i in range(len(n))]) & (n > 0)
    if c.key in SUMMER_ONLY:
        a, b = SUMMER_ONLY[c.key]
        ok &= (dates.month >= a) & (dates.month <= b) & (dates.year >= 2019)
    else:
        ok &= (n >= 5) & (dates <= pd.Timestamp(LAST_DAY.get(c.key, "2100-01-01")))
    hi, lo = int(n.argmax()), int(np.where(ok, n, 10**9).argmin())
    F.update(rides=whole(len(c.trips)), millions=f"{len(c.trips) / 1e6:.1f}", perday=whole(n[c.open].mean()))
    for word, i in (("max", hi), ("min", lo)):
        F[f"{word}date"] = dates[i].strftime("%-d %b %Y")
        F[f"{word}day"] = day_short(dates[i])
        F[f"{word}dayn"], F[f"{word}dayraw"] = whole(n[i]), int(n[i])


def months(c, D, F):
    y = pd.Series(c.count[c.open], index=c.dates[c.open])
    m = y.groupby([y.index.year, y.index.month]).agg(["mean", "size", "sum"])
    D["months"] = [[int(a), int(b), int(round(v["mean"]))] for (a, b), v in m.iterrows() if v["size"] >= 5]
    year, month = m["sum"].idxmax()
    F.update(bestmonth=f"{MONTHS[month - 1]} {year}", bestmonthn=whole(m["sum"].max()))
    F["bestmonthraw"] = int(m["sum"].max())

    # an average day in each month, over the years that are complete
    years = TYPICAL[c.key]
    full = m.index.get_level_values(0).isin(years) & (m["size"] >= (15 if c.key == "trondheim" else 10))
    table = m[full]["mean"].unstack(0)
    usual = table[table.notna().sum(axis=1) >= len(years) - 1].mean(axis=1)
    D["typical"] = [[int(k), int(round(v))] for k, v in usual.items()]
    D["typicalyears"] = [min(years), max(years)]
    for word, k in (("max", usual.idxmax()), ("min", usual.idxmin())):
        F[f"{word}month"] = MONTHS[k - 1]
        F[f"{word}monthn"], F[f"{word}monthraw"] = whole(usual[k]), int(round(usual[k]))


def years(c, D, F):
    q = c.study["years"]
    for y in q:
        F[f"y{y['year']}"], F[f"y{y['year']}raw"] = whole(y["trips"]), y["trips"]
    for word, y in (("top", max(q, key=lambda y: y["trips"])), ("last", q[-1])):
        F[f"{word}year"], F[f"{word}yearn"], F[f"{word}yearraw"] = y["year"], whole(y["trips"]), y["trips"]
    F.update(laststands=q[-1]["stations"], moststands=max(y["stations"] for y in q))


def hours(c, D, F):
    opened = np.isin(c.day - c.first, np.flatnonzero(c.open))
    weekday = (c.day + 3) % 7  # day zero, 1 January 1970, was a Thursday
    n = np.bincount((np.flatnonzero(c.open) + c.first + 3) % 7, minlength=7)
    week = np.bincount(weekday[opened], minlength=7) / n
    D["week"] = [int(round(v)) for v in week]
    F.update(maxweek=DAYS[week.argmax()], minweek=DAYS[week.argmin()], sunday=whole(week[6] / week.max() * 100))
    F["weekend"] = whole(week[5:].mean() / week[:5].mean() * 100)

    work = weekday < 5
    D["hours"] = {
        "workday": rounded(np.bincount(c.hour[opened & work], minlength=24) / n[:5].sum()),
        "weekend": rounded(np.bincount(c.hour[opened & ~work], minlength=24) / n[5:].sum()),
    }
    usual = np.bincount(c.hour[opened], minlength=24) / n.sum()
    awake = [h for h in range(24) if usual[h] > usual.max() * 0.012]  # some systems close at night
    for word, h in (("max", int(usual.argmax())), ("min", min(awake, key=lambda h: usual[h]))):
        F[f"{word}hour"], F[f"{word}hourn"] = hour_text(h), whole(usual[h])
        F[f"{word}hourraw"] = round(float(usual[h]), 1)
    F["peak"] = f"{int(usual.argmax())}:00"

    one = pd.Series(1, index=pd.MultiIndex.from_arrays([c.day, c.hour])).groupby(level=[0, 1]).sum()
    d, h = one.idxmax()
    F.update(record=f"{day_short(when(d * DAY))}, from {h}:00", recordn=whole(one.max()), recordraw=int(one.max()))
    most, at = most_at_once(c.trips.t.to_numpy(), c.trips.dur.to_numpy())
    F.update(once=whole(most), onceraw=most, onceat=f"{day_short(when(at))}, {when(at).strftime('%-H:%M')}")


# ---------- the rides
def likely_metres(c):
    """Street distance of every ride. Where all riders are far too fast for it, the map misses a path."""
    crow = np.hypot(c.x[c.o] - c.x[c.d], c.y[c.o] - c.y[c.d])
    way = c.metres[c.o, c.d]
    pair = np.minimum(c.o, c.d).astype(np.int64) * len(c.stands) + np.maximum(c.o, c.d)
    speed = pd.Series(way / np.maximum(c.trips.dur.to_numpy(), 1) * 3.6)
    usual = speed.groupby(pair).transform("median").to_numpy()
    return np.where(usual > 19, np.minimum(way, crow * 1.3), way)


def rides(c, D, F):
    t, minutes = c.trips, c.trips.dur / 60
    end = 72 if c.key == "helsinki" else 62
    D["minutes"] = [round(float(v), 3) for v in np.histogram(minutes, np.arange(0, end, 2))[0] / len(t) * 100]
    D["mean"] = [round(float(minutes.mean()), 1), round(float(minutes.median()), 1)]
    F.update(avgmin=whole(minutes.mean()), midmin=whole(minutes.median()))
    F.update(under5=whole((minutes < 5).mean() * 100), over60=f"{(minutes > 60).mean() * 100:.0f}")
    F.update(round=whole((c.o == c.d).mean() * 100), hours=whole(round(t.dur.sum() / HOUR, -3)))
    F["years_ridden"] = whole(t.dur.sum() / HOUR / 24 / 365)

    if "dist" in t:  # Helsinki measures the distance on the bike
        km = t.dist / 1000
        speed = km / (t.dur / HOUR)
        good = (km > 0) & (speed > 3) & (speed < 27) & (km < 60)
        moon = whole
    else:
        km = pd.Series(np.where((c.o != c.d) & np.isfinite(c.way) & (c.way > 0), c.way, np.nan) / 1000, index=t.index)
        speed = km / (t.dur / HOUR)
        good = km.notna()
        moon = "{:.0f}".format
    total = km[good].sum()
    F.update(avgkm=f"{km[good].mean():.1f}", totalkm=whole(round(total, -5)))
    F.update(earth=whole(total / 40075), moon=moon(total / 384400))
    far = km[good & (speed > 6) & (speed < 20)].sort_values(ascending=False).index[0]
    q = t.loc[far]
    F.update(farkm=f"{km[far]:.0f}", fardate=day_long(when(q.t)), farfrom=c.name(q.o), farto=c.name(q.d))
    h, m = int(q.dur // HOUR), int(q.dur % HOUR // 60)
    F["fartime"] = f"{h} h {m} min" if h else f"{int(round(q.dur / 60))} min"


def weather(c, D, F):
    w = c.study["weather"]
    x, mid = np.array(w["temp"]["x"]), w["temp"]["mid"]
    D["temp"] = [[round(float(v), 1) for v in q] for q in zip(x, mid, w["temp"]["lo"], w["temp"]["hi"])]
    for degrees in (0, 20):
        F[f"t{degrees}"] = whole(abs(np.interp(degrees, x, mid)))
    F["explained"] = whole(w["explained"]["calendar_and_weather"] * 100)
    slots = c.study["rain"]["slots"]
    D["rain"] = [[k, *(round(v[f], 1) for f in ("light", "steady", "heavy"))] for k, v in slots.items()]
    for word, slot in (
        ("morning", "workday 7 to 9"),
        ("afternoon", "workday 15 to 18"),
        ("weekend", "weekend 11 to 18"),
    ):
        F[f"rain_{word}"] = whole(-slots[slot]["steady"])
    F["raindays"] = whole((daily_rain(c) >= 1).mean() * 100)


def daily_rain(c):
    """Millimetres on every day with data, by winter time so that no day has 23 hours."""
    w = pd.read_parquet(f"{c.context}/weather_{c.key}.parquet")
    day = (w.utc + HOUR * (2 if c.key == "helsinki" else 1)) // DAY
    rain = w.groupby(day).rain.sum()
    return rain[(rain.index >= c.first) & (rain.index <= c.day.max())]


def hills(c, D, F):
    b, v = c.study["hill_balance"], c.study["rebalancing"]
    D["balance"] = {
        "dots": [[round(float(q["elev"]), 1), round(float(q["net"]), 1), q["name"]] for q in b["dots"]],
        "line": [b["at_zero"], b["per_10m"]],
    }
    F.update(per10=f"{abs(b['per_10m']):.0f}", vanlow=whole(v["lower"]), vanhigh=whole(v["upper"]))
    slower = {q["from"]: q["slower"] for q in c.study["hill_speed"]["bands"] if q["pairs"] >= 17}
    for k in (1, 2):
        F[f"climb{k}"], F[f"climb{k}raw"] = whole(slower[k]), round(slower[k], 1)


def change(c, D, F):
    """Who left between 2019 and 2023, and the year of the students."""
    left = c.extras["left"]
    D["left"] = [[b["from"], b["to"], round(b["change"], 1)] for b in left["distance"]]
    D["leftday"] = [None if v is None else round(v, 1) for v in left["workday"]]
    F.update(leftshort=whole(-left["distance"][0]["change"]), leftlong=whole(-left["distance"][-1]["change"]))
    D["term"] = [c.extras["term"]["weeks"], [round(v, 1) for v in c.extras["term"]["index"]]]


# ---------- the city
def stands(c, D, F):
    n, s = len(c.stands), c.stands
    q = {v["sid"]: v for v in c.study["stations"]}
    per = np.array([q[i]["per_day"] if i in q and q[i]["per_day"] == q[i]["per_day"] else 0 for i in range(n)])
    alive = np.array([i in q and bool(q[i]["active"]) for i in range(n)])
    starts = np.bincount(c.o, minlength=n)
    solid = starts >= max(800, starts.max() * 0.004)  # stands that were there for a while
    D["stands"] = [
        [s.name[i], int(round(c.x[i])), int(round(c.y[i])), round(float(s.elev[i])), round(float(per[i]), 1)]
        for i in range(n)
    ]
    order = np.argsort(-np.where(solid, per, 0))
    low = next(i for i in np.argsort(per) if solid[i] and alive[i])
    D.update(order=[int(i) for i in order if solid[i]], low=int(low))
    for j in range(5):
        F[f"top{j + 1}"], F[f"top{j + 1}n"] = s.name[order[j]], whole(per[order[j]])
        F[f"top{j + 1}raw"] = round(float(per[order[j]]), 1)
    F.update(quiet=s.name[low], quietn=f"{per[low]:.{0 if per[low] >= 1 else 1}f}", quietraw=round(float(per[low]), 1))
    F["top10"] = whole(np.sort(starts)[::-1][:10].sum() / starts.sum() * 100)

    # the part of the map where nearly all rides start
    share = starts / starts.sum()
    edge = {}
    for a in (0.015, 0.985):
        edge[a] = []
        for v in (c.x, c.y):
            k = np.argsort(v)
            edge[a].append(round(float(np.interp(a, np.cumsum(share[k]), v[k]))))
    D["view"] = list(edge.values())


def pairs(c, D, F):
    n, there = len(c.stands), c.o != c.d
    key = (np.minimum(c.o, c.d).astype(np.int64) * n + np.maximum(c.o, c.d))[there]
    pair, count = np.unique(key, return_counts=True)
    best = np.argsort(-count)[:60]
    D["pairs"] = [[int(pair[b] // n), int(pair[b] % n), int(count[b])] for b in best]
    for j, b in enumerate(best[:5]):
        F[f"pair{j + 1}"] = f"{c.name(pair[b] // n)} and {c.name(pair[b] % n)}"
        F[f"pair{j + 1}n"], F[f"pair{j + 1}raw"] = whole(count[b]), int(count[b])
    first = key == pair[best[0]]
    F["pair1km"] = f"{np.median(c.way[there][first]) / 1000:.1f}"
    F["pair1min"] = whole(np.median(c.trips.dur.to_numpy()[there][first]) / 60)
    F["pairsused"] = whole(len(pair))


# ---------- the machine
def destinations(c, D, F):
    r = c.result(f"dest_{c.key}")
    luck, machine = r["models"]["random guess"], r["models"]["habit and network"]
    for k in (1, 5):
        F[f"luck{k}"] = f"{luck[f'top{k}'] * 100:.{1 if k == 1 else 0}f}"
        F[f"dest{k}"] = whole(machine[f"top{k}"] * 100)
        F[f"luck{k}raw"], F[f"dest{k}raw"] = (round(m[f"top{k}"] * 100, 2) for m in (luck, machine))
    F.update(times=whole(machine["top1"] / luck["top1"]), choices=r["stations"])
    F.update(desttrain=whole(r["trained_on"]), desttest=whole(r["tested_on"]))

    # eight busy stands, each at another time of the week, with guesses that are worth a look
    demo, pick, used = c.result(f"demo_{c.key}"), [], set()
    for i in D["order"][:40]:
        for slot, v in sorted(demo.get(str(i), {}).items(), key=lambda q: -q[1][0]):
            far = max(np.hypot(c.x[q[0]] - c.x[i], c.y[q[0]] - c.y[i]) for q in v[1:])
            if v[0] < 60 or (slot in used and len(used) < 6) or far < 700:
                continue
            pick.append([i, int(slot), v[0], v[1:]])
            used.add(slot)
            break
        if len(pick) == 8:
            break
    D["dest"] = pick


def forecast(c, D, F):
    r = c.result(f"forecast_{c.key}")
    F.update(ceiling=whole(r["ceiling"] * 100), ceilingraw=round(r["ceiling"] * 100, 1))
    for word, model in (
        ("machine", "station and route graph"),
        ("usual", "usual level"),
        ("lastweek", "same hour last week"),
    ):
        v = max(0, r["models"][model]["r2"] * 100)
        F[word], F[word + "raw"] = whole(v), round(v, 1)

    # the last seven days of the test, all stands together, each hour foreseen one day ahead
    q = r["sample"]["ahead_24"]
    at, real, model = q["hour"], q["city"], q["station and route graph"]["city"]
    shown = {
        d: [i for i, h in enumerate(at) if h // 24 == d and 5 <= h % 24 <= 23] for d in sorted({h // 24 for h in at})
    }
    week = []
    for d in list(shown)[-7:]:
        if len(shown[d]) >= 15:
            date = when(d * DAY)
            week.append(
                {
                    "day": DAYS[date.weekday()],
                    "date": int(date.day),
                    "month": MONTHS[date.month - 1],
                    "real": [int(real[i]) for i in shown[d]],
                    "model": rounded([model[i] for i in shown[d]]),
                }
            )
    D["week_fc"] = {"hours": [at[i] % 24 for i in shown[list(shown)[-3]]], "days": week}


# ---------- one day on the map
def one_day(c, D, F):
    q = c.result(f"day_{c.key}")
    start = pd.Timestamp(q["start"])
    begin, length = start.hour * HOUR, q["hours"] * HOUR
    drawn = sorted(
        [int((begin + a) // 10), int(max(3, b // 10)), int(k)] for a, b, k, *_ in np.reshape(q["trips"], (-1, 5))
    )
    t0 = int(start.timestamp())
    t, dur = c.trips.t.to_numpy(), c.trips.dur.to_numpy()
    on = (t >= t0) & (t < t0 + length)
    t, dur = t[on] - t0, dur[on]
    D["day"] = {
        "from": begin,
        "to": begin + length,
        "grid": q["grid"],
        "lines": q["lines"],
        "rides": sum(drawn, []),
        "hist": np.bincount(t // 900, minlength=q["hours"] * 4).tolist(),
        "out": [int(((t <= v) & (t + dur > v)).sum()) for v in range(0, length + 1, 300)],
    }
    F["dayonce"] = whole(most_at_once(t, dur)[0])


# ---------- what only one city has
def oslo(c, D, F):
    """Two to three in the morning on 12 July 2026, and at the same hour of the Sundays before."""
    t, night = c.trips.t.to_numpy(), int(pd.Timestamp("2026-07-12 02:00").timestamp())
    before = [night - 7 * DAY * k for k in range(1, 9)]
    n = [int(((t >= a) & (t < a + HOUR)).sum()) for a in before]
    F["nightnormal90"] = int(np.median([v for v in n if v]))


def bergen(c, D, F):
    wet = daily_rain(c).reindex(c.day).to_numpy() >= 1
    F.update(wetrides=whole(round(wet.sum(), -5)), wetshare=whole(wet.mean() * 100))


def trondheim(c, D, F):
    y = {q["year"]: q["trips"] for q in c.study["years"]}
    F.update(drop1=whole((1 - y[2020] / y[2019]) * 100), up24=whole((y[2024] / y[2023] - 1) * 100))
    D["limit"] = {k: [round(v, 3) for v in q["minutes"][:75]] for k, q in c.extras["limit"].items()}
    weeks, index = D["term"]
    F["termtimes"] = f"{max(index) / index[weeks.index(28)]:.1f}"


def helsinki(c, D, F):
    y = {q["year"]: q["trips"] for q in c.study["years"]}
    limit, rail, strike = (c.extras[k] for k in ("limit", "rail", "strike"))
    D["limit"] = {k: [round(v, 3) for v in q["minutes"][:75]] for k, q in limit.items()}
    for year in (2023, 2024):
        v = limit[str(year)]["over_old"]
        F[f"over{year % 100}"], F[f"over{year % 100}raw"] = f"{v:.0f}", round(v, 1)
    F["more24"] = whole((y[2024] / y[2023] - 1) * 100)

    D["rail"] = {"from": rounded(rail["from"]), "to": rounded(rail["to"])}
    F.update(rail=whole(rail["either"]), railstands=rail["rail_stands"])
    D["strike"] = {k: rounded(strike["hours"][k]) for k in ("special", "normal")}
    week = {q["date"]: q["n"] / q["expected"] * 100 - 100 for q in strike["week"]}
    F.update(strike1=whole(week["2021-09-16"]), strike2=whole(week["2021-09-17"]))

    ridden = c.study["ridden"]
    D["speed"] = {k: rounded(ridden[f"speed_{k}"], 2) for k in ("workday", "weekend")}
    F.update(fast=f"{max(ridden['speed_workday']):.1f}", slow=f"{min(ridden['speed_weekend']):.1f}")
    F["lostmorning"] = whole(-np.mean(D["leftday"][6:9]))

    number = {name: i for i, name in enumerate(c.stands.name)}
    D["diary"] = [
        [
            day,
            q["from"],
            q["way"],
            [number[a] for a in q["stands"]],
            [int(a) for a in q["trips"]],
            [float(a) for a in q["usual"]],
        ]
        for day, q in c.result("crowds_helsinki")["diary"].items()
    ]


PARTS = [days, months, years, hours, rides, stands, pairs, hills, weather, change, destinations, forecast, one_day]


def page(key, data, context, results):
    c, D, F = City(key, data, context, results), {}, {}
    c.way = likely_metres(c)
    for part in PARTS:
        part(c, D, F)
    F["over3h"] = whole(c.study["cleaning"]["longer than three hours"])
    globals()[key](c, D, F)
    D["map"] = citymap.build(key, data, context)
    return D, F


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("city", nargs="+", choices=list(TYPICAL))
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--results", default="results")
    q.add_argument("--out", default=DATA)
    a = q.parse_args()
    for k in a.city:
        write(k, *page(k, a.data, a.context, a.results), a.out)
    sys.exit()
