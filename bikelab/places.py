"""Why some stations are busy: a station is described by what surrounds it."""

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from .cities import CITIES
from .geo import to_xy
from .util import read_json

FOOD = {"restaurant", "cafe", "fast_food"}
NIGHT = {"bar", "pub", "nightclub"}
CAMPUS = {"university", "college"}
CULTURE = {"theatre", "cinema", "arts_centre", "library"}
WATERSIDE = {"beach_resort", "swimming_area", "marina"}
LEVELS = {
    "apartments": 4,
    "dormitory": 4,
    "residential": 3,
    "house": 1,
    "detached": 1,
    "terrace": 1,
    "semidetached_house": 1,
}

NAMES = {
    "offices": "Offices",
    "shops": "Shops",
    "food": "Cafes and restaurants",
    "night": "Bars and clubs",
    "campus": "University buildings",
    "schools": "Schools",
    "culture": "Cinemas, theatres, libraries",
    "rail": "Train or metro stop",
    "tram": "Tram stops",
    "parks": "Parks",
    "waterside": "Beaches and marinas",
    "sport": "Sports halls and gyms",
    "hotels": "Hotels and sights",
    "homes": "Homes, counted by floors",
    "center": "Distance from the centre",
    "elev": "Height above sea",
    "near": "Other stations within 500 m",
    "water_m": "Distance to water",
}


def poi_table(folder, key):
    o = read_json(folder, f"osm_{key}")
    rows = []
    for x, y, t in o["poi"]:
        a, r = t.get("amenity", ""), t.get("railway", "")
        kind = (
            "food"
            if a in FOOD
            else "night"
            if a in NIGHT
            else "campus"
            if a in CAMPUS
            else "culture"
            if a in CULTURE
            else "schools"
            if a in ("school", "kindergarten")
            else "rail"
            if r in ("station", "halt", "subway_entrance")
            else "tram"
            if r == "tram_stop"
            else "offices"
            if "office" in t
            else "shops"
            if "shop" in t
            else "parks"
            if t.get("leisure") == "park"
            else "waterside"
            if t.get("leisure") in WATERSIDE or t.get("natural") == "beach"
            else "sport"
            if t.get("leisure") in ("sports_centre", "stadium", "fitness_centre")
            else "hotels"
            if "tourism" in t
            else "other"
        )
        rows.append((y / 1e6, x / 1e6, kind))
    p = pd.DataFrame(rows, columns=["lat", "lon", "kind"])
    h = pd.DataFrame(
        [(y / 1e6, x / 1e6, _levels(b, lv)) for x, y, b, lv, _ in o["bld"]], columns=["lat", "lon", "floors"]
    )
    w = []
    for _, _, rings in o["water"]:
        for _, g in rings:
            w.append(np.array(g, float).reshape(-1, 2)[:, ::-1] / 1e5)
    return p, h, np.vstack(w) if w else np.zeros((0, 2))


def _levels(kind, text):
    try:
        return float(str(text).split(";")[0])
    except ValueError:
        return float(LEVELS.get(kind, 2))


def station_features(stations, folder, key, radius=300):
    lat0, lon0 = CITIES[key].center
    p, h, w = poi_table(folder, key)
    sx = np.column_stack(to_xy(stations["lat"], stations["lon"], lat0, lon0))
    out = pd.DataFrame(index=stations.index)
    for k in (
        "offices",
        "shops",
        "food",
        "night",
        "campus",
        "schools",
        "culture",
        "rail",
        "tram",
        "parks",
        "waterside",
        "sport",
        "hotels",
    ):
        q = p[p["kind"] == k]
        out[k] = _count(sx, np.column_stack(to_xy(q["lat"], q["lon"], lat0, lon0)), radius) if len(q) else 0
    hx = np.column_stack(to_xy(h["lat"], h["lon"], lat0, lon0))
    out["homes"] = _count(sx, hx, radius, h["floors"].to_numpy()) if len(h) else 0
    wx = np.column_stack(to_xy(w[:, 0], w[:, 1], lat0, lon0)) if len(w) else np.zeros((1, 2)) + 9e9
    out["water_m"] = cKDTree(_densify(wx)).query(sx)[0]
    d = np.sqrt(((sx[:, None] - sx[None]) ** 2).sum(-1))
    out["near"] = (d < 500).sum(1) - 1
    return out


def _densify(x):
    return x


def _count(a, b, r, weight=None):
    t = cKDTree(b)
    hits = t.query_ball_point(a, r)
    return np.array([len(i) if weight is None else weight[i].sum() for i in hits], float)


def explain_demand(frame, target, features, seed=0, rounds=400):
    """Ridge regression on standardised features with repeated cross validation and bootstrap bands."""
    from sklearn.linear_model import RidgeCV
    from sklearn.model_selection import RepeatedKFold, cross_val_predict, KFold

    X = frame[features].to_numpy(float)
    X = np.where(X >= 0, np.log1p(np.maximum(X, 0)), X)
    X = (X - X.mean(0)) / np.maximum(X.std(0), 1e-9)
    y = np.log(frame[target].to_numpy(float))
    model = RidgeCV(alphas=np.logspace(-1, 3, 25))
    r2 = []
    for tr, te in RepeatedKFold(n_splits=5, n_repeats=10, random_state=seed).split(X):
        m = model.fit(X[tr], y[tr])
        r2.append(1 - ((y[te] - m.predict(X[te])) ** 2).sum() / ((y[te] - y[tr].mean()) ** 2).sum())
    rng = np.random.default_rng(seed)
    B = np.array([model.fit(X[i], y[i]).coef_ for i in (rng.integers(0, len(y), len(y)) for _ in range(rounds))])
    coef = model.fit(X, y).coef_
    p = lambda b: float((np.exp(b) - 1) * 100)
    out = [
        {
            "key": f,
            "name": NAMES.get(f, f),
            "effect": p(coef[i]),
            "lo": p(np.quantile(B[:, i], 0.025)),
            "hi": p(np.quantile(B[:, i], 0.975)),
        }
        for i, f in enumerate(features)
    ]
    pred = cross_val_predict(model, X, y, cv=KFold(10, shuffle=True, random_state=seed))
    return {
        "r2": float(np.mean(r2)),
        "features": sorted(out, key=lambda r: -abs(r["effect"])),
        "n": int(len(y)),
    }, np.exp(y - pred)


def station_profiles(trips, n_stations, min_trips=400):
    """Hourly rhythm of each station: departures and arrivals, workdays and weekends, each as shares."""
    we = (trips["dow"].to_numpy() >= 5).astype("int64")
    h = trips["hour"].to_numpy("int64")
    dep = np.bincount(trips["o"].to_numpy("int64") * 48 + we * 24 + h, minlength=n_stations * 48).reshape(
        n_stations, 2, 24
    )
    arr_t = trips["t"].to_numpy("int64") + trips["dur"].to_numpy("int64")
    ah, aw = (arr_t % 86400) // 3600, (((arr_t // 86400) + 3) % 7 >= 5).astype("int64")
    arr = np.bincount(trips["d"].to_numpy("int64") * 48 + aw * 24 + ah, minlength=n_stations * 48).reshape(
        n_stations, 2, 24
    )
    n = dep.sum((1, 2))
    ok = n >= min_trips
    f = np.concatenate(
        [
            dep[:, 0] / np.maximum(1, dep[:, 0].sum(1))[:, None],
            arr[:, 0] / np.maximum(1, arr[:, 0].sum(1))[:, None],
            0.6 * dep[:, 1] / np.maximum(1, dep[:, 1].sum(1))[:, None],
        ],
        axis=1,
    )
    return f, ok, dep, arr


def station_types(trips, n_stations, k=5, seed=0, min_trips=400):
    """Stations sorted by their hours alone, into k groups."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    f, ok, dep, arr = station_profiles(trips, n_stations, min_trips)
    X = np.sqrt(f[ok])
    scores = {
        j: float(silhouette_score(X, KMeans(j, n_init=10, random_state=seed).fit_predict(X)))
        for j in range(2, 8)
        if ok.sum() > j + 5
    }
    lab = np.full(n_stations, -1)
    lab[ok] = KMeans(k, n_init=30, random_state=seed).fit_predict(X)
    groups = []
    for g in range(k):
        m = lab == g
        a, b = dep[m].sum(0), arr[m].sum(0)
        s = lambda v: v / max(1, v.sum()) * 100
        am_in, am_out = s(b[0])[6:10].sum(), s(a[0])[6:10].sum()
        groups.append(
            {
                "id": g,
                "stations": int(m.sum()),
                "dep": np.round(s(a[0]), 3).tolist(),
                "arr": np.round(s(b[0]), 3).tolist(),
                "weekend": np.round(s(a[1]), 3).tolist(),
                "am_pull": float(am_in - am_out),
                "weekend_share": float(a[1].sum() / a.sum() * 100),
                "late_share": float(s(a[0] + a[1])[21:].sum() + s(a[0] + a[1])[:5].sum()),
            }
        )
    return lab, groups, scores


def halves_agree(trips, n_stations, min_trips=400, seeds=3):
    """Do two halves of the weeks sort the stations the same way, into 2 to 6 groups?

    The adjusted Rand index: 1 means exactly the same groups, 0 no better than chance.
    """
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score

    ok = station_profiles(trips, n_stations, min_trips)[1]
    odd = (trips["t"].to_numpy("int64") // (7 * 86400)) % 2 == 1
    half = [np.sqrt(station_profiles(trips[q], n_stations, 1)[0][ok]) for q in (odd, ~odd)]
    sort = lambda X, k: [KMeans(k, n_init=20, random_state=s).fit_predict(X) for s in range(seeds)]
    return {
        k: float(np.mean([adjusted_rand_score(a, b) for a in sort(half[0], k) for b in sort(half[1], k)]))
        for k in range(2, 7)
    }
