"""The street network as a graph, and what a ride between two stations looks like on it.

Edges carry length, climb, whether there is somewhere safe to cycle, and a traffic stress score. The
features are built from OpenStreetMap tags, so they are a proxy: a missing tag looks like a missing lane.
"""

from dataclasses import dataclass

import numpy as np
from numba import njit
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from .cities import CITIES
from .context import Dem
from .geo import to_xy
from .util import read_json

BUSY = {
    "motorway": 4,
    "motorway_link": 4,
    "trunk": 4,
    "trunk_link": 4,
    "primary": 4,
    "primary_link": 4,
    "secondary": 3,
    "secondary_link": 3,
    "tertiary": 2,
    "tertiary_link": 2,
    "unclassified": 2,
    "residential": 1,
    "service": 1,
    "living_street": 1,
    "pedestrian": 1,
    "cycleway": 0,
    "path": 0,
    "footway": 1,
    "track": 1,
    "steps": 3,
}
LANE = {"lane", "track", "opposite_lane", "opposite_track", "separate", "shared_busway", "share_busway"}


@dataclass
class Streets:
    key: str
    lat: np.ndarray
    lon: np.ndarray
    xy: np.ndarray
    z: np.ndarray
    u: np.ndarray
    v: np.ndarray
    length: np.ndarray
    bike: np.ndarray  # one where the street has cycling infrastructure
    stress: np.ndarray  # zero calm, four a main road
    way: np.ndarray
    kind: np.ndarray

    @property
    def climb(self):
        return self.z[self.v] - self.z[self.u]


def _tags(t):
    h = t["highway"]
    side = {t.get(k, "") for k in ("cycleway", "cycleway:left", "cycleway:right", "cycleway:both")}
    designated = t.get("bicycle") == "designated"
    infra = h == "cycleway" or bool(side & LANE) or (h in ("path", "footway", "track") and designated)
    stress = BUSY.get(h, 2)
    try:
        speed = float(str(t.get("maxspeed", "")).split()[0])
    except (ValueError, IndexError):
        speed = 0
    if stress == 2 and speed >= 50:
        stress = 3
    if stress >= 2 and speed and speed <= 30:
        stress -= 1
    if infra:
        stress = 0 if h in ("cycleway", "path", "footway", "track") else max(0, stress - 2)
    return infra, stress


def load_streets(folder, key, walkable=False):
    o = read_json(folder, f"osm_{key}")
    dem = Dem(folder, key)
    ids, la, lo, U, V, B, S, W, K = {}, [], [], [], [], [], [], [], []
    for wid, t, nodes, g in o["ways"]:
        h = t.get("highway")
        if h in ("motorway", "motorway_link") or t.get("access") in ("private", "no") and h == "service":
            continue
        if not walkable and h in ("steps",):
            continue
        xy = np.cumsum(np.array(g, float).reshape(-1, 2), axis=0) / 1e6
        infra, stress = _tags(t)
        row = []
        for n, (x, y) in zip(nodes, xy):
            i = ids.get(n)
            if i is None:
                i = ids[n] = len(la)
                la.append(y)
                lo.append(x)
            row.append(i)
        for a, b in zip(row[:-1], row[1:]):
            if a != b:
                U.append(a), V.append(b), B.append(infra), S.append(stress), W.append(wid), K.append(h)
    la, lo = np.array(la), np.array(lo)
    xy = np.column_stack(to_xy(la, lo, *CITIES[key].center))
    U, V = np.array(U), np.array(V)
    L = np.maximum(0.5, np.sqrt(((xy[U] - xy[V]) ** 2).sum(1)))
    n = len(la)
    _, comp = connected_components(csr_matrix((np.ones(len(U)), (U, V)), (n, n)), directed=False)
    big = comp == np.bincount(comp).argmax()
    keep = big[U]
    new = np.cumsum(big) - 1
    return Streets(
        key,
        la[big],
        lo[big],
        xy[big],
        np.maximum(0, dem(la[big], lo[big])),
        new[U[keep]],
        new[V[keep]],
        L[keep],
        np.array(B)[keep].astype(float),
        np.array(S)[keep].astype(float),
        np.array(W)[keep],
        np.array(K)[keep],
    )


def cost(st, detour_main=0.35, bonus_bike=0.15, climb=6.0):
    """Metres that feel longer on busy streets and uphill, and a little shorter on bike paths."""
    f = 1 + detour_main * (st.stress / 4) - bonus_bike * st.bike
    up = np.maximum(0, st.climb)
    down = np.maximum(0, -st.climb)
    return st.length * f + climb * up, st.length * f + climb * down


FEATURES = ("metres", "up", "down", "bike", "stress", "main")


def routes_between(st, lat, lon, weights=None):
    """Cheapest route for every pair of stations, summarised as features. Also returns the search trees."""
    sxy = np.column_stack(to_xy(lat, lon, *CITIES[st.key].center))
    snap, node = cKDTree(st.xy).query(sxy)
    n, N = len(st.lat), len(lat)
    fwd, back = cost(st) if weights is None else weights
    A = _pairs_graph(st, fwd, back, n)
    edge = _edge_lookup(st)
    up, down = np.maximum(0, st.climb), np.maximum(0, -st.climb)
    feats = {k: np.zeros((N, N), np.float32) for k in FEATURES}
    reach = np.zeros((N, N), bool)
    trees = np.zeros((N, n), np.int32)
    for i0 in range(0, N, 32):
        idx = np.arange(i0, min(N, i0 + 32))
        D, P = dijkstra(A, directed=True, indices=node[idx], return_predecessors=True)
        for r, i in enumerate(idx):
            order = np.argsort(D[r], kind="stable")
            order = order[np.isfinite(D[r][order])]
            par = P[r][order]
            ch, pa = order[par >= 0], par[par >= 0]
            e, sign = edge(pa, ch)
            L = st.length[e]
            add = np.stack(
                [
                    L,
                    np.where(sign > 0, up[e], down[e]),
                    np.where(sign > 0, down[e], up[e]),
                    L * st.bike[e],
                    L * st.stress[e],
                    L * (st.stress[e] >= 3),
                ]
            )
            acc = _accumulate(ch.astype(np.int64), pa.astype(np.int64), add, n)
            for k, name in enumerate(FEATURES):
                feats[name][i] = acc[k][node]
            reach[i] = np.isfinite(D[r][node])
            trees[i] = P[r]
    M = np.maximum(feats["metres"], 1)
    for k in ("bike", "stress", "main"):
        feats[k] /= M
    feats["metres"] += (snap[:, None] + snap[None, :]).astype(np.float32)
    feats["reachable"] = reach
    return feats, node, trees


@njit(cache=True)
def _accumulate(ch, pa, add, n):
    """Children arrive in order of distance, so parents are always finished first."""
    out = np.zeros((add.shape[0], n))
    for j in range(len(ch)):
        for k in range(add.shape[0]):
            out[k, ch[j]] = out[k, pa[j]] + add[k, j]
    return out


def _pairs_graph(st, fwd, back, n):
    u, v = np.concatenate([st.u, st.v]), np.concatenate([st.v, st.u])
    w = np.concatenate([fwd, back])
    o = np.lexsort((w, v, u))
    u, v, w = u[o], v[o], w[o]
    first = np.ones(len(u), bool)
    first[1:] = (u[1:] != u[:-1]) | (v[1:] != v[:-1])
    return csr_matrix((w[first], (u[first], v[first])), (n, n))


def _edge_lookup(st):
    """Find the edge index and direction for arrays of node pairs."""
    n = len(st.lat)
    k = np.concatenate([st.u.astype("int64") * n + st.v, st.v.astype("int64") * n + st.u])
    idx = np.concatenate([np.arange(len(st.u)), np.arange(len(st.u))])
    sg = np.concatenate([np.ones(len(st.u)), -np.ones(len(st.u))])
    L = np.concatenate([st.length, st.length])
    o = np.lexsort((L, k))
    k, idx, sg = k[o], idx[o], sg[o]

    def f(a, b):
        p = np.searchsorted(k, np.asarray(a, "int64") * n + np.asarray(b, "int64"))
        return idx[p], sg[p]

    return f


def path_nodes(pred, target):
    out = [target]
    while pred[out[-1]] >= 0:
        out.append(pred[out[-1]])
    return out[::-1]
