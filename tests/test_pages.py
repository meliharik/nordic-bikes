"""The makers of the page data: numbers that travel as text, streets that become lines, and the side of the sea."""

import citymap
import numpy as np
from pack import pack, pack_line
from shapely.geometry import LineString, box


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
