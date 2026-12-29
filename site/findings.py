"""Write FINDINGS.md: the words of a page, followed by the numbers behind its charts.

python site/findings.py --page norway --docs ../norway-bike-analysis/docs --results results --out FINDINGS.md
"""

import argparse
import json
import math
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

CITIES = {
    "norway": ["oslo", "bergen", "trondheim"],
    "helsinki": ["helsinki"],
    "tartu": ["tartu"],
    "hub": ["oslo", "bergen", "trondheim", "helsinki", "tartu"],
}
NAMES = {"oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim", "helsinki": "Helsinki", "tartu": "Tartu"}
SITES = {
    "hub": "https://meliharik.github.io/nordic-bikes/",
    "norway": "https://meliharik.github.io/norway-bike-analysis/",
    "helsinki": "https://meliharik.github.io/helsinki-bike-analysis/",
    "tartu": "https://meliharik.github.io/tartu-bike-analysis/",
}


def inline(node):
    """Text of an element with its links kept."""
    out = ""
    for k in node.children:
        if isinstance(k, NavigableString):
            out += str(k)
        elif k.name == "a":
            out += f"[{inline(k).strip()}]({k.get('href')})"
        elif k.name == "strong":
            out += f"**{inline(k).strip()}**"
        elif k.name not in ("svg", "canvas", "input", "output", "button"):
            out += inline(k)
    return " ".join(out.split())


def table(rows, head=None):
    head = head or [""] * len(rows[0])
    side = ["---"] + ["---:"] * (len(head) - 1)
    line = lambda r: "| " + " | ".join(str(c) for c in r) + " |"
    return "\n".join([line(head), line(side)] + [line(r) for r in rows])


def words(html, page):
    soup = BeautifulSoup(html, "html.parser")
    for q in soup.select(".split.flip"):  # words first, whatever side they stand on
        w = q.find(class_="words")
        while w and w.parent is not q:
            w = w.parent
        if w:
            q.insert(0, w.extract())
    out = []
    for sec in soup.select("main > section.part"):
        if sec.get("id") in ("projects",):
            continue
        first = True
        for e in sec.descendants:
            if isinstance(e, NavigableString):
                continue
            if e.name == "h2":
                out.append(("## " if first else "### ") + inline(e))
                first = False
            elif e.name == "h3" and e.find_parent("figure"):
                out.append(f"*Chart: {inline(e)}*")
            elif e.name == "p" and not e.find_parent(["details", "li"]) and "sub" not in e.get("class", []):
                if inline(e):
                    out.append(inline(e))
            elif e.name == "details":
                text = [inline(p) for p in e.find_all("p")]
                if text:
                    out.append("\n>\n".join([f"> **{inline(e.summary)}**"] + [f"> {t}" for t in text]))
            elif e.name == "dl":
                out.append("\n".join(f"* **{inline(d.dd)}** {inline(d.dt)}" for d in e.find_all("div")))
            elif e.name in ("ul", "ol") and e.find("li"):
                items = []
                for li in e.find_all("li", recursive=False):
                    t = li.find("time")
                    if t:
                        items.append(f"* **{inline(t)}** ({inline(li.find(class_='x'))}) {inline(li.p)}")
                    elif li.strong and li.p:
                        items.append(f"* **{inline(li.strong)}.** {inline(li.p)}")
                    else:
                        items.append(f"* {inline(li)}")
                out.append("\n".join(items))
            elif e.name == "table" and "rows" not in e.get("class", []):
                rows = [[inline(c) for c in r.find_all(["td", "th"])] for r in e.find_all("tr")]
                if len(rows) > 1:
                    has_head = e.thead is not None
                    out.append(table(rows[1:] if has_head else rows, rows[0] if has_head else None))
    return "\n\n".join(out)


def sign(v, d=0, unit="%"):
    if v is None:
        return ""
    v = round(v, d)
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.{d}f}{unit}"


def share(v):
    return f"{'−' if v < 0 else ''}{abs(v):.1f}%"


def at(curve, x):
    """Read a curve between its points. Nothing outside of its range."""
    for (a, p), (b, q) in zip(zip(curve["x"], curve["mid"]), zip(curve["x"][1:], curve["mid"][1:])):
        if a <= x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return None


def numbers(keys, load):
    A, X = {k: load(k) for k in keys}, {k: load(f"extras_{k}") for k in keys}
    D, F = {k: load(f"dest_{k}") for k in keys}, {k: load(f"forecast_{k}") for k in keys}
    name = [NAMES[k] for k in keys]
    out = ["## The numbers behind the charts"]
    for k in keys:
        rows = [
            [
                y["year"],
                f"{y['trips']:,}",
                y["stations"],
                y["open_days"],
                f"{y['per_day']:,.0f}",
                f"{y['median_min']:.1f}",
                f"{y['rush_share'] * 100:.0f}%",
                f"{y['weekend_ratio'] * 100:.0f}%",
                f"{y['round_share'] * 100:.1f}%",
            ]
            for y in A[k]["years"]
        ]
        head = [
            "Year",
            "Rides",
            "Stands",
            "Open days",
            "Rides per open day",
            "Median minutes",
            "Rush hour share",
            "Weekend day against workday",
            "Round trips",
        ]
        out += [f"### {NAMES[k]} by year", table(rows, head)]
    w = [k for k in keys if A[k].get("weather")]
    if w:
        rows = [
            [f"{t} °C".replace("-", "−")] + [sign(at(A[k]["weather"]["temp"], t)) for k in w]
            for t in (-5, 0, 5, 10, 15, 20, 24)
        ]
        out += ["### Rides at each temperature, compared with 15 °C", table(rows, [""] + [NAMES[k] for k in w])]
        slots = list(A[w[0]]["rain"]["slots"])
        rows = [
            [s] + [sign(A[k]["rain"]["slots"][s][q]) for k in w for q in ("light", "steady", "heavy")] for s in slots
        ]
        out += [
            "### Change of rides in a rainy hour",
            table(rows, [""] + [f"{NAMES[k]}, {q}" for k in w for q in ("light", "steady", "heavy")]),
        ]
        names = sorted({h["name"] for k in w for h in A[k].get("holidays") or []})
        val = lambda k, n: next((sign(h["effect"]) for h in A[k]["holidays"] if h["name"] == n), "")
        out += [
            "### Holidays, against a normal day of the same weekday, season and weather",
            table([[n] + [val(k, n) for k in w] for n in names], [""] + [NAMES[k] for k in w]),
        ]
    label = {
        "bike_share": "Cycling infrastructure all the way",
        "main_share": "Main road all the way",
        "hilly_10m": "Ten metres more of climbing and descending",
    }
    pc = lambda v: (math.exp(v) - 1) * 100
    cell = lambda g, c: (
        f"{sign(pc(g['coef'][c]))} ({sign(pc(g['coef'][c] - 1.96 * g['se'][c]))} to {sign(pc(g['coef'][c] + 1.96 * g['se'][c]))})"
    )
    out += [
        "### What the way between two stands does to the number of rides",
        "With the 95 percent range.",
        table([[t] + [cell(A[k]["gravity"], c) for k in keys] for c, t in label.items()], [""] + name),
    ]
    rows = [
        ["Balance lost per ten metres of height, points"] + [f"{-A[k]['hill_balance']['per_10m']:.1f}" for k in keys],
        ["Bikes moved by truck per 100 rides, at least"] + [f"{A[k]['rebalancing']['lower']:.1f}" for k in keys],
        ["and at most"] + [f"{A[k]['rebalancing']['upper']:.1f}" for k in keys],
        ["Rides that wander"] + [f"{X[k]['wandering']['share']:.0f}%" for k in keys],
        ["Station demand explained by surroundings"] + [f"{A[k]['demand']['r2'] * 100:.0f}%" for k in keys],
    ]
    out += ["### Hills, trucks, wandering, surroundings", table(rows, [""] + name)]
    for k in keys:
        f = A[k]["demand"]["features"][:12]
        rows = [[q["name"], sign(q["effect"]), f"{sign(q['lo'])} to {sign(q['hi'])}"] for q in f]
        out += [
            f"### {NAMES[k]}: what surrounds the busy stands",
            "Change in rides for one typical step up in each feature.",
            table(rows, ["", "Effect", "95 percent range"]),
        ]
    d = [k for k in keys if D[k]]
    if d:
        m = list(D[d[0]]["models"])
        rows = [
            [n]
            + [
                f"{D[k]['models'].get(n, {}).get('top1', 0) * 100:.1f}% / {D[k]['models'].get(n, {}).get('top5', 0) * 100:.1f}%"
                for k in d
            ]
            for n in m
        ]
        rows.append(["test rides"] + [f"{D[k]['tested_on']:,}" for k in d])
        out += [
            "### Where is this bike going?",
            "Right at the first guess / among the first five.",
            table(rows, [""] + [NAMES[k] for k in d]),
        ]
    rows = [[n] + [f"{X[k]['eta']['models'][n]['off_by']:.2f}" for k in keys] for n in X[keys[0]]["eta"]["models"]]
    out += ["### How long will the ride take? Typical miss in minutes", table(rows, [""] + name)]
    f = [k for k in keys if F[k]]
    if f:
        m = list(F[f[0]]["models"])
        r2 = lambda k, n, h=None: (F[k]["models"][n]["by_horizon"][h] if h else F[k]["models"][n])["r2"] * 100
        out += [
            "### How many bikes will leave each stand? Explained change",
            table(
                [[n] + [share(r2(k, n)) for k in f] for n in m]
                + [["ceiling"] + [f"{F[k]['ceiling'] * 100:.1f}%" for k in f]],
                [""] + [NAMES[k] for k in f],
            ),
        ]
        out += [
            "Both graphs, by how far ahead:",
            table(
                [
                    [f"{h} hours" if h != "1" else "1 hour"]
                    + [f"{r2(k, 'station and route graph', h):.1f}%" for k in f]
                    for h in ("1", "3", "6", "24")
                ],
                [""] + [NAMES[k] for k in f],
            ),
        ]
        pair = [(g["better"], g["worse"]) for g in F[f[0]]["gain"]]
        g = lambda k, a, b: next(q["squared"] for q in F[k]["gain"] if (q["better"], q["worse"]) == (a, b))
        cell = lambda v: f"{sign(v[0], 2)} ({sign(v[1], 2)} to {sign(v[2], 2)})"
        out += [
            "Reduction of the squared error, with the 95 percent range from drawing whole test days again:",
            table(
                [[f"{a}, against {b}"] + [cell(g(k, a, b)) for k in f] for a, b in pair], [""] + [NAMES[k] for k in f]
            ),
        ]
    s = list(X[keys[0]]["newcomer"]["steps"])
    rows = [[n] + [f"{X[k]['newcomer']['steps'][n]['r2'] * 100:.1f}%" for k in keys] for n in s]
    rows.append(
        ["added by the streets, points"]
        + [
            f"{sign(X[k]['newcomer']['streets_add'][0] * 100, 1, '')} ({sign(X[k]['newcomer']['streets_add'][1] * 100, 1, '')} to {sign(X[k]['newcomer']['streets_add'][2] * 100, 1, '')})"
            for k in keys
        ]
    )
    out += [
        "### How well can a stand without a past be guessed?",
        "Explained difference between stands the model has never seen, as one kind of knowledge after another is added.",
        table(rows, [""] + name),
    ]
    T = load("transfer")
    band = lambda v, d=1: f"{sign(v[0], d)} ({sign(v[1], d)} to {sign(v[2], d)})"
    if T:
        models = {
            "usual level": "Usual level",
            "local, two graphs": "Trained in Tartu",
            "borrowed, two graphs": "Trained elsewhere",
            "tuned, two graphs": "Elsewhere, then tuned",
        }
        cell = lambda h, m: "below zero" if h["models"][m]["r2"] < 0 else share(h["models"][m]["r2"] * 100)
        out += [
            "### Tartu with a borrowed network",
            "Explained change in the last week of July, by days of local history. All networks use both graphs.",
            table(
                [[str(h["days"])] + [cell(h, m) for m in models] for h in T["histories"]], ["Days", *models.values()]
            ),
            "Squared error saved by the network trained elsewhere, with the 95 percent range from drawing the seven test days again:",
            table(
                [
                    [str(h["days"])] + [band(h["gain"][f"borrowed against {q}"]) for q in ("usual level", "local")]
                    for h in T["histories"]
                    if h["models"]["local, two graphs"]["r2"] > 0
                ],
                ["Days", "Against the usual level", "Against the network trained in Tartu"],
            ),
        ]
    planted, reach, worth = (load(f"doubt_{n}") for n in ("planted_bergen", "reach_trondheim", "worth_helsinki"))
    if planted:
        out += [
            "### A planted effect in Bergen",
            f"{planted['erased'] * 100:.1f}% of the rides erased. Share of the rule that each forecast found, with the 95 percent margin:",
            table([[n, f"{100 * (1 - v[0]):.0f}% ± {100 * v[1]:.0f}"] for n, v in planted["missed"].items()]),
        ]
    if reach:
        out += [
            "### A larger second graph in Trondheim",
            f"{reach['routes']:,} routes carry {reach['coverage'] * 100:.0f}% of the rides. Reduction of the squared error:",
            table(
                [
                    ["second graph against the first alone", band(reach["second"], 2)],
                    ["street details shown against hidden", band(reach["streets"], 2)],
                ]
            ),
        ]
    if worth:
        e = worth["effect"]
        out += [
            "### The worth of the clearest street effect",
            f"In steady rain a stand in Helsinki keeps {e['effect']:.1f}% more riders for every step more of cycling infrastructure around it ({e['lo']:.1f} to {e['hi']:.1f}%). A forecast that knew it exactly would lower its squared error by {worth['worth'][0]:.3f}%, at the upper end of the range by {worth['worth'][1]:.3f}%.",
        ]
    return "\n\n".join(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--page", choices=list(CITIES), required=True)
    a.add_argument("--docs", required=True)
    a.add_argument("--results", default="results")
    a.add_argument("--out", required=True)
    a = a.parse_args()

    def load(name):
        p = Path(a.results) / f"{name}.json"
        return json.loads(p.read_text()) if p.exists() else None

    html = (Path(a.docs) / "index.html").read_text()
    title = BeautifulSoup(html, "html.parser").title.text
    text = f"# {title}: all findings\n\nThe text of [the page]({SITES[a.page]}) and the numbers behind its charts. Written by `site/findings.py` in [nordic-bikes](https://github.com/meliharik/nordic-bikes) from the result files, so it always matches them.\n\n"
    text += words(html, a.page) + "\n\n" + numbers(CITIES[a.page], load) + "\n"
    Path(a.out).write_text(text, encoding="utf-8")
    print(a.out, len(text) // 1000, "kB")
