"""Everything around a trip: weather, daylight, holidays, height and the street map.

The files were collected once, in December 2026, and live in the context folder of the nordic-bikes repository.
A project of its own can fetch them:

    python -m bikelab.context oslo bergen trondheim --out context
"""

import argparse
import urllib.request
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
from dateutil.easter import easter

from .cities import CITIES
from .geo import sun_elevation
from .trips import utc_to_local
from .util import read_json

EXTRA_DAYS_OFF = {  # evenings and bridge days that behave like holidays
    "FI": lambda y: [_midsummer_eve(y), pd.Timestamp(y, 12, 24)],
    "NO": lambda y: [pd.Timestamp(y, 12, 24), pd.Timestamp(y, 12, 31)],
    "EE": lambda y: [],
}


def _midsummer_eve(year):
    d = pd.Timestamp(year, 6, 19)
    return d + pd.Timedelta(days=(4 - d.dayofweek) % 7)


def holiday_table(country, years):
    h = holidays.country_holidays(country, years=list(years), language="en_US")
    out = {
        pd.Timestamp(d): n
        for d, n in h.items()
        if "Sunday" not in n or "Easter" in n or "Pentecost" in n or "Whit" in n
    }
    for y in years:
        for d in EXTRA_DAYS_OFF[country](y):
            out.setdefault(
                d, "Midsummer Eve" if d.month == 6 else ("Christmas Eve" if d.day == 24 else "New Year's Eve")
            )
    return pd.Series(out).sort_index()


def hourly_weather(folder, key):
    """Hourly weather in local time, with daylight and holiday flags attached."""
    w = pd.read_parquet(Path(folder) / f"weather_{key}.parquet")
    city = CITIES[key]
    w["t"] = np.asarray(utc_to_local(w["utc"], city.tz))
    w = w.drop_duplicates("t")
    w["sun"] = sun_elevation(w["utc"].to_numpy() + 1800, *city.center)
    w["dark"] = (w["sun"] < -4).astype("int8")
    day = w["t"].to_numpy() // 86400
    hol = holiday_table(city.country, sorted(set(pd.to_datetime(w["t"], unit="s").dt.year)))
    hol_days = set(((hol.index - pd.Timestamp(0)) // pd.Timedelta(days=1)).tolist())
    w["holiday"] = np.isin(day, list(hol_days)).astype("int8")
    w["day"] = day.astype("int32")
    w["hour"] = ((w["t"] % 86400) // 3600).astype("int8")
    w["dow"] = ((w["day"] + 3) % 7).astype("int8")
    return w.reset_index(drop=True)


def daily_weather(hourly):
    """Day summaries over waking hours, because rain at four in the morning keeps nobody at home."""
    a = hourly[(hourly["hour"] >= 6) & (hourly["hour"] <= 22)]
    g = a.groupby("day")
    d = pd.DataFrame(
        {
            "temp": g["temp"].mean(),
            "tmax": g["temp"].max(),
            "rain": g["rain"].sum(),
            "rain_hours": g["rain"].apply(lambda s: float((s >= 0.1).sum())),
            "wind": g["wind"].mean(),
            "cloud": g["cloud"].mean(),
            "snow_depth": g["snow_depth"].mean(),
            "snowfall": g["snowfall"].sum(),
            "daylight": hourly.groupby("day")["sun"].apply(lambda s: float((s > 0).sum())),
            "holiday": g["holiday"].max(),
            "dow": g["dow"].first(),
        }
    )
    fall = hourly.groupby("day")["snowfall"].sum()
    d["fresh_snow"] = fall.rolling(3, min_periods=1).sum().clip(upper=20)  # centimetres over three days
    d["day_off"] = ((d["holiday"] > 0) & (d["dow"] < 5)).astype(float)  # a holiday on a Sunday is just a Sunday
    d["away"] = [quiet_week(pd.Timestamp(int(k), unit="D")) for k in d.index] * (d["day_off"] == 0) * 1.0
    return d.reset_index()


def quiet_week(day):
    """Easter week and the days between Christmas and New Year, when much of the Nordics leaves town."""
    e = easter(day.year)
    gap = (day.date() - e).days
    return float(-9 <= gap <= 1 or (day.month, day.day) >= (12, 21) or (day.month, day.day) <= (1, 2))


class Dem:
    """A coarse height grid with bilinear lookup."""

    def __init__(self, folder, key):
        m = read_json(folder, f"dem_{key}")
        self.s, self.w, self.dy, self.dx = m["s"], m["w"], m["dy"], m["dx"]
        self.z = np.array(m["z"], float).reshape(m["ny"], m["nx"])

    def __call__(self, lat, lon):
        y = np.clip((np.asarray(lat, float) - self.s) / self.dy, 0, self.z.shape[0] - 1.001)
        x = np.clip((np.asarray(lon, float) - self.w) / self.dx, 0, self.z.shape[1] - 1.001)
        i, j = y.astype(int), x.astype(int)
        a, b = y - i, x - j
        z = self.z
        return (
            z[i, j] * (1 - a) * (1 - b)
            + z[i + 1, j] * a * (1 - b)
            + z[i, j + 1] * (1 - a) * b
            + z[i + 1, j + 1] * a * b
        )


STORE = "https://raw.githubusercontent.com/meliharik/nordic-bikes/main/context/"


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--out", default="context")
    a = a.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for c in a.city:
        for f in (f"weather_{c}.parquet", f"dem_{c}.json.gz", f"osm_{c}.json.gz"):
            with urllib.request.urlopen(STORE + f, timeout=120) as r:
                (Path(a.out) / f).write_bytes(r.read())
            print(f)
