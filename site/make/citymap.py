"""The map of a city for its page: main streets, small streets, and water as areas.

Everything comes from the street file in context/. Coordinates are whole metres east and north of the city centre.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd
import shapely
import shapely.ops
from pack import pack_line
from shapely.geometry import LineString, Point, Polygon, box

from bikelab import streets
from bikelab.cities import CITIES
from bikelab.geo import to_xy
from bikelab.util import read_json

MAIN = ["motorway", "trunk", "primary", "secondary", "tertiary"]
MAIN += [k + "_link" for k in MAIN]
SMALL = ["residential", "unclassified", "living_street", "pedestrian"]


class Detail(NamedTuple):
    main: float = 4  # metres by which a drawn main street may miss the real one
    small: float = 6
    shortest: float = 60  # small streets below this length are left out
    around: float = 900  # metres of map outside the last stand


DETAIL = {"helsinki": Detail(9, 14, 140), "tartu": Detail(shortest=70, around=700)}  # the largest map and the smallest


def build(city, data, context):
    d = DETAIL.get(city, Detail())
    centre = CITIES[city].center
    st = streets.load_streets(context, city, walkable=True)
    s = pd.read_csv(f"{data}/{city}/stations.csv")
    sx, sy = to_xy(s.lat.to_numpy(), s.lon.to_numpy(), *centre)
    west, east = np.quantile(sx, 0.002) - d.around, np.quantile(sx, 0.998) + d.around
    south, north = np.quantile(sy, 0.002) - d.around, np.quantile(sy, 0.998) + d.around

    x, y = st.xy.T
    inside = (x > west) & (x < east) & (y > south) & (y < north)
    ok = inside[st.u] & inside[st.v] & (st.u != st.v)
    return {
        "major": street_lines(st, ok & np.isin(st.kind, MAIN), d.main, d.shortest * 0.4),
        "minor": street_lines(st, ok & np.isin(st.kind, SMALL), d.small, d.shortest),
        "water": water(city, context, centre, d.main),
    }


def street_lines(st, keep, tolerance, shortest):
    out = []
    for path in chains(st.u[keep], st.v[keep]):
        xy = st.xy[path]
        if np.hypot(*np.diff(xy, axis=0).T).sum() >= shortest and (text := pack_line(xy, tolerance)):
            out.append(text)
    return out


def chains(u, v):
    """Pieces of street joined into long lines that end where three streets meet."""
    at = {}
    for i, (a, b) in enumerate(zip(u.tolist(), v.tolist())):
        at.setdefault(a, []).append((b, i))
        at.setdefault(b, []).append((a, i))
    seen = np.zeros(len(u), bool)

    def walk(a, b, i):
        path = [a, b]
        seen[i] = True
        while len(at[path[-1]]) == 2:
            on = [q for q in at[path[-1]] if not seen[q[1]]]
            if not on:
                break
            path.append(on[0][0])
            seen[on[0][1]] = True
        return path

    out = [walk(a, b, i) for a, q in at.items() if len(q) != 2 for b, i in q if not seen[i]]
    for i in range(len(u)):  # what is left are circles
        if not seen[i]:
            out.append(walk(int(u[i]), int(v[i]), i))
    return out


# ---------- water
def water(city, context, centre, tolerance):
    osm = read_json(context, f"osm_{city}")
    b = osm["bbox"]
    fx, fy = to_xy(np.array([b[0], b[2]]), np.array([b[1], b[3]]), *centre)
    frame = box(fx[0] + 8, fy[0] + 8, fx[1] - 8, fy[1] - 8)
    coast, banks, rivers, lakes = shores(osm, centre)

    parts = (sea(coast, frame) if coast else []) + (wide_rivers(banks, rivers, frame) if banks and rivers else [])
    parts += [p for p in lakes if p.area > 9000 and p.intersects(frame)]
    if not parts:
        return []
    wet = shapely.union_all([p.buffer(0) for p in parts]).intersection(frame)
    more = beyond(wet, frame)
    if more:
        wet = wet.union(shapely.union_all([m.buffer(0.5) for m in more]))
    wet = wet.simplify(tolerance * 1.3)
    out = []
    for g in getattr(wet, "geoms", [wet]):
        if g.geom_type == "Polygon" and g.area > 7000:
            rings = [g.exterior, *(i for i in g.interiors if Polygon(i).area > 2500)]
            out.append([pack_line(r.coords, 2) for r in rings])
    return out


def shores(osm, centre):
    """Every line of water in the street file, sorted by what it is."""
    coast, banks, rivers, lakes = [], [], [], []
    for _, kind, rings in osm["water"]:
        for role, g in rings:
            lonlat = np.array(g, float).reshape(-1, 2) / 1e5
            xy = np.column_stack(to_xy(lonlat[:, 1], lonlat[:, 0], *centre))
            if len(xy) < 2:
                continue
            closed = len(xy) > 3 and np.hypot(*(xy[0] - xy[-1])) < 2
            if kind == "coastline":
                coast.append(LineString(xy))
            elif kind == "river":
                rivers.append(LineString(xy))
            elif closed and role == "o":
                lakes.append(Polygon(xy).buffer(0))
            elif closed or kind == "rel":
                banks.append(LineString(xy))
    return coast, banks, rivers, lakes


def pieces(lines, frame):
    """The areas into which some lines cut the frame."""
    cut = [g for g in (line.intersection(frame) for line in lines) if not g.is_empty]
    return list(shapely.ops.polygonize(shapely.union_all(cut + [frame.boundary])))


def sea(coast, frame):
    """The sea lies on the right hand of every coastline. Each metre of coast votes for the areas beside it."""
    areas = pieces(coast, frame)
    tree, votes = shapely.STRtree(areas), np.zeros(len(areas))
    for line in coast:
        q = np.asarray(line.coords)
        d = np.diff(q, axis=0)
        n = np.hypot(*d.T)
        good = n > 0.5
        middle = (q[1:] + q[:-1])[good] / 2
        right = np.column_stack([d[good, 1], -d[good, 0]]) / n[good, None]
        for side in (1, -1):
            i, j = tree.query(shapely.points(middle + side * right * 1.5), predicate="within")
            np.add.at(votes, j, side * n[good][i])
    return [p for p, v in zip(areas, votes) if v > 0]


def wide_rivers(banks, rivers, frame):
    """The areas between river banks: those with the line of a river inside."""
    middle = shapely.union_all([r.intersection(frame) for r in rivers])
    areas = [p.buffer(0) for p in pieces(banks, frame)]
    return [p for p in areas if p.intersection(middle).length > 150 and p.area < frame.area * 0.3]


def beyond(wet, frame, far=9000, edge=6):
    """The data ends at a straight line, the sea does not: boxes that carry it on outside the frame."""
    x0, y0, x1, y1 = frame.bounds
    strips = {
        "south": box(x0, y0, x1, y0 + edge),
        "north": box(x0, y1 - edge, x1, y1),
        "west": box(x0, y0, x0 + edge, y1),
        "east": box(x1 - edge, y0, x1, y1),
    }
    out = []
    for side, strip in strips.items():
        level = side in ("south", "north")
        t = wet.intersection(strip)
        spans = []
        for g in getattr(t, "geoms", [t]):
            if g.geom_type == "Polygon" and not g.is_empty:
                a, b, c, d = g.bounds
                spans.append((a, c) if level else (b, d))
        joined = []
        for p, q in sorted(spans):
            if joined and p - joined[-1][1] < 1800:
                joined[-1][1] = max(q, joined[-1][1])
            else:
                joined.append([p, q])
        for p, q in joined:
            open_water = sum(min(d, q) - max(c, p) for c, d in spans if d > p and c < q)
            if q - p < 1500 or open_water < 0.5 * (q - p):
                continue  # rivers and narrow arms simply end
            if side == "south":
                out.append(box(p, y0 - far, q, y0 + 1))
            elif side == "north":
                out.append(box(p, y1 - 1, q, y1 + far))
            elif side == "west":
                out.append(box(x0 - far, p, x0 + 1, q))
            else:
                out.append(box(x1 - 1, p, x1 + far, q))
    for cx, cy, h, v in ((x0, y0, -1, -1), (x1, y0, 1, -1), (x0, y1, -1, 1), (x1, y1, 1, 1)):
        if wet.buffer(1).contains(Point(cx - h * 12, cy - v * 12)):
            (left, right), (low, high) = sorted((cx, cx + h * far)), sorted((cy, cy + v * far))
            out.append(box(left, low, right, high))
    return out
