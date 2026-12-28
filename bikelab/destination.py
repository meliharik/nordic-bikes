"""Where is this bike going? Predict the end station the moment a bike is unlocked.

Everything is learned on older trips and scored on newer ones the models never saw. The ladder of
baselines matters more than the final model: each step shows what one more piece of knowledge is worth.

    python -m bikelab.destination trondheim --data data --context context --out results
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from . import trips as T
from .context import hourly_weather
from .geo import distance_matrix
from .util import clean_json, day_number

CUTS = np.array([5, 9, 14, 18, 22])
SLOT_NAMES = ["night", "morning", "midday", "afternoon", "evening"]
PERIODS = {
    "oslo": ("2025-03-01", "2026-09-01", "2026-10-31"),
    "bergen": ("2025-03-01", "2026-09-01", "2026-10-25"),
    "trondheim": ("2025-03-20", "2026-09-01", "2026-10-31"),
    "helsinki": ("2024-04-01", "2025-09-01", "2025-10-31"),
    "tartu": ("2019-07-01", "2019-07-25", "2019-07-31"),
}


def slot_of(hour, dow):
    part = np.digitize(hour, CUTS) % 5
    return (part + 5 * (np.asarray(dow) >= 5)).astype("int64")


class Habits:
    """Smoothed counts of where trips from each station end, overall and by moment of the week.

    Old trips fade with a half life, so the tables follow new stations and new semesters.
    """

    def __init__(self, n, half_life):
        self.n, self.keep = n, 0.5 ** (1 / half_life)
        self.od, self.ods = np.zeros((n, n)), np.zeros((10, n, n), "float32")

    def add_day(self, o, d, s):
        self.od *= self.keep
        self.ods *= self.keep
        np.add.at(self.od, (o, d), 1)
        np.add.at(self.ods, (s, o, d), 1)

    def rows(self, o, s):
        pop = self.od.sum(0) + 0.05
        pop /= pop.sum()
        a = self.od[o]
        p_od = (a + 12 * pop) / (a.sum(1, keepdims=True) + 12)
        b = self.ods[s, o]
        p_slot = (b + 25 * p_od) / (b.sum(1, keepdims=True) + 25)
        return pop, p_od, p_slot


def context(x, weather):
    """Season, day of week and weather at the hour of departure."""
    w = weather.set_index("t").reindex((x["t"].to_numpy("int64") // 3600) * 3600)
    f = lambda c, m, s: np.nan_to_num((w[c].to_numpy(float) - m) / s)
    a = x["day"].to_numpy() % 365.25 / 365.25 * 2 * np.pi
    return np.column_stack(
        [
            f("temp", 12, 8),
            np.minimum(f("rain", 0, 1), 4),
            f("wind", 12, 8),
            f("dark", 0, 1),
            f("holiday", 0, 1),
            np.sin(a),
            np.cos(a),
            np.eye(7)[x["dow"].to_numpy("int64")],
        ]
    ).astype("float32")


class Net(nn.Module):
    """Corrects the habit tables for the exact hour, the season and the weather."""

    def __init__(self, n, ctx, k):
        super().__init__()
        self.o, self.d, self.hour = nn.Embedding(n, k), nn.Embedding(n, k), nn.Embedding(48, 12)
        self.mix = nn.Sequential(
            nn.Dropout(0.2), nn.Linear(k + 12 + ctx, 96), nn.GELU(), nn.Dropout(0.2), nn.Linear(96, k)
        )
        self.bias = nn.Parameter(torch.zeros(n))
        self.w = nn.Parameter(torch.tensor([0.55, 0.3, 0.15]))
        nn.init.normal_(self.d.weight, std=0.02)

    def forward(self, o, h, c, F):
        z = self.mix(torch.cat([self.o(o), self.hour(h), c], 1))
        return z @ self.d.weight.T + self.bias + torch.einsum("k,bkn->bn", self.w, F)


def tally(p, d, D):
    pt = p[np.arange(len(d)), d]
    rank = (p > pt[:, None]).sum(1) + ((p == pt[:, None]).sum(1) - 1) / 2
    return rank, D[p.argmax(1), d], np.maximum(pt, 1e-9)


def summary(parts):
    r, m, p = (np.concatenate([q[i] for q in parts]) for i in range(3))
    return {
        "top1": float((r < 1).mean()),
        "top3": float((r < 3).mean()),
        "top5": float((r < 5).mean()),
        "near": float((m <= 500).mean()),
        "choices": float(np.exp(-np.log(p).mean())),
    }, r


def run(trips, stations, weather, key, rows_train=500_000, seed=0, log=print):
    n = len(stations)
    a, b, c = (day_number(s) for s in PERIODS[key])
    warm = a - (0 if key == "tartu" else 45)
    x = trips[(trips["day"] >= warm) & (trips["day"] <= c)]
    day = x["day"].to_numpy("int64")
    O, E = x["o"].to_numpy("int64"), x["d"].to_numpy("int64")
    S = slot_of(x["hour"].to_numpy(), x["dow"].to_numpy())
    val0 = b - (3 if key == "tartu" else 21)
    D = distance_matrix(stations["lat"], stations["lon"])
    is_test = day >= b
    seen = np.zeros(n, bool)
    seen[O[is_test]] = seen[E[is_test]] = True
    k = int(seen.sum())

    rng = np.random.default_rng(seed)
    warm_model = a + (5 if key == "tartu" else 30)
    pool = np.flatnonzero((day >= warm_model) & (day < val0))
    cap = int(min(rows_train, 0.9e9 / (n * 3 * 2)))
    pick = np.sort(rng.choice(pool, min(cap, len(pool)), replace=False))
    chosen = np.zeros(len(x), bool)
    chosen[pick] = True
    feats = np.zeros((len(pick), 3, n), "float16")
    where = np.full(len(x), -1)
    where[pick] = np.arange(len(pick))
    vt = np.flatnonzero(day >= val0)
    vt = vt if len(vt) * n * 6 < 1.0e9 else vt[:: int(np.ceil(len(vt) * n * 6 / 1.0e9))]
    vfeat = np.zeros((len(vt), 3, n), "float16")
    vwhere = np.full(len(x), -1)
    vwhere[vt] = np.arange(len(vt))

    slow, fast = Habits(n, 90), Habits(n, 21)
    frozen = None
    edges = np.searchsorted(day, np.arange(warm, c + 2))
    res = {
        m: [] for m in ("most popular station", "habit of the origin", "habit at this moment", "habit, updated nightly")
    }
    for i, dd in enumerate(range(warm, c + 1)):
        lo, hi = edges[i], edges[i + 1]
        if hi > lo:
            if dd == b:
                frozen = Habits(n, 90)
                frozen.od, frozen.ods = slow.od.copy(), slow.ods.copy()
            idx = np.arange(lo, hi)
            m = idx[(chosen[lo:hi]) | (vwhere[lo:hi] >= 0)]
            if len(m) and dd > warm:
                _, p_od, p_slow = slow.rows(O[m], S[m])
                _, _, p_fast = fast.rows(O[m], S[m])
                L = np.log(np.stack([p_slow, p_fast, p_od], 1) + 1e-7).astype("float16")
                t = where[m] >= 0
                feats[where[m[t]]] = L[t]
                v = vwhere[m] >= 0
                vfeat[vwhere[m[v]]] = L[v]
            if dd >= b:
                q = idx
                pop, p_od, p_slot = frozen.rows(O[q], S[q])
                res["most popular station"].append(tally(np.repeat(pop[None], len(q), 0), E[q], D))
                res["habit of the origin"].append(tally(p_od, E[q], D))
                res["habit at this moment"].append(tally(p_slot, E[q], D))
                res["habit, updated nightly"].append(tally(slow.rows(O[q], S[q])[2], E[q], D))
            slow.add_day(O[lo:hi], E[lo:hi], S[lo:hi])
            fast.add_day(O[lo:hi], E[lo:hi], S[lo:hi])
    out = {
        "random guess": {
            "top1": 1 / k,
            "top3": 3 / k,
            "top5": 5 / k,
            "near": float((D[np.ix_(seen, seen)] <= 500).mean()),
            "choices": float(k),
        }
    }
    for m, p in res.items():
        out[m], _ = summary(p)

    need = np.union1d(pick, vt)  # weather and season only for the rides the network looks at
    part = context(x.iloc[need], weather)
    ctx = np.zeros((len(x), part.shape[1]), "float32")
    ctx[need] = part
    H = torch.tensor(x["hour"].to_numpy("int64") + 24 * (x["dow"].to_numpy() >= 5))
    To, Td, Tc = torch.from_numpy(O), torch.from_numpy(E), torch.from_numpy(ctx)
    torch.manual_seed(seed)
    net = Net(n, ctx.shape[1], 24 if len(pick) < 200_000 else 40)
    decay = [p for q, p in net.named_parameters() if q not in ("w", "bias")]
    opt = torch.optim.AdamW(
        [{"params": decay, "weight_decay": 0.02}, {"params": [net.w, net.bias], "weight_decay": 0.0}], lr=2e-3
    )
    val = np.flatnonzero(day[vt] < b)
    tst = np.flatnonzero(day[vt] >= b)
    F, VF = torch.from_numpy(feats), torch.from_numpy(vfeat)
    best, state, bad = np.inf, None, 0
    for ep in range(12):
        net.train()
        for i in torch.randperm(len(pick)).split(1024):
            r = torch.as_tensor(pick)[i]
            loss = nn.functional.cross_entropy(net(To[r], H[r], Tc[r], F[i].float()), Td[r])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            v, w = 0.0, 0
            for i in np.array_split(val, max(1, len(val) // 4096)):
                r = torch.as_tensor(vt[i])
                v += nn.functional.cross_entropy(net(To[r], H[r], Tc[r], VF[i].float()), Td[r], reduction="sum").item()
                w += len(i)
        v /= w
        log(f"  epoch {ep + 1} validation {v:.4f}")
        if v < best - 1e-4:
            best, state, bad = v, {q: p.detach().clone() for q, p in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad == 2:
                break
    net.load_state_dict(state)
    net.eval()

    def blend(i, a):
        """The network and the nightly table vote together. The weight is chosen on the validation weeks."""
        r = torch.as_tensor(vt[i])
        f = VF[i].float()
        return torch.softmax(a * torch.log_softmax(net(To[r], H[r], Tc[r], f), 1) + (1 - a) * f[:, 0], 1).numpy()

    with torch.no_grad():
        look = val[:: max(1, len(val) // 40000)]
        trust = max(
            (0.0, 0.25, 0.5, 0.75, 1.0),
            key=lambda a: np.mean(
                [
                    (tally(blend(i, a), E[vt[i]], D)[0] < 5).mean()
                    for i in np.array_split(look, max(1, len(look) // 4096))
                ]
            ),
        )
    parts, P, C = [], np.zeros((10, n, n), "float32"), np.zeros((10, n), "float32")
    with torch.no_grad():
        for i in np.array_split(tst, max(1, len(tst) // 4096)):
            p = blend(i, trust)
            parts.append(tally(p, E[vt[i]], D))
            np.add.at(P, (S[vt[i]], O[vt[i]]), p)
            np.add.at(C, (S[vt[i]], O[vt[i]]), 1)
    out["habit and network"], rank = summary(parts)
    te = x.iloc[vt[tst]]
    hr, we = te["hour"].to_numpy(), te["dow"].to_numpy() >= 5
    acc = lambda m: [
        [int(h), float((rank[(hr == h) & m] < 1).mean() * 100), float((rank[(hr == h) & m] < 5).mean() * 100)]
        for h in range(24)
        if ((hr == h) & m).sum() > 200
    ]
    st = (
        pd.DataFrame({"o": te["o"].to_numpy(), "a": rank < 1, "b": rank < 5})
        .groupby("o")
        .agg(n=("a", "size"), top1=("a", "mean"), top5=("b", "mean"))
    )
    st = st[st["n"] >= (60 if key == "tartu" else 150)].sort_values("top5", ascending=False)
    row = lambda i, r: {
        "name": stations["name"].iloc[i],
        "sid": int(i),
        "trips": int(r["n"]),
        "top1": float(r["top1"] * 100),
        "top5": float(r["top5"] * 100),
    }
    A = np.zeros((10, n, n), "float32")
    np.add.at(A, (S[is_test], O[is_test], E[is_test]), 1)
    demo = {}
    for s in range(10):
        for i in range(n):
            if C[s, i] >= 12:
                q = P[s, i] / C[s, i]
                t = np.argsort(-q)[:6]
                demo.setdefault(str(i), {})[str(s)] = [int(A[s, i].sum())] + [
                    [int(j), round(float(q[j]) * 100, 1), round(float(A[s, i, j] / A[s, i].sum()) * 100, 1)] for j in t
                ]
    return {
        "trained_on": int((day < b).sum()),
        "tested_on": int(is_test.sum()),
        "network_rows": int(len(pick)),
        "trust_in_network": trust,
        "stations": k,
        "period": list(PERIODS[key]),
        "models": out,
        "by_hour": {"workday": acc(~we), "weekend": acc(we)},
        "easiest": [row(i, r) for i, r in st.head(8).iterrows()],
        "hardest": [row(i, r) for i, r in st.tail(8).iterrows()],
    }, demo


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a.add_argument("--out", default="results")
    a = a.parse_args()
    for c in a.city:
        first, _, last = PERIODS[c]
        rides, st = T.load(Path(a.data) / c, pd.Timestamp(first) - pd.Timedelta(days=60), last)
        res, demo = run(rides, st, hourly_weather(a.context, c), c)
        (Path(a.out) / f"dest_{c}.json").write_text(json.dumps(clean_json(res), ensure_ascii=False))
        (Path(a.out) / f"demo_{c}.json").write_text(json.dumps(demo))
