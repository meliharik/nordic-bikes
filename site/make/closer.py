"""A closer look at single stands: where the bikes gather during a workday, and everything about one stand at a time."""

import numpy as np
import pandas as pd
from pack import drawn, whole

DAWN = 5  # the hour at which a day of bikes begins


def tide(stations, D, F):
    """How many more or fewer bikes than at dawn stand at each stand, hour by hour on an average workday.

    Only rides count here. What the vans carry is not in the data, so in the evening some stands do not end at zero.
    """
    rows, names, level = [], [], []
    for q in stations:
        if q["active"]:
            level.append(np.cumsum(np.roll(q["tide"], -DAWN)[:19]))  # from dawn until midnight
            rows.append([q["sid"], *(int(round(v * 100)) for v in level[-1])])
            names.append(q["name"])
    level = np.array(level)
    away = np.maximum(level, 0).sum(0)
    top = int(away[:9].argmax())
    D.update(tide=rows, tidetop=top)
    F.update(tidehour=f"{top + DAWN + 1}:00", tidebikes=whole(away[top]))
    order = np.argsort(-level[:, top])
    for word, some in (("gain", order[:4]), ("lose", order[::-1][:4])):
        for j, i in enumerate(some):
            v = abs(level[i, top])
            F[f"{word}{j + 1}"], F[f"{word}{j + 1}n"], F[f"{word}{j + 1}raw"] = names[i], whole(v), round(v, 1)


def profiles(o, d, day, hour, seconds, years, D):
    """For each stand: rides a day in every year, its hours, where its rides go, and how long they take."""
    o, d = (np.asarray(v, np.int64) for v in (o, d))
    n, at = len(D["stands"]), np.asarray(day, np.int64) - np.min(day)
    first = np.array([(pd.Timestamp(int(y), 1, 1) - pd.Timestamp(0)).days for y in years])
    days = int(at.max()) + 1
    left, came = (np.bincount(k * days + at, minlength=n * days).reshape(n, days) for k in (o, d))
    of = np.searchsorted(first, np.arange(days) + np.min(day), side="right") - 1
    hours = np.bincount(o * 24 + np.asarray(hour, np.int64), minlength=n * 24).reshape(n, 24)
    minutes = pd.Series(np.asarray(seconds) / 60).groupby(o).median()
    pair = np.bincount(o * n + d, minlength=n * n).reshape(n, n)
    D["find"], D["findyears"] = [], [int(y) for y in years]
    for i in D["order"]:
        rate = []
        for y in range(len(first)):
            on = (of == y) & (left[i] > 0)
            rides = (left[i, on].sum() + came[i, on].sum()) / 2
            rate.append(drawn(rides / on.sum()) if on.sum() >= 28 else None)
        to, all_of_it = pair[i].copy(), pair[i].sum()
        to[i] = 0
        D["find"].append(
            [
                int(i),
                rate,
                np.round(hours[i] / hours[i].sum() * 1000).astype(int).tolist(),
                [[int(b), drawn(to[b] / all_of_it * 100)] for b in np.argsort(-to)[:5]],
                drawn(minutes[i]),
                drawn(pair[i, i] / all_of_it * 100),
            ]
        )


# ---------- the tables behind the drawings
def stand_table(s, D):
    look = {v[0]: v for v in D["find"]}
    head = "rank stand latitude longitude height_m rides_a_day busiest_hour typical_ride_minutes"
    head = head.split() + ["back_to_the_same_stand_percent", "goes_most_often_to"]
    head += [f"rides_a_day_{y}" for y in D["findyears"]]
    rows = []
    for k, i in enumerate(D["order"]):
        _, rate, hours, to, minutes, alone = look[i]
        place = [round(float(s.lat[i]), 5), round(float(s.lon[i]), 5), round(float(s.elev[i]))]
        about = [f"{int(np.argmax(hours))}:00", round(minutes, 1), round(alone, 1), s.name[to[0][0]]]
        per_day = [round(D["stands"][i][4], 1), *about, *("" if v is None else round(v, 1) for v in rate)]
        rows.append([k + 1, s.name[i], *place, *per_day])
    return head, rows


def tide_table(name, D):
    top = D["tidetop"]
    rows = [[name[i], round(v[top] / 100, 1), round(v[21 - DAWN] / 100, 1)] for i, *v in D["tide"]]
    head = ["stand", f"more_or_fewer_bikes_at_{top + DAWN + 1}:00_than_at_{DAWN}:00", "at_22:00"]
    return head, sorted(rows, key=lambda r: -r[1])
