"""One trip format for every city.

A trip table is a pandas DataFrame with these columns:

    t      unix seconds of the start, in local wall clock time (naive)
    utc    unix seconds of the start, in UTC
    dur    trip length in seconds
    o, d   integer index of the start and end station, minus one when unknown
    dist   metres measured by the bike, minus one when the city does not report it
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


def local_to_utc(t_local, tz):
    s = pd.DatetimeIndex(pd.to_datetime(np.asarray(t_local, "int64"), unit="s"))
    z = s.tz_localize(tz, ambiguous=np.zeros(len(s), bool), nonexistent="shift_forward")
    return (z.tz_convert("UTC").tz_localize(None) - pd.Timestamp(0)) // pd.Timedelta(seconds=1)


def utc_to_local(t_utc, tz):
    s = pd.DatetimeIndex(pd.to_datetime(np.asarray(t_utc, "int64"), unit="s", utc=True))
    return (s.tz_convert(tz).tz_localize(None) - pd.Timestamp(0)) // pd.Timedelta(seconds=1)


def add_calendar(trips):
    """Columns that nearly every analysis needs, computed once. Dates are looked up per day, not per trip, to stay light."""
    t = trips["t"].to_numpy("int64")
    day = (t // 86400).astype("int32")
    trips["day"] = day
    trips["hour"] = ((t % 86400) // 3600).astype("int8")
    trips["dow"] = ((day + 3) % 7).astype("int8")  # Monday is 0
    first = int(day.min()) if len(day) else 0
    dates = pd.to_datetime(np.arange(first, (int(day.max()) if len(day) else 0) + 1), unit="D")
    k = day - first
    trips["year"] = dates.year.to_numpy("int16")[k]
    trips["month"] = dates.month.to_numpy("int8")[k]
    return trips


def save(trips, stations, folder, report=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    keep = [c for c in ["t", "utc", "dur", "o", "d", "dist", "bike", "kind", "member"] if c in trips]
    trips[keep].to_parquet(folder / "trips.parquet", compression="zstd", index=False)
    stations.to_csv(folder / "stations.csv", index=False)
    if report is not None:
        (folder / "cleaning.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))


def load(folder, since=None, until=None):
    """Trips and stations of one city. Dates as in 2025-04-01 limit what is read from disk, both ends included."""
    folder = Path(folder)
    rule = []
    if since:
        rule.append(("t", ">=", int(pd.Timestamp(since).timestamp())))
    if until:
        rule.append(("t", "<", int(pd.Timestamp(until).timestamp()) + 86400))
    table = pq.read_table(folder / "trips.parquet", filters=rule or None)
    trips = add_calendar(table.to_pandas(split_blocks=True, self_destruct=True))  # avoids holding the table twice
    stations = pd.read_csv(folder / "stations.csv", dtype={"id": str})
    return trips, stations


def departures(folder, n_stations):
    """All rides that ever left each station, read without loading the rest of the table."""
    o = pq.read_table(Path(folder) / "trips.parquet", columns=["o"])["o"].to_numpy()
    return np.bincount(o, minlength=n_stations)
