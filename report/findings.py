"""Write FINDINGS.md: everything the study found, in words, followed by the numbers behind them.

    python report/findings.py norway --results results --out FINDINGS.md

The words live in report/text. Every number in them comes from the result files, so a rerun of the analysis updates
the sentences as well as the tables.
"""

import argparse
import json
import math
from pathlib import Path

import jinja2
from bs4 import BeautifulSoup, NavigableString
from words import WORDS

HERE = Path(__file__).parent
CITIES = {
    "hub": ["oslo", "bergen", "trondheim", "helsinki", "tartu"],
    "norway": ["oslo", "bergen", "trondheim"],
    "helsinki": ["helsinki"],
    "tartu": ["tartu"],
}
NAMES = {"oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim", "helsinki": "Helsinki", "tartu": "Tartu"}
SITES = {
    "hub": "https://meliharik.github.io/nordic-bikes/",
    "norway": "https://meliharik.github.io/norway-bike-analysis/",
    "helsinki": "https://meliharik.github.io/helsinki-bike-analysis/",
    "tartu": "https://meliharik.github.io/tartu-bike-analysis/",
}


# ---------- the result files
class Results:
    def __init__(self, folder):
        self.f = Path(folder)

    def __call__(self, name, default=None):
        p = self.f / f"{name}.json"
        return json.loads(p.read_text()) if p.exists() else default


def r(x, d=2):
    if isinstance(x, float):
        return round(x, d)
    if isinstance(x, list):
        return [r(v, d) for v in x]
    if isinstance(x, dict):
        return {k: r(v, d) for k, v in x.items()}
    return x


def city_pack(R, key):
    """The results of one city, rounded the way the sentences need them."""
    a, x = R(key), R(f"extras_{key}", {})
    d, f = R(f"dest_{key}"), R(f"forecast_{key}")
    g = a["gravity"]
    p = {
        "name": NAMES[key],
        "overview": a["overview"],
        "cleaning": a["cleaning"],
        "years": r(a["years"], 4),
        "week": r(a["week"], 2),
        "profiles": r(a["profiles"], 3),
        "yearly": r(a["yearly_profiles"], 3),
        "daily": a["daily"],
        "durations": {k: v for k, v in a["durations"].items() if k != "all"},
        "limits": r(a["limits"]),
        "round": r(a["round"], 2),
        "weather": r(a.get("weather"), 2),
        "rain": r(a["rain"], 2),
        "odd": a.get("odd_days"),
        "holidays": r(a.get("holidays"), 3),
        "demand": r(a["demand"], 3),
        "types": r(a["types"], 2),
        "gravity": {
            "curve": r(g["curve"], 2),
            "coef": r(g["coef"], 4),
            "se": r(g["se"], 4),
            "explained": r(g["explained"], 3),
        },
        "hill": r(a["hill_balance"], 3),
        "slope": r(a["hill_speed"], 3),
        "trucks": r(a["rebalancing"], 3),
        "communities": a["communities"],
        "openings": r(a["openings"], 3),
        "top_routes": r(a["top_routes"][:10], 2),
        "ridden": r(a.get("ridden"), 3),
        "stations": [
            {k: s[k] for k in ("sid", "name", "lat", "lon", "elev", "active", "per_day", "type", "net", "tide")}
            for s in a["stations"]
            if s["active"] or s["per_day"] > 0
        ],
    }
    p.update({k: r(v, 3) for k, v in x.items()})
    if d:
        p["dest"] = r(
            {
                k: d[k]
                for k in ("trained_on", "tested_on", "stations", "models", "by_hour", "easiest", "hardest", "period")
                if k in d
            },
            4,
        )
    if f:
        p["forecast"] = r(f, 4)
    return p


# ---------- numbers in sentences
def n0(v):
    return f"{v:,.0f}"


def one(v, d=1):
    return f"{v:,.{d}f}"


def million(v, d=1):
    return f"{v / 1e6:.{d}f} million"


def size(v):
    """A change in percent without its sign, for sentences that already say up or down."""
    return f"{abs(v):.0f}%"


def spelled(v):
    return {
        1: "one",
        2: "two",
        3: "three",
        4: "four",
        5: "five",
        6: "six",
        7: "seven",
        8: "eight",
        9: "nine",
        10: "ten",
    }.get(int(v), str(int(v)))


def chg(v):
    return f"{'+' if v > 0 else chr(8722)}{abs(v):.0f}%"


def moved(stations):
    """Bikes that stand elsewhere at the fullest hour of an average workday than at five in the morning, and that hour."""
    total = [[sum(s["tide"][5 : 6 + k]) for s in stations if s["active"]] for k in range(9)]
    bikes = [sum(v for v in level if v > 0) for level in total]
    k = bikes.index(max(bikes))
    return {"bikes": bikes[k], "hour": f"{k + 6}:00"}


def even(hill):
    """Share of stands where riders bring back what they take, within one bike of a hundred."""
    return sum(abs(q["net"]) < 1 for q in hill["dots"]) / len(hill["dots"]) * 100


ENV = jinja2.Environment(
    loader=jinja2.FileSystemLoader(HERE / "text"), autoescape=True, trim_blocks=True, lstrip_blocks=True
)
ENV.filters.update(n0=n0, one=one, million=million, size=size, words=spelled, chg=chg)
ENV.globals.update(
    NAMES=NAMES,
    SITES=SITES,
    moved=moved,
    even=even,
    by=lambda rows, **kw: next(q for q in rows if all(q[k] == v for k, v in kw.items())),
)


def render(page, results):
    """The text of a report with its numbers filled in, as HTML."""
    P = {} if page == "hub" else {c: city_pack(results, c) for c in CITIES[page]}
    return ENV.get_template(f"{page}.html").render(page=page, P=P, R=results, **WORDS[page](results, P))


# ---------- from HTML to Markdown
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


def markdown(soup):
    for q in soup.select(".split.flip"):  # words first, whatever side they stand on
        w = q.find(class_="words")
        while w and w.parent is not q:
            w = w.parent
        if w:
            q.insert(0, w.extract())
    out = []
    for sec in soup.select("main > section.part"):
        first = True
        for e in sec.descendants:
            if isinstance(e, NavigableString):
                continue
            if e.name == "h2":
                out.append(("## " if first else "### ") + inline(e))
                first = False
            elif e.name == "h3" and e.find_parent("figure"):
                if e.parent.find("tbody"):  # the title of a table. the titles of charts have nothing to stand over here
                    out.append(f"**{inline(e)}**")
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


def second_exam(load, keys):
    """The contest in early summer, in the same form as the one in autumn."""
    F = {k: load(f"spring_{k}") for k in keys}
    F = {k: v for k, v in F.items() if v}
    if not F:
        return []
    some, names = next(iter(F.values())), [""] + [NAMES[k] for k in F]
    pick = lambda k, a, b: next(q["squared"] for q in F[k]["gain"] if (q["better"], q["worse"]) == (a, b))
    cell = lambda v: f"{sign(v[0], 2)} ({sign(v[1], 2)} to {sign(v[2], 2)})"
    return [
        "### The same contest in early summer: explained change",
        "Five weeks until the middle of June, " + ", ".join(f"{NAMES[k]} until {v['to']}" for k, v in F.items()) + ".",
        table(
            [[n] + [share(v["models"][n]["r2"] * 100) for v in F.values()] for n in some["models"]]
            + [["ceiling"] + [f"{v['ceiling'] * 100:.1f}%" for v in F.values()]],
            names,
        ),
        "Reduction of the squared error in early summer, with the 95 percent range from drawing whole test days again:",
        table(
            [
                [f"{q['better']}, against {q['worse']}"] + [cell(pick(k, q["better"], q["worse"])) for k in F]
                for q in some["gain"]
            ],
            names,
        ),
    ]


def knowledge(load, keys):
    """What each piece of knowledge adds to a forecast made one day before."""
    K = {k: load(f"knowledge_{k}") for k in keys}
    K = {k: v for k, v in K.items() if v}
    if not K:
        return []
    names = [q["name"] for q in next(iter(K.values()))["steps"]]
    day = lambda v, i: v["steps"][i]["by_horizon"]["24"] * 100
    first = ["the habit alone explains"] + [f"{day(v, 0):.1f}%" for v in K.values()]
    more = [
        [n]
        + [
            f"{sign(day(v, i) - day(v, i - 1), 1, '')} ({sign(v['steps'][i]['gain_day'][1], 1)} to {sign(v['steps'][i]['gain_day'][2], 1)})"
            for v in K.values()
        ]
        for i, n in enumerate(names)
        if i
    ]
    return [
        "### What each piece of knowledge adds, one day ahead",
        "Points of explained change on top of the line before. In brackets the 95 percent range of the squared error that it removes.",
        table([first, *more], [""] + [NAMES[k] for k in K]),
    ]


def numbers(keys, load):
    A, X = {k: load(k) for k in keys}, {k: load(f"extras_{k}") for k in keys}
    D, F = {k: load(f"dest_{k}") for k in keys}, {k: load(f"forecast_{k}") for k in keys}
    name = [NAMES[k] for k in keys]
    out = ["## All the numbers"]
    for k in keys:
        usual = {y["year"]: y for y in (A[k].get("weather") or {}).get("years", [])}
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
                *([f"{round(usual[y['year']]['normal'], -3):,.0f}"] if usual else []),
                *([sign(usual[y["year"]]["weather"], 1)] if usual else []),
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
            *(["Rides with the usual weather", "Effect of the weather"] if usual else []),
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
    out += second_exam(load, keys)
    out += knowledge(load, keys)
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


def main(page, folder, out):
    results = Results(folder)
    soup = BeautifulSoup(render(page, results), "html.parser")
    sources = "\n".join(f"* {inline(p)}" for p in soup.footer.find_all("p"))
    parts = [
        f"# {soup.title.text}: all findings",
        inline(soup.select_one(".lead")),
        f"This is the long version of [the page]({SITES[page]}). `report/findings.py` in [nordic-bikes](https://github.com/meliharik/nordic-bikes) writes it from the result files, so its numbers always match them.",
        markdown(soup),
        "## Sources",
        sources,
        numbers(CITIES[page], results),
    ]
    Path(out).write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(out, Path(out).stat().st_size // 1000, "kB")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("page", choices=list(CITIES))
    a.add_argument("--results", default="results")
    a.add_argument("--out", default="FINDINGS.md")
    a = a.parse_args()
    main(a.page, a.results, a.out)
