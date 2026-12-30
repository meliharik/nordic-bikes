"""The makers of the page data: numbers that travel as text, streets that become lines, and the side of the sea."""

import json
from pathlib import Path

import citymap
import closer
import machine
import numpy as np
import pandas as pd
from pack import drawn, likely, pack, pack_line, tidy
from shapely.geometry import LineString, box

from bikelab import plan


SITE = Path(__file__).parent.parent / "site"


def unpack(text):
    """The same as dec() in site/src/lib.js."""
    out, value, shift = [], 0, 0
    for c in text:
        v = ord(c) - 63
        value |= (v & 31) << shift
        shift += 5
        if v < 32:
            out.append(~(value >> 1) if value & 1 else value >> 1)
            value = shift = 0
    return out


def test_numbers_survive_the_trip_to_the_browser():
    n = [0, 1, -1, 15, 16, -16, 1234567, -987654]
    assert unpack(pack(n)) == n


def test_a_line_keeps_its_shape_and_loses_the_rest():
    xy = [(0, 0), (50, 1), (100, 0), (100, 80)]
    steps = np.reshape(unpack(pack_line(xy, 4)), (-1, 2))
    assert np.cumsum(steps, axis=0).tolist() == [[0, 0], [100, 0], [100, 80]]
    assert pack_line([(3, 3), (3.2, 3.1)], 4) is None


def test_streets_are_joined_until_three_meet():
    # three arms that meet in 0, one of them two pieces long, and a circle on its own
    u, v = np.array([0, 0, 0, 3, 10, 11, 12]), np.array([1, 2, 3, 4, 11, 12, 10])
    lines = citymap.chains(u, v)
    assert sorted(len(p) for p in lines) == [2, 2, 3, 4]
    assert {p[0] for p in lines} | {p[-1] for p in lines} >= {0, 1, 2, 4}


def test_the_sea_is_on_the_right_hand_of_the_coast():
    north = LineString([(0, -1), (0, 11)])
    (water,) = citymap.sea([north], box(-5, 0, 5, 10))
    assert water.bounds == (0, 0, 5, 10)


def test_a_range_reads_from_small_to_large():
    assert likely(-30.3, -24.0) == "24 to 30"
    assert likely(-4.4, 8.1) == "−4 to 8"
    assert likely(-0.2, 9.6) == "0 to 10"
    assert likely(0.35, 1.52, 1) == "0.3 to 1.5"


def test_bikes_that_came_in_the_morning_are_there_at_noon():
    work, home = np.zeros(24), np.zeros(24)
    work[8], work[16] = 6, -6  # six bikes come at eight and leave at four
    home[8], home[16] = -6, 6
    stands = [
        {"sid": 3, "name": "Work", "active": True, "tide": work.tolist()},
        {"sid": 5, "name": "Home", "active": True, "tide": home.tolist()},
        {"sid": 9, "name": "Closed", "active": False, "tide": work.tolist()},
    ]
    D, F = {}, {}
    closer.tide(stands, D, F)
    assert (F["tidebikes"], F["tidehour"], F["gain1"], F["lose1"]) == ("6", "9:00", "Work", "Home")
    ((sid, *level), _) = D["tide"]
    assert (sid, len(level), level[2], level[3], level[-1]) == (3, 19, 0, 600, 0)  # hundredths, five to midnight


def test_the_profile_of_a_single_stand():
    first = (pd.Timestamp("2024-12-01") - pd.Timestamp(0)).days
    day = np.repeat(np.arange(first, first + 62), 3)  # December and January, three rides a day from the first stand
    o, d = np.zeros(len(day), int), np.tile([1, 1, 0], 62)
    D = {"stands": [["A"], ["B"]], "order": [0]}
    closer.profiles(o, d, day, np.full(len(day), 17), np.full(len(day), 600), [2024, 2025], D)
    ((k, rate, hours, to, minutes, back),) = D["find"]
    assert (k, minutes, back, to[0]) == (0, 10, 33.33, [1, 66.67])
    assert rate == [2, 2]  # the average of three that leave and one that comes back
    assert hours[17] == 1000 and sum(hours) == 1000


def test_the_norwegian_pages_quote_helsinki_correctly():
    # the bikes of Helsinki count their kilometres, the note of the Norwegian pages has the difference as a typed number
    longer = json.loads((SITE / "data/helsinki.facts.json").read_text())["longer"]
    assert f"the real total is {longer}% larger than this way" in (SITE / "pages/notes.html").read_text()


def test_a_label_rounds_like_the_text_beside_it():
    # 5.4698 is 5 in the text. With one decimal it would be 5.5, and the label under the bar would say 6
    assert drawn(5.4698) == 5.47 and drawn([5.4698, 1]) == [5.47, 1.0]
    assert tidy([["Oslo", 2018, 5.4698]]) == [["Oslo", 2018, 5.5]]


def test_a_number_without_change_has_no_sign():
    assert [machine.sign(v) for v in (0.04, -0.04, 0.26, -1)] == ["0.0", "0.0", "+0.3", "−1.0"]
    assert machine.signed(-0.113, 0.043, 2) == "−0.11 to +0.04"


def test_streets_for_the_wrong_routes_are_scored_against_none():
    # hidden streets make an error of 100, the real ones 90, those of other routes 95
    gain = [
        {"better": machine.TWO_GRAPHS, "worse": machine.HIDDEN, "squared": [10, 0, 0]},
        {"better": machine.TWO_GRAPHS, "worse": machine.SHUFFLED, "squared": [100 * (1 - 90 / 95), 0, 0]},
    ]
    assert round(machine.shuffled({"gain": gain}), 6) == 5


def test_the_network_sees_what_its_table_lists():
    n = {(who, kind): len(some) for who, kind, some in machine.INPUTS}
    assert n["stand", "past"] == plan.N_INPUT and n["stand", "hour"] == 15 + len(plan.HORIZONS)
    assert n["stand", "surroundings"] == len(plan.STATIC) and n["route", "way"] + n["route", "street"] == 8


def test_every_technical_text_has_one_in_plain_words():
    for page in (SITE / "pages").glob("*.html"):
        for section in page.read_text().split("<section ")[1:]:
            assert section.count('<p class="plain">') == section.count('<p class="tech">') <= 1, section[:40]


def test_the_last_screen_knows_every_page():
    cards = json.loads((SITE / "pages/next.json").read_text())
    known = {c["page"] for c in cards["cities"] + cards["also"]}
    assert known == {p.stem for p in (SITE / "pages").glob("*.html")} - {"notes"}
