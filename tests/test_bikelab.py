"""Small checks of the parts where a silent mistake would change the numbers on the pages."""

import gzip
import json

import numpy as np
import pandas as pd
import pytest

from bikelab import context, crowds, exposure, flows, sources, stories, trips, weather_model
from bikelab.geo import haversine, sun_elevation
from bikelab.util import clean_json, day_number, read_json


def seconds(text):
    return int(pd.Timestamp(text).timestamp())


def test_urban_sharing_file_is_read_in_utc_and_shown_in_local_time():
    body = (
        b"started_at,ended_at,duration,start_station_id,start_station_name,start_station_description,"
        b"start_station_latitude,start_station_longitude,end_station_id,end_station_name,end_station_description,"
        b"end_station_latitude,end_station_longitude\n"
        b"2026-07-11 21:00:00.123000+00:00,2026-07-11 21:10:00.123000+00:00,600,1,A,,59.91,10.74,2,B,,59.92,10.75\n"
    )
    x, stations = sources.parse_urban(body)
    assert x["utc"].iloc[0] == seconds("2026-07-11 21:00:00")
    local = np.asarray(trips.utc_to_local(x["utc"], "Europe/Oslo"))
    assert local[0] == seconds("2026-07-11 23:00:00")  # kick off against England
    assert set(stations["id"].astype(str)) == {"1", "2"}


HSL = (
    "Departure,Return,Departure station id,Departure station name,Return station id,Return station name,"
    "Covered distance (m),Duration (sec.)\r\n"
)


def test_helsinki_duration_comes_from_the_file():
    row = "2021-09-16T08:00:00,2021-09-16T08:12:30,030,Itämerentori,031,Marian sairaala,2100,745\r\n"
    x, _ = sources.parse_hsl((HSL + row).encode())
    assert (x["dur"].iloc[0], x["dist"].iloc[0]) == (745, 2100)


def test_helsinki_october_2021_has_no_durations_but_two_time_stamps():
    row = "2021-10-31T23:58:30,2021-11-01T00:11:49,074,Rajasaarentie,030,Itämerentori,3206,\r\n"
    x, _ = sources.parse_hsl((HSL + row).encode())
    assert x["dur"].iloc[0] == 13 * 60 + 19


def test_cleaning_counts_every_row_once():
    stations = pd.DataFrame({"id": ["a", "b"], "sid": [0, 1]})
    raw = pd.DataFrame(
        [
            (0, 0, 600, "a", "b"),  # a ride
            (0, 0, 600, "a", "b"),  # the same row published twice
            (100, 100, 40, "a", "b"),  # under a minute
            (200, 200, 170, "a", "a"),  # back to the same stand after less than three minutes
            (300, 300, 4 * 3600, "a", "b"),  # forgot to dock
            (400, 400, 600, "a", "workshop"),  # not a public stand
            (500, 500, 900, "b", "b"),  # a real round trip
        ],
        columns=["t", "utc", "dur", "a", "b"],
    )
    report = {}
    x = sources.clean(raw, stations, report)
    assert len(x) == report["trips kept"] == 2
    assert report["rows published"] == sum(v for k, v in report.items() if k != "rows published")


def test_calendar_columns():
    t = [seconds("2024-02-29 23:59:59"), seconds("2024-03-01 00:00:00"), seconds("2025-01-01 05:00:00")]
    x = trips.add_calendar(pd.DataFrame({"t": t}))
    assert x["month"].tolist() == [2, 3, 1]
    assert x["year"].tolist() == [2024, 2024, 2025]
    assert x["hour"].tolist() == [23, 0, 5]
    assert x["dow"].tolist() == [3, 4, 2]  # Monday is 0


def test_load_reads_only_the_days_asked_for(tmp_path):
    days = ["2024-05-01 00:00", "2024-05-02 12:00", "2024-05-03 23:59", "2024-05-04 00:00"]
    table = pd.DataFrame({"t": [seconds(d) for d in days], "utc": 0, "dur": 600, "o": 0, "d": 1})
    trips.save(table, pd.DataFrame({"id": ["a", "b"], "sid": [0, 1]}), tmp_path)
    x, _ = trips.load(tmp_path, "2024-05-02", "2024-05-03")
    assert len(x) == 2


@pytest.mark.parametrize("year,eve", [(2019, "2019-06-21"), (2024, "2024-06-21"), (2025, "2025-06-20")])
def test_midsummer_eve_is_a_holiday_in_finland(year, eve):
    assert pd.Timestamp(eve) in context.holiday_table("FI", [year])


def decode(text):
    """The decoder of site.js in Python."""
    v, i = [], 0
    while i < len(text):
        r = shift = 0
        while True:
            b = ord(text[i]) - 63
            i += 1
            r |= (b & 31) << shift
            shift += 5
            if b < 32:
                break
        v.append((r >> 1) ^ -(r & 1))
    return np.cumsum(np.array(v).reshape(-1, 2), axis=0) * exposure.GRID


def test_lines_survive_the_trip_to_the_browser():
    xy = np.array([[0.0, 0.0], [812.0, -40.0], [820.0, -1204.0], [-3000.0, 77.0]])
    assert np.abs(decode(exposure.encode(xy)) - xy).max() <= exposure.GRID


def test_a_sudden_crowd_is_found_and_a_normal_week_is_not():
    hours = 24 * 7 * 15
    x = np.zeros((2, hours), "int32")
    x[:, 12::24] = 5  # five rides at noon, every day
    at = 24 * 7 * 7 + 13
    x[1, at : at + 2] = 120
    f = crowds.find(x, first=0)
    assert set(f["sid"]) == {1}
    assert (f["n"].iloc[0], f["usual"].iloc[0]) == (245, 5)
    x[1] = 0
    x[1, at : at + 2] = 120  # a stand that was never used before is new, not surprising
    assert crowds.find(x, first=0).empty


def test_silent_hours_need_a_busy_neighbourhood():
    day0, weeks = day_number("2025-03-03"), 9
    rows = [(day0 + d, h) for d in range(7 * weeks) for h in range(6, 24) for _ in range(20)]
    x = pd.DataFrame(rows, columns=["day", "hour"])
    gone = (x["day"] == day0 + 30) & x["hour"].between(8, 13)
    s = stories.silent_hours(x[~gone])
    assert (s["runs"], s["hours"]) == (1, 6)
    assert s["days"] == [day0 + 30]


def test_geometry():
    assert haversine(60.17, 24.94, 60.17, 24.94) == 0
    assert 390_000 < haversine(59.913, 10.752, 60.169, 24.938) / 2 < 400_000  # Oslo to Helsinki is about 790 km
    noon = sun_elevation(seconds("2025-06-21 10:20:00"), 60.17, 24.94)
    assert 52.5 < noon < 53.6  # 90 - 60.17 + 23.44


def test_result_files_hold_plain_numbers(tmp_path):
    x = clean_json({1: np.float64(1.23456789), "a": np.array([1, 2]), "b": np.nan})
    assert json.loads(json.dumps(x)) == {"1": 1.23457, "a": [1, 2], "b": None}
    (tmp_path / "x.json.gz").write_bytes(gzip.compress(b'{"ok": 1}'))
    assert read_json(tmp_path, "x") == {"ok": 1}


def test_a_wet_year_is_not_a_bad_year():
    """Three years with the same riders. The second one had three times the rain, and rain keeps people at home."""
    rng = np.random.default_rng(4)
    day = np.arange(day_number("2021-01-01"), day_number("2024-01-01"))
    date = pd.to_datetime(day * 86400, unit="s")
    season = np.sin((date.dayofyear.to_numpy() - 100) / 365 * 2 * np.pi)
    rain = rng.exponential(2, len(day)) * np.where(date.year == 2022, 3, 1) * (rng.random(len(day)) < 0.5)
    daily = pd.DataFrame(
        {
            "day": day,
            "temp": 8 + 9 * season + rng.normal(0, 3, len(day)),
            "rain": rain,
            "wind": rng.gamma(4, 3, len(day)),
            "cloud": rng.uniform(0, 100, len(day)),
            "fresh_snow": rng.random(len(day)) < 0.03,
            "daylight": 12 + 6 * season,
            "dow": (day + 3) % 7,
            "day_off": rng.random(len(day)) < 0.03,
            "away": rng.random(len(day)) < 0.03,
        }
    )
    dry = 300 * np.exp(0.4 * season)
    n = rng.poisson(dry * np.exp(-0.05 * np.minimum(rain, 14)))
    rides = pd.DataFrame({"day": np.repeat(day, n), "year": np.repeat(date.year, n)})
    f = weather_model.daily_frame(rides, daily)
    years = weather_model.normal_years(rides, daily, weather_model.fit(f), draws=100)["years"]
    real = [n[date.year == y].sum() / dry[date.year == y].sum() for y in (2021, 2022, 2023)]
    for y, share in zip(years, real):
        assert y["trips"] == n[date.year == y["year"]].sum()
        assert y["lo"] < y["weather"] < y["hi"]
        assert y["weather"] == pytest.approx((share / np.mean(real) - 1) * 100, abs=1.5)
    assert years[1]["weather"] < -4 and max(v["normal"] for v in years) / min(v["normal"] for v in years) < 1.02


def test_the_price_of_a_hill_comes_with_a_range():
    """Pairs of stands a kilometre apart, one of them 17 metres higher, and every way up takes a fifth longer."""
    rng = np.random.default_rng(1)
    pairs = 30
    stands = pd.DataFrame({"lat": np.tile([0.0, 0.009], pairs), "lon": np.repeat(np.arange(pairs) * 1.0, 2)})
    stands["elev"] = np.tile([0.0, 17.0], pairs)
    rows = [
        (2 * i + a, 2 * i + 1 - a, 300 * (1.2 if a == 0 else 1) * rng.lognormal(0, 0.2))
        for i in range(pairs)
        for a in (0, 1)
        for _ in range(60)
    ]
    out = flows.hill_speed(pd.DataFrame(rows, columns=["o", "d", "dur"]), stands)
    (band,) = out["bands"]
    assert (out["pairs"], band["from"], band["to"]) == (pairs, 1.5, 2)
    assert band["low"] < band["slower"] < band["high"]
    assert band["slower"] == pytest.approx(20, abs=3)


def test_an_hour_of_rain_is_compared_with_dry_hours_around_it():
    rng = np.random.default_rng(2)
    first, days = day_number("2025-03-03"), 7 * 30
    day, hour = np.repeat(np.arange(first, first + days), 24), np.tile(np.arange(24), days)
    rain = np.where(rng.random(len(day)) < 0.15, 1.0, 0.0)
    n = rng.poisson(np.where(hour >= 6, 60, 0) * np.where(rain > 0, 0.7, 1))
    rides = pd.DataFrame({"day": np.repeat(day, n), "hour": np.repeat(hour, n)})
    weather = pd.DataFrame({"day": day, "hour": hour, "rain": rain, "holiday": 0})
    q = weather_model.rain_by_moment(rides, weather)
    for slot, v in q["slots"].items():
        lo, hi = q["ranges"][slot]["steady"]
        assert lo < v["steady"] < hi
        assert v["steady"] == pytest.approx(-30, abs=4)
