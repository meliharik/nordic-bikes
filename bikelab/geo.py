"""Small geometry helpers. Distances are in metres."""

import numpy as np

R = 6371000.0


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = (np.radians(np.asarray(v, float)) for v in (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def distance_matrix(lat, lon):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    return haversine(lat[:, None], lon[:, None], lat[None, :], lon[None, :])


def to_xy(lat, lon, lat0, lon0):
    """Flat metres around a reference point. Good enough inside one city."""
    k = np.cos(np.radians(lat0))
    return (np.asarray(lon) - lon0) * k * 111320.0, (np.asarray(lat) - lat0) * 110574.0


def sun_elevation(t_utc, lat, lon):
    """Height of the sun in degrees for unix seconds in UTC."""
    t = np.asarray(t_utc, float)
    d = t / 86400.0 - 10957.5
    g = np.radians((357.529 + 0.98560028 * d) % 360)
    q = (280.459 + 0.98564736 * d) % 360
    ell = np.radians(q + 1.915 * np.sin(g) + 0.020 * np.sin(2 * g))
    e = np.radians(23.439 - 0.00000036 * d)
    ra = np.arctan2(np.cos(e) * np.sin(ell), np.cos(ell))
    dec = np.arcsin(np.sin(e) * np.sin(ell))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = np.radians((gmst * 15 + lon) % 360) - ra
    la = np.radians(lat)
    return np.degrees(np.arcsin(np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha)))
