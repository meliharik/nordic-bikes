"""Everything the page of one city draws, and every number it prints.

    python site/make/city.py oslo bergen trondheim --data data --context context --results results

It needs the cleaned rides from bikelab.prepare and the result files from bikelab.run, and writes into site/data:
<city>.json for the drawings, <city>.facts.json for the numbers in the text, and <city>/ with a table for each drawing.
"""

import argparse
import sys
from pathlib import Path

import citymap
import closer
import machine
import numpy as np
import pandas as pd
from pack import DATA, DAYS, MONTHS, day_long, day_short, drawn, hour_text, likely, read, rounded, tidy, whole, write

from bikelab.cities import CITIES
from bikelab.geo import to_xy
from bikelab.pipeline import RECENT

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
    D["mean"] = drawn([minutes.mean(), minutes.median()])
    F.update(avgmin=whole(minutes.mean()), midmin=whole(minutes.median()))
    F["halfmin"] = likely(*minutes.quantile([0.25, 0.75]))
    F["tenthmin"] = whole(minutes.quantile(0.9))
    F.update(under5=whole((minutes < 5).mean() * 100), over60=f"{(minutes > 60).mean() * 100:.0f}")
    F.update(round=whole((c.o == c.d).mean() * 100), hours=whole(round(t.dur.sum() / HOUR, -3)))
    F["years_ridden"] = whole(t.dur.sum() / HOUR / 24 / 365)

    if "dist" in t:  # Helsinki measures the distance on the bike
        km = t.dist / 1000
        speed = km / (t.dur / HOUR)
        good = (km > 0) & (speed > 3) & (speed < 27) & (km < 60)
        between = good & (c.o != c.d) & np.isfinite(c.way)
        F["longer"] = whole((km[good].sum() / (c.way[between].sum() / 1000) - 1) * 100)
        moon = whole
    else:
        km = pd.Series(np.where((c.o != c.d) & np.isfinite(c.way) & (c.way > 0), c.way, np.nan) / 1000, index=t.index)
        speed = km / (t.dur / HOUR)
        good = km.notna()
        moon = "{:.0f}".format
    total = km[good].sum()
    F["halfkm"], F["midkm"] = likely(*km[good].quantile([0.25, 0.75]), 1), f"{km[good].median():.1f}"
    F["speed"] = f"{speed[good & (minutes > 2)].median():.1f}"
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
    D["temp"] = drawn(list(zip(x, mid, w["temp"]["lo"], w["temp"]["hi"])))
    for degrees in (0, 20):
        F[f"t{degrees}"] = whole(abs(np.interp(degrees, x, mid)))
        F[f"t{degrees}range"] = likely(*(np.interp(degrees, x, w["temp"][k]) for k in ("lo", "hi")))
    F["explained"] = whole(w["explained"]["calendar_and_weather"] * 100)
    slots, ranges = c.study["rain"]["slots"], c.study["rain"]["ranges"]
    D["rain"] = [
        [k, *drawn([v[f] for f in ("light", "steady", "heavy")]), *drawn(ranges[k]["steady"])] for k, v in slots.items()
    ]
    for word, slot in (
        ("morning", "workday 7 to 9"),
        ("afternoon", "workday 15 to 18"),
        ("weekend", "weekend 11 to 18"),
    ):
        F[f"rain_{word}"] = whole(-slots[slot]["steady"])
        F[f"rain_{word}_range"] = likely(*ranges[slot]["steady"])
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
        "dots": [[*drawn([q["elev"], q["net"]]), q["name"]] for q in b["dots"]],
        "line": [b["at_zero"], b["per_10m"]],
    }
    F.update(per10=f"{abs(b['per_10m']):.0f}", vanlow=whole(v["lower"]), vanhigh=whole(v["upper"]))
    F["per10range"] = likely(b["lo"], b["hi"])
    F["evenshare"] = whole(np.mean([abs(q["net"]) < 1 for q in b["dots"]]) * 100)  # riders bring back what they take
    slope = {q["from"]: q for q in c.study["hill_speed"]["bands"] if q["pairs"] >= 17}
    for k in (1, 2):
        F[f"climb{k}"], F[f"climb{k}raw"] = whole(slope[k]["slower"]), round(slope[k]["slower"], 1)
        F[f"climb{k}range"] = likely(slope[k]["low"], slope[k]["high"])
    F["climbpairs"] = whole(c.study["hill_speed"]["pairs"])


def change(c, D, F):
    """Who left between 2019 and 2023, and the year of the students."""
    left = c.extras["left"]
    D["left"] = [[b["from"], b["to"], drawn(b["change"])] for b in left["distance"]]
    D["leftday"] = [None if v is None else drawn(v) for v in left["workday"]]
    F.update(leftshort=whole(-left["distance"][0]["change"]), leftlong=whole(-left["distance"][-1]["change"]))
    F["leftstands"] = left["stations"]
    D["term"] = [c.extras["term"]["weeks"], drawn(c.extras["term"]["index"])]


# ---------- the city
def stands(c, D, F):
    n, s = len(c.stands), c.stands
    q = {v["sid"]: v for v in c.study["stations"]}
    per = np.array([q[i]["per_day"] if i in q and q[i]["per_day"] == q[i]["per_day"] else 0 for i in range(n)])
    alive = np.array([i in q and bool(q[i]["active"]) for i in range(n)])
    starts = np.bincount(c.o, minlength=n)
    solid = starts >= max(800, starts.max() * 0.004)  # stands that were there for a while
    D["stands"] = [
        [s.name[i], int(round(c.x[i])), int(round(c.y[i])), round(float(s.elev[i])), drawn(per[i])] for i in range(n)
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


def learned(c, D, F):
    """Kinds of stands, what each piece of knowledge adds, and the two graphs of the thesis."""
    r = c.result(f"forecast_{c.key}")
    machine.kinds(c.study, D, F)
    machine.looks(c.result(f"knowledge_{c.key}"), r["ceiling"], D, F)
    machine.two_graphs(c.result(f"graphs_{c.key}"), CITIES[c.key].center, D)
    machine.streets_or_not(r, F)


def forecast(c, D, F):
    r = c.result(f"forecast_{c.key}")
    F.update(ceiling=whole(r["ceiling"] * 100), ceilingraw=round(r["ceiling"] * 100, 1))
    for word, model in (
        ("machine", "station and route graph"),
        ("usual", "usual level"),
        ("adjusted", "usual level, scaled by the last day"),
        ("lastweek", "same hour last week"),
    ):
        tomorrow = r["models"][model]["by_horizon"]["24"]  # the forecast made one day before
        v = max(0, tomorrow["r2"] * 100)
        F[word], F[word + "raw"], F[word + "miss"] = whole(v), round(v, 1), whole(tomorrow["city_miss"])
    F["rulemiss"] = F[
        "usualmiss" if F["usualraw"] > F["adjustedraw"] else "adjustedmiss"
    ]  # the best rule without training
    F.update(fcstands=r["stations"], fcfrom=day_long(pd.Timestamp(r["from"])), fcto=day_long(pd.Timestamp(r["to"])))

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


# ---------- a closer look
def normal(c, D, F):
    """Every year as it was, and with the weather that is usual for its weeks."""
    q, check = c.study["weather"]["years"], c.study["weather"]["check"]
    D["normal"] = [
        [y["year"], y["trips"], round(y["normal"]), *drawn([y[k] for k in ("weather", "lo", "hi")])] for y in q
    ]
    for y in q:
        F[f"w{y['year']}"] = f"{'−' if y['weather'] < 0 else '+'}{abs(y['weather']):.1f}"
        F[f"w{y['year']}range"] = likely(y["lo"], y["hi"], 1)
        F[f"n{y['year']}"], F[f"n{y['year']}raw"] = whole(round(y["normal"], -3)), round(y["normal"])
    F["weathermost"] = f"{max(abs(y['weather']) for y in q):.0f}"
    # whole months: of 10 rides that the model gives to the weather, so many are really there
    F.update(monthcount=check["months"], monthsper10=whole(check["slope"] * 10))
    F["monthsper10range"] = likely(*((check["slope"] + k * check["se"]) * 10 for k in (-1.96, 1.96)))


def week(c, D, F):
    """An average week, hour by hour, and how much of it is commuting."""
    w = np.array(c.study["week"])
    D["hourweek"] = [int(round(v)) for v in w.ravel()] if w.max() >= 100 else rounded(w.ravel())
    d, h = np.unravel_index(w.argmax(), w.shape)
    F.update(weekday1=DAYS[d], weekhour1=hour_text(h), weekhour1n=whole(w.max()))
    for y in c.study["years"]:
        F[f"rush{y['year']}"], F[f"rush{y['year']}raw"] = whole(y["rush_share"] * 100), round(y["rush_share"] * 100, 1)
        F[f"free{y['year']}"], F[f"free{y['year']}raw"] = (
            whole(y["weekend_ratio"] * 100),
            round(y["weekend_ratio"] * 100, 1),
        )


def drivers(c, D, F):
    """What stands around a busy stand, all else equal."""
    q = c.study["demand"]
    for f in q["features"]:
        f["name"] = f["name"].replace("stations", "stands")
    sure = [f for f in q["features"] if f["lo"] * f["hi"] > 0][:9]
    D["drivers"] = [
        [f["name"], *drawn([f[k] for k in ("effect", "lo", "hi")])] for f in sorted(sure, key=lambda f: -f["effect"])
    ]
    F.update(driversr2=whole(q["r2"] * 100), driversn=q["n"])


def lookup(c, D, F):
    closer.tide(c.study["stations"], D, F)
    first, last = c.dates[0].year, c.dates[-1].year
    closer.profiles(c.trips.o, c.trips.d, c.day, c.hour, c.trips.dur, range(first, last + 1), D)


def holidays(c, D, F):
    """The days off that change a city the most."""
    q = [h for h in c.study["holidays"] if h["years"] >= 3]
    D["holidays"] = [[h["name"], h["years"], drawn(h["effect"])] for h in q]
    F.update(
        holiday1=q[0]["name"], holiday1n=whole(-q[0]["effect"]), holiday2=q[1]["name"], holiday2n=whole(-q[1]["effect"])
    )


# ---------- the table behind each drawing
def tables(c, D):
    s = c.stands
    name = s.name
    r, f = c.result(f"dest_{c.key}"), c.result(f"forecast_{c.key}")
    day = D["day"]
    clock = lambda v: f"{int(v) // HOUR % 24:02d}:{int(v) % HOUR // 60:02d}"
    T = {
        "day": (
            ["time", "rides_started_in_15_minutes", "bikes_on_the_road"],
            [[clock(day["from"] + 900 * i), v, day["out"][3 * i]] for i, v in enumerate(day["hist"])],
        ),
        "years": (["year", "month", "rides_a_day"], D["months"]),
        "normal": (
            ["year", "rides", "rides_with_normal_weather", "weather_effect_percent", "likely_from", "likely_to"],
            tidy(D["normal"]),
        ),
        "left": (
            ["from_km", "to_km", "change_2019_to_2023_percent"],
            [[a, b if b < 99 else "", round(v, 1)] for a, b, v in D["left"]],
        ),
        "months": (["month", "rides_a_day"], [[MONTHS[m - 1], v] for m, v in D["typical"]]),
        "hours": (
            ["hour", "workday_rides", "weekend_rides"],
            [[h, a, b] for h, (a, b) in enumerate(zip(D["hours"]["workday"], D["hours"]["weekend"]))],
        ),
        "week": (
            ["weekday", *(f"{h}:00" for h in range(24))],
            [[DAYS[d], *D["hourweek"][24 * d : 24 * d + 24]] for d in range(7)],
        ),
        "rain": (
            ["moment", "light_rain", "steady_rain", "heavy_rain", "steady_likely_from", "steady_likely_to"],
            tidy(D["rain"]),
        ),
        "weather": (["degrees", "change_percent", "likely_from", "likely_to"], tidy(D["temp"])),
        "length": (
            ["from_minutes", "to_minutes", "share_percent"],
            [[2 * i, 2 * i + 2, v] for i, v in enumerate(D["minutes"])],
        ),
        "balance": (["stand", "height_m", "net_percent"], tidy([[n, z, v] for z, v, n in D["balance"]["dots"]])),
        "stands": closer.stand_table(s, D),
        "tide": closer.tide_table(name, D),
        "trips": (["stand", "other_stand", "rides_both_ways"], [[name[a], name[b], n] for a, b, n in D["pairs"]]),
        "dest": (
            ["method", "right_on_first_guess_percent", "among_three", "among_five"],
            [[k, *(round(v[f"top{j}"] * 100, 1) for j in (1, 3, 5))] for k, v in r["models"].items()],
        ),
        "tomorrow": (
            "method explained_percent one_hour_ahead one_day_ahead average_miss_bikes whole_city_miss_percent".split(),
            [
                [
                    k,
                    round(v["r2"] * 100, 1),
                    round(v["by_horizon"]["1"]["r2"] * 100, 1),
                    round(v["by_horizon"]["24"]["r2"] * 100, 1),
                    round(v["mae"], 3),
                    round(v["city_miss"], 1),
                ]
                for k, v in f["models"].items()
            ],
        ),
        "drivers": (
            ["what_is_nearby", "rides_percent", "likely_from", "likely_to"],
            [[v["name"], *(round(v[k], 1) for k in ("effect", "lo", "hi"))] for v in c.study["demand"]["features"]],
        ),
        "holidays": (["day", "years", "change_percent"], tidy(D["holidays"])),
        "kinds": machine.kinds_table(D, s),
        "looks": machine.looks_table(c.result(f"knowledge_{c.key}")),
        "graphs": machine.graphs_table(c.result(f"graphs_{c.key}")),
    }
    hourly = lambda q: [[h, *(q[k][h] for k in q)] for h in range(24)]
    if "rail" in D:
        T["rail"] = (["hour", "start_at_a_station_percent", "end_at_a_station_percent"], hourly(D["rail"]))
        T["strike"] = (["hour", "rides_without_metro", "rides_on_a_normal_workday"], hourly(D["strike"]))
        T["speed"] = (["hour", "workday_km_h", "weekend_km_h"], hourly(D["speed"]))
        T["morning"] = (
            ["hour", "change_2019_to_2023_percent"],
            tidy([[h, v] for h, v in enumerate(D["leftday"]) if v is not None]),
        )
        T["limit"] = (["minutes", *D["limit"]], [[m, *v] for m, v in enumerate(zip(*D["limit"].values()))])
        T["diary"] = (
            ["day", "first_hour", "stands", "hour_after", "rides", "usual_rides"],
            [
                [k[:10], start, " and ".join(name[i] for i in some), j, n, u]
                for k, start, _, some, rides, usual in D["diary"]
                for j, (n, u) in enumerate(zip(rides, usual))
            ],
        )
    if c.key == "trondheim":
        T["term"] = (["week_of_the_year", "workday_rides_index"], tidy(zip(*D["term"])))
    T["find"] = T["stands"]
    return T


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
    F.update(dayonce=whole(most_at_once(t, dur)[0]), dayshown=whole(q["shown"]), dayall=whole(q["total"]))


# ---------- what only one city has
def changed(c, F, word, before, after):
    """By how many percent the rides grew or fell between two years, as counted and with the usual weather."""
    q = {y["year"]: y for y in c.study["weather"]["years"]}
    for name, k in ((word, "trips"), (word + "normal", "normal")):
        v = abs(q[after][k] / q[before][k] - 1) * 100
        F[name], F[name + "raw"] = whole(v), round(v, 1)


def oslo(c, D, F):
    """Two to three in the morning on 12 July 2026, and at the same hour of the Sundays before."""
    t, night = c.trips.t.to_numpy(), int(pd.Timestamp("2026-07-12 02:00").timestamp())
    before = [night - 7 * DAY * k for k in range(1, 9)]
    n = [int(((t >= a) & (t < a + HOUR)).sum()) for a in before]
    F["nightnormal90"] = int(np.median([v for v in n if v]))
    changed(c, F, "fall", 2019, 2023)


def bergen(c, D, F):
    wet = daily_rain(c).reindex(c.day).to_numpy() >= 1
    F.update(wetrides=whole(round(wet.sum(), -5)), wetshare=whole(wet.mean() * 100))
    changed(c, F, "fall", 2020, 2026)


def trondheim(c, D, F):
    y = {q["year"]: q["trips"] for q in c.study["years"]}
    F["drop1"] = whole((1 - y[2020] / y[2019]) * 100)
    changed(c, F, "up24", 2023, 2024)
    changed(c, F, "up25", 2023, 2025)
    changed(c, F, "up26", 2023, 2026)
    w = pd.read_parquet(f"{c.context}/weather_trondheim.parquet")
    spring = w.groupby(pd.to_datetime(w.utc, unit="s").dt.strftime("%Y-%m")).temp.mean()
    F.update(may23=whole(spring["2023-05"]), may24=whole(spring["2024-05"]))
    D["limit"] = {k: [round(v, 3) for v in q["minutes"][:75]] for k, q in c.extras["limit"].items()}
    weeks, index = D["term"]
    F["termtimes"] = f"{max(index) / index[weeks.index(28)]:.1f}"


def helsinki(c, D, F):
    year = {y["year"]: y["weather"] for y in c.study["weather"]["years"]}
    F.update(cold=whole(-year[2017]), hot=whole(year[2018]))
    limit, rail, strike = (c.extras[k] for k in ("limit", "rail", "strike"))
    D["limit"] = {k: [round(v, 3) for v in q["minutes"][:75]] for k, q in limit.items()}
    for year in (2023, 2024):
        v = limit[str(year)]["over_old"]
        F[f"over{year % 100}"], F[f"over{year % 100}raw"] = f"{v:.0f}", round(v, 1)
    changed(c, F, "fall", 2019, 2025)
    changed(c, F, "more24", 2023, 2024)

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
PARTS += [normal, week, lookup, drivers, holidays, learned]


def page(key, data, context, results):
    c, D, F = City(key, data, context, results), {}, {}
    c.way = likely_metres(c)
    for part in PARTS:
        part(c, D, F)
    done = c.study["cleaning"]
    F["over3h"] = whole(done["longer than three hours"])
    F["recent"] = " to ".join(pd.Timestamp(v).strftime("%B %Y") for v in RECENT[key])
    F.update(published=whole(done["rows published"]), duplicates=whole(done["exact duplicates"]))
    F.update(falsestarts=whole(done["false starts"]), oddstands=whole(done["unknown, test or out of town station"]))
    globals()[key](c, D, F)
    D["map"] = citymap.build(key, data, context)
    return D, F, tables(c, D)


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("city", nargs="+", choices=list(TYPICAL))
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--results", default="results")
    q.add_argument("--out", default=DATA)
    a = q.parse_args()
    for k in a.city:
        data, facts, table = page(k, a.data, a.context, a.results)
        write(k, data, facts, a.out, table)
    sys.exit()
