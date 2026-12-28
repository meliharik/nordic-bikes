"""Hourly demand at every station, forecast with no graph, one graph and two graphs.

The two graph model follows the idea of Behroozi and Shabanpour (npj Sustainable Mobility and Transport,
2026): one graph links stations, a second graph links the routes between them and carries what a rider
meets on the way. The code is a compact version written from scratch, not a copy of their network. Past
hours enter as features instead of through a recurrent layer, which keeps it trainable on a laptop.

Every model gets the same inputs, the same starting point (the usual level of the station at that hour,
updated every night) and the same loss. A gap between two rows of the results table is therefore the
value of the one thing that differs.
"""

import numpy as np
import torch
from scipy.sparse import csr_matrix
from torch import nn

from .util import day_number
from .geo import distance_matrix

HORIZONS = (1, 3, 6, 24)
SEASON = {  # first day, last day, test days at the end, validation days before them
    "oslo": ("2025-03-01", "2026-10-31", 35, 28),
    "bergen": ("2025-03-01", "2026-10-25", 35, 28),
    "trondheim": ("2025-03-20", "2026-10-31", 35, 28),
    "helsinki": ("2024-04-01", "2025-10-31", 35, 28),
    "tartu": ("2019-07-01", "2019-07-31", 7, 4),
}
STATIC = [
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
    "homes",
    "water_m",
    "near",
    "elev",
    "center",
]
INFRA = ["bike", "stress", "main"]
N_INPUT = 21


class Panel:
    """Hourly departures and arrivals, with everything the models may look at."""

    def __init__(self, key, trips, stations, weather, routes, feats, n_routes=600, season=None):
        self.key = key
        a, b, test, val = season or SEASON[key]
        d0, d1 = day_number(a), day_number(b)
        self.d0, self.days = d0, d1 - d0 + 1
        x = trips[(trips["day"] >= d0) & (trips["day"] <= d1)]
        H = self.days * 24
        self.val_from, self.test_from = (self.days - test - val) * 24, (self.days - test) * 24
        n0 = len(stations)
        hr = (x["t"].to_numpy("int64") - d0 * 86400) // 3600
        at = (x["t"].to_numpy("int64") + x["dur"].to_numpy("int64") - d0 * 86400) // 3600
        o, d = x["o"].to_numpy("int64"), x["d"].to_numpy("int64")
        tr = hr < self.val_from
        dep = np.bincount(o[tr], minlength=n0)
        late = np.bincount(o[hr >= self.test_from], minlength=n0)
        keep = np.flatnonzero((dep >= 0.1 * np.median(dep[dep > 0])) & (dep >= 30) & (late > 0))
        self.sid, self.N = keep, len(keep)
        new = np.full(n0, -1)
        new[keep] = np.arange(self.N)
        m = new[o] >= 0
        self.Y = np.bincount(hr[m] * self.N + new[o[m]], minlength=H * self.N).reshape(H, self.N).astype("float32")
        m = (new[d] >= 0) & (at < H)
        self.A = np.bincount(at[m] * self.N + new[d[m]], minlength=H * self.N).reshape(H, self.N).astype("float32")

        self.dow = (np.arange(H) // 24 + d0 + 3) % 7
        self.hour = np.arange(H) % 24
        by_hour = self.Y[: self.val_from].sum(1).reshape(-1, 24).sum(0)
        self.open_hour = by_hour > 0.004 * by_hour.sum()
        by_day = self.Y.sum(1).reshape(-1, 24).sum(1)
        self.open_day = by_day > 0.08 * np.median(by_day[by_day > 0])
        self.open = self.open_hour[self.hour] & self.open_day[np.arange(H) // 24]
        c = np.cumsum(np.vstack([np.zeros((1, self.N)), (self.Y + self.A).reshape(self.days, 24, self.N).sum(1)]), 0)
        D = np.arange(self.days)
        self.alive = (c[np.maximum(0, D - 1)] - c[np.maximum(0, D - 11)]) > 0  # used in the ten days before yesterday
        if self.days < 40:
            self.alive[:] = True

        w = weather.set_index("t").reindex(np.arange(H) * 3600 + d0 * 86400)
        g = lambda k, mm, s: np.nan_to_num((w[k].to_numpy(float) - mm) / s)
        h = self.hour / 24 * 2 * np.pi
        season = ((np.arange(H) // 24 + d0) % 365.25) / 365.25 * 2 * np.pi
        self.G = np.column_stack(
            [
                np.sin(h),
                np.cos(h),
                np.sin(2 * h),
                np.cos(2 * h),
                self.dow >= 5,
                self.dow == 4,
                g("holiday", 0, 1),
                g("temp", 12, 8),
                np.minimum(g("rain", 0, 1), 4),
                g("rain", 0, 1) > 0.05,
                g("wind", 12, 8),
                g("dark", 0, 1),
                g("cloud", 50, 40),
                np.minimum(g("snow_depth", 0, 0.1), 3),
                np.cos(season),
            ]
        ).astype("float32")
        s = np.log1p(np.maximum(0, feats.iloc[keep][STATIC].to_numpy(float)))
        self.S = np.nan_to_num((s - s.mean(0)) / np.maximum(s.std(0), 1e-6)).clip(-3, 3).astype("float32")

        # graph one: who trades bikes with whom, who is close, whose demand moves together
        T = np.bincount(o[tr] * n0 + d[tr], minlength=n0 * n0).reshape(n0, n0)[np.ix_(keep, keep)].astype("float32")
        U = T * (1 - np.eye(self.N))
        M = routes["metres"][np.ix_(keep, keep)]
        self.T = T
        self.near = _top(np.exp(-M / 700) * (1 - np.eye(self.N)), 6)
        self.out_to, self.in_from = _top(U, 10), _top(U.T, 10)
        self.alike = _top(
            _together(
                self.Y[: self.val_from],
                self.open[: self.val_from],
                self.dow[: self.val_from],
                self.hour[: self.val_from],
            ),
            6,
        )

        # graph two: the busiest routes and what they are like
        order = np.argsort(-U.ravel())[: min(n_routes, int((U > 0).sum()))]
        self.ro, self.rd = np.unravel_index(order, U.shape)
        f = U[self.ro, self.rd]
        crow = distance_matrix(stations["lat"].iloc[keep], stations["lon"].iloc[keep])[self.ro, self.rd]
        pick = lambda k: routes[k][np.ix_(keep, keep)][self.ro, self.rd]
        self.route_names = ["metres", "detour", "flow", "up", "down"] + INFRA
        self.route_raw = np.column_stack(
            [
                pick("metres"),
                pick("metres") / np.maximum(crow, 100),
                f,
                pick("up"),
                pick("down"),
                pick("bike"),
                pick("stress"),
                pick("main"),
            ]
        )
        R = np.column_stack(
            [
                np.log(pick("metres") + 100),
                self.route_raw[:, 1],
                np.log1p(f),
                pick("up") / 10,
                pick("down") / 10,
                pick("bike"),
                pick("stress"),
                pick("main"),
            ]
        )
        self.R = ((R - R.mean(0)) / np.maximum(R.std(0), 1e-6)).clip(-4, 4).astype("float32")
        self.flow, self.coverage = f, float(f.sum() / U.sum())
        self.route_near = None

    def link_routes(self, streets, trees, node, k=8):
        """Two routes are neighbours when their cheapest paths share street metres."""
        from .streets import _edge_lookup, path_nodes

        edge = _edge_lookup(streets)
        I, J, V = [], [], []
        for r, (a, b) in enumerate(zip(self.sid[self.ro], self.sid[self.rd])):
            p = np.array(path_nodes(trees[a], node[b]))
            if len(p) > 1:
                e, _ = edge(p[:-1], p[1:])
                I += [r] * len(e)
                J += e.tolist()
                V += np.sqrt(streets.length[e]).tolist()
        B = csr_matrix((V, (I, J)), (len(self.ro), len(streets.length)))
        S = np.asarray((B @ B.T).todense())
        d = np.sqrt(np.maximum(np.diag(S), 1e-6))
        S = S / d[:, None] / d[None]
        np.fill_diagonal(S, 0)
        self.route_near = _top(S.astype("float32"), k)
        return self


def _top(W, k):
    """Keep the k strongest neighbours of every node, as index and weight lists."""
    k = min(k, W.shape[1] - 1)
    i = np.argpartition(-W, k, axis=1)[:, :k]
    v = np.maximum(np.take_along_axis(W, i, 1), 0)
    return i.astype("int64"), (v / np.maximum(v.sum(1, keepdims=True), 1e-9)).astype("float32")


def _together(Y, is_open, dow, hour):
    """Correlation of what is left after the usual week is removed, in blocks of three open hours."""
    slot = np.where(dow >= 5, 24, 0) + hour
    Z = Y[is_open].copy()
    s = slot[is_open]
    for k in np.unique(s):
        Z[s == k] -= Z[s == k].mean(0)
    n = len(Z) // 3 * 3
    Z = Z[:n].reshape(-1, 3, Z.shape[1]).sum(1)
    C = np.corrcoef(Z.T)
    C = np.nan_to_num(C)
    np.fill_diagonal(C, 0)
    return C


def usual_level(P, first=0, half_life=21.0, prior=None, a=3.0, b=1.0):
    """What a station usually does at this hour, learned from finished days only and refreshed every night.

    The level for a day uses data up to the end of the day before yesterday, so it is known 24 hours ahead.
    Stations share strength: workdays and weekends get one hourly shape each, and the city as a whole sets
    how Mondays differ from Fridays.
    """
    N, k = P.N, 0.5 ** (1 / half_life)
    tot, w = np.zeros((48, N)), np.zeros(48)
    city7, w7 = np.zeros((7, 24)), np.zeros(7)
    mu = np.zeros_like(P.Y)
    p48 = np.ones(48) if prior is None else prior
    Y = P.Y.reshape(P.days, 24, N)
    for D in range(P.days):
        L = D - 2
        if L >= first and P.open_day[L]:
            q = 24 * int(P.dow[L * 24] >= 5) + np.arange(24)
            tot *= k
            w *= k
            city7 *= k
            w7 *= k
            tot[q] += Y[L]
            w[q] += 1
            city7[P.dow[L * 24]] += Y[L].mean(1)
            w7[P.dow[L * 24]] += 1
        live = np.tile(P.open_hour, 2)
        n = w[live].sum()
        city = (tot[live].sum() / N + 0.5) / (n + 1)
        rate = (tot[live].sum(0) + 8 * city) / (n + 8)
        shape = (tot.mean(1) / city + b * p48) / (w + b)
        d = P.dow[D * 24]
        q = 24 * int(d >= 5) + np.arange(24)
        table = (tot[q] + a * rate[None] * shape[q][:, None]) / (w[q][:, None] + a)
        group = np.arange(5) if d < 5 else np.arange(5, 7)
        if w7[d] > 0.3 and w7[group].sum() > 1:
            tilt = (city7[d].sum() + city * 10) / (w7[d] * city7[group].sum() / w7[group].sum() + city * 10)
            table = table * tilt
        mu[D * 24 : D * 24 + 24] = table
    return mu.astype("float32"), shape


class Batches:
    """Turns a panel into model inputs. Nothing after the forecast is made ever enters."""

    def __init__(self, P, first_day=0, prior=None):
        self.P, self.first = P, first_day * 24
        self.mu, self.shape48 = usual_level(P, first_day, prior=prior)
        self.logY, self.logA, self.logmu = np.log1p(P.Y), np.log1p(P.A), np.log(self.mu + 0.02)
        Y = np.where(P.open[:, None], P.Y, 0)
        Y[: self.first] = 0
        E = np.where(P.open[:, None], self.mu, 0)
        E[: self.first] = 0
        c = np.cumsum(np.vstack([np.zeros((1, P.N)), Y]), 0)
        e = np.cumsum(np.vstack([np.zeros((1, P.N)), E]), 0)
        H = len(P.Y)
        t = np.arange(H) + 1
        self.lag = np.zeros((H, P.N, 6), "float32")
        for j, k in enumerate((3, 24, 168)):
            s = np.maximum(t - k, self.first)
            s = np.minimum(s, t)
            self.lag[:, :, j] = np.log((c[t].sum(1) - c[s].sum(1) + 3) / (e[t].sum(1) - e[s].sum(1) + 3))[:, None]
            self.lag[:, :, 3 + j] = np.log((c[t] - c[s] + 1.5) / (e[t] - e[s] + 1.5))

    def samples(self, lo, hi):
        """All pairs of (now, horizon) whose target hour is open and falls inside the window."""
        P = self.P
        out = []
        for j, h in enumerate(HORIZONS):
            tau = np.arange(max(lo, self.first + h + 6), hi)
            tau = tau[P.open[tau]]
            out.append(np.column_stack([tau - h, np.full(len(tau), j), tau]))
        return np.concatenate(out)

    def make(self, s):
        P = self.P
        t, j, tau = s[:, 0], s[:, 1], s[:, 2]
        back = lambda a, i: a[np.maximum(i, 0)] * (i >= self.first)[:, None]
        usual = np.log1p(self.mu[tau])
        week = np.where((tau - 168 >= self.first)[:, None], self.logY[np.maximum(tau - 168, 0)], usual)
        day = np.where((tau - 24 >= self.first)[:, None], self.logY[np.maximum(tau - 24, 0)], usual)
        level = self.logmu[tau].mean(1, keepdims=True)
        f = (
            [back(self.logY, t - k) for k in range(6)]
            + [back(self.logA, t - k) for k in range(3)]
            + [day, week, day - usual, week - usual, self.logmu[tau], self.logmu[tau] - level]
        )
        X = np.concatenate([np.stack(f, -1), self.lag[t]], -1).astype("float32")
        g = np.concatenate([P.G[tau], np.eye(len(HORIZONS), dtype="float32")[j]], 1)
        return X, g, self.logmu[tau].astype("float32"), P.Y[tau], P.alive[tau // 24].astype("float32")


class Mix(nn.Module):
    def __init__(self, i, o, h, drop=0.0):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(i, h), nn.GELU(), nn.Dropout(drop), nn.Linear(h, o))

    def forward(self, x):
        return self.f(x)


def pass_on(A, h):
    """Send node states along weighted edges. A holds one block of rows per relation, h is batch x node x state."""
    B, n, k = h.shape
    out = torch.sparse.mm(A, h.permute(1, 0, 2).reshape(n, B * k))
    return out.reshape(A.shape[0], B, k).permute(1, 0, 2)


def sparse(blocks, cols):
    """Stack neighbour lists (index, weight) into one sparse matrix."""
    I, J, V, top = [], [], [], 0
    for i, w in blocks:
        I.append(np.repeat(np.arange(len(i)), i.shape[1]) + top)
        J.append(i.ravel())
        V.append(w.ravel())
        top += len(i)
    I, J, V = np.concatenate(I), np.concatenate(J), np.concatenate(V)
    m = csr_matrix((V, (I, J)), (top, cols)).astype("float32")
    return torch.sparse_csr_tensor(
        torch.tensor(m.indptr.astype("int64")), torch.tensor(m.indices.astype("int64")), torch.tensor(m.data), m.shape
    )


RELATIONS = ("out", "in", "near", "alike")


class Forecaster(nn.Module):
    """One class for the whole comparison: no graph, one graph or two graphs."""

    def __init__(self, ng, ns, nr, graphs, k=48, q=24, drop=0.15):
        super().__init__()
        self.graphs = graphs
        self.enter = Mix(N_INPUT + ng + ns, k, 2 * k, drop)
        self.n1, self.n2, self.n3 = nn.LayerNorm(k), nn.LayerNorm(k), nn.LayerNorm(k)
        self.f1, self.f2 = Mix(k, k, k, drop), Mix(k, k, k, drop)
        if graphs >= 1:
            self.g1, self.g2 = nn.Linear(len(RELATIONS) * k, k), nn.Linear(len(RELATIONS) * k, k)
            for m in (self.g1, self.g2):
                nn.init.normal_(m.weight, std=0.01)
        if graphs >= 2:
            self.route_in = Mix(2 * k + nr + ng, q, 2 * q, drop)
            self.route_mix = nn.Linear(q, q)
            self.back = nn.Linear(2 * q, k)
            self.gate = nn.Linear(k + 2 * q, k)
            nn.init.normal_(self.back.weight, std=0.01)
        self.out = Mix(k, 1, k)
        nn.init.zeros_(self.out.f[-1].weight)
        nn.init.zeros_(self.out.f[-1].bias)

    def stations(self, h, z, mix, C):
        if self.graphs == 0:
            return h
        B, n, k = z.shape
        m = pass_on(C["stations"], z).reshape(B, len(RELATIONS), n, k).permute(0, 2, 1, 3).reshape(B, n, -1)
        return h + mix(m)

    def forward(self, X, g, base, C):
        B, N, _ = X.shape
        h = self.enter(torch.cat([X, g[:, None].expand(B, N, -1), C["S"][None].expand(B, N, -1)], -1))
        z = self.n1(h)
        h = self.stations(h + self.f1(z), z, getattr(self, "g1", None), C)
        if self.graphs >= 2:
            R = C["R"]
            r = self.route_in(
                torch.cat(
                    [h[:, C["ro"]], h[:, C["rd"]], R[None].expand(B, -1, -1), g[:, None].expand(B, len(R), -1)], -1
                )
            )
            r = r + nn.functional.gelu(self.route_mix(pass_on(C["route_near"], r)))
            m = pass_on(C["ends"], r).reshape(B, 2, N, -1).permute(0, 2, 1, 3).reshape(B, N, -1)
            h = h + torch.sigmoid(self.gate(torch.cat([h, m], -1))) * self.back(m)
        z = self.n2(h)
        h = self.stations(h + self.f2(z), z, getattr(self, "g2", None), C)
        return base + self.out(self.n3(h)).squeeze(-1)


def city_tensors(P, infra="real", seed=0):
    R = P.R.copy()
    c = [P.route_names.index(k) for k in INFRA]
    if infra == "none":
        R[:, c] = 0
    if infra == "shuffled":
        R[:, c] = R[np.random.default_rng(100 + seed).permutation(len(R))][:, c]
    N, K = P.N, len(P.ro)
    share = np.r_[P.flow / np.maximum(P.T.sum(1), 1)[P.ro], P.flow / np.maximum(P.T.sum(0), 1)[P.rd]].astype("float32")
    ends = csr_matrix((share, (np.r_[P.ro, P.rd + N], np.r_[np.arange(K), np.arange(K)])), (2 * N, K))
    t = torch.tensor
    csr = lambda m: torch.sparse_csr_tensor(
        t(m.indptr.astype("int64")), t(m.indices.astype("int64")), t(m.data), m.shape
    )
    return {
        "S": t(P.S),
        "R": t(R),
        "ro": t(P.ro),
        "rd": t(P.rd),
        "ends": csr(ends),
        "stations": sparse([P.out_to, P.in_from, P.near, P.alike], N),
        "route_near": sparse([P.route_near], K),
    }


def poisson(z, y, m):
    return ((torch.exp(z.clamp(max=6)) - y * z) * m).sum() / m.sum().clamp(min=1)


def predict(net, B, s, C, block=48):
    net.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(s), block):
            X, g, b, _, _ = B.make(s[i : i + block])
            out.append(torch.exp(net(torch.tensor(X), torch.tensor(g), torch.tensor(b), C).clamp(max=6)).numpy())
    return np.concatenate(out)


def fit(
    cities,
    graphs,
    infra="real",
    seed=0,
    steps=1500,
    batch=32,
    lr=1.5e-3,
    check=100,
    patience=5,
    start=None,
    log=None,
    tensors=None,
):
    """Train on one city, or on several in turn. `cities` is a list of (batches, train window, validation window)."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    P = cities[0][0].P
    net = Forecaster(P.G.shape[1] + len(HORIZONS), len(STATIC), len(P.route_names), graphs)
    if start is not None:
        net.load_state_dict(start)
    Cs = tensors or [city_tensors(b.P, infra, seed) for b, _, _ in cities]
    tr = [b.samples(*w) for b, w, _ in cities]
    va = [b.samples(*w) for b, _, w in cities]
    va = [v[:: max(1, len(v) // 500)] for v in va]
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=0.03)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps, pct_start=0.1)

    def score():
        v = 0.0
        for q, (B2, _, _) in enumerate(cities):
            p = predict(net, B2, va[q], Cs[q])
            _, _, _, y2, m2 = B2.make(va[q])
            v += float(((p - y2 * np.log(p + 1e-9)) * m2).sum() / m2.sum() / max((y2 * m2).sum() / m2.sum(), 1e-6))
        return v

    best, bad = score(), 0
    state = {k: p.detach().clone() for k, p in net.state_dict().items()}
    if log:
        log(f"    start {best:.4f}")
    for it in range(steps):
        net.train()
        c = it % len(cities)
        B = cities[c][0]
        X, g, b, y, m = B.make(tr[c][rng.integers(0, len(tr[c]), batch)])
        loss = poisson(net(torch.tensor(X), torch.tensor(g), torch.tensor(b), Cs[c]), torch.tensor(y), torch.tensor(m))
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        sch.step()
        if (it + 1) % check == 0:
            v = score()
            if log:
                log(f"    step {it + 1} {v:.4f}")
            if v < best - 1e-5:
                best, bad = v, 0
                state = {k: p.detach().clone() for k, p in net.state_dict().items()}
            else:
                bad += 1
                if bad >= patience:
                    break
    net.load_state_dict(state)
    return net, Cs


def deviance(p, y):
    p = np.maximum(p, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / p), 0) - (y - p))


def errors(p, y, m, s):
    """Typical miss, share of the swing explained, and how far off the whole city is. Closed stations are left out."""
    m = m > 0

    def f(a, b, k):
        mean = b[k].mean()
        sse = ((a - b)[k] ** 2).sum()
        sst = ((b[k] - mean) ** 2).sum()
        A, Bc = (a * k).sum(1), (b * k).sum(1)
        return {
            "rmse": float(np.sqrt(sse / k.sum())),
            "mae": float(np.abs(a - b)[k].mean()),
            "r2": float(1 - sse / sst),
            "deviance": float(deviance(a, b)[k].mean()),
            "city_miss": float(np.abs(A - Bc).sum() / Bc.sum() * 100),
        }

    out = f(p, y, m)
    out["by_horizon"] = {str(h): f(p[s[:, 1] == j], y[s[:, 1] == j], m[s[:, 1] == j]) for j, h in enumerate(HORIZONS)}
    return out


def ceiling(y, m):
    """Best possible share explained if trips arrive independently: the rest is the luck of single riders."""
    v = y[m > 0]
    return float(1 - v.mean() / v.var())


def boosted(B, tr, va, te, seed=0, rows=700_000):
    """LightGBM on exactly the same inputs, the strongest baseline without a graph."""
    import lightgbm as lgb

    P = B.P
    rng = np.random.default_rng(seed)

    def table(s, cap=None):
        if cap and len(s) * P.N > cap:
            s = s[rng.choice(len(s), int(np.ceil(cap / P.N)), replace=False)]
        X, g, b, y, m = B.make(s)
        n = len(s)
        return (
            np.concatenate([X.reshape(n * P.N, -1), np.repeat(g, P.N, 0), np.tile(P.S, (n, 1))], 1),
            y.ravel(),
            b.ravel(),
            m.ravel() > 0,
        )

    X, y, b, m = table(tr, rows)
    XV, yv, bv, mv = table(va, 200_000)
    q = {
        "objective": "poisson",
        "learning_rate": 0.08,
        "num_leaves": 31,
        "min_data_in_leaf": 400,
        "feature_fraction": 0.6,
        "bagging_fraction": 0.7,
        "bagging_freq": 1,
        "lambda_l2": 5,
        "num_threads": torch.get_num_threads(),
        "verbose": -1,
        "seed": seed,
    }
    t = lgb.train(
        q,
        lgb.Dataset(X[m], y[m], init_score=b[m]),
        400,
        valid_sets=[lgb.Dataset(XV[mv], yv[mv], init_score=bv[mv])],
        callbacks=[lgb.early_stopping(25, verbose=False)],
    )
    out = []
    for i in range(0, len(te), 300):
        Z, _, b, _ = table(te[i : i + 300])
        out.append(np.exp(t.predict(Z, raw_score=True) + b).reshape(-1, P.N))
    return np.concatenate(out), t.best_iteration
