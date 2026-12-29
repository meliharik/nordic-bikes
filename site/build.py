"""Turn the result files into the four presentation pages.

    python site/build.py --results results --only norway --out ../norway-bike-analysis/docs

Every number in the text comes from the result files through the templates, so a rerun of the analysis updates
the words as well as the charts.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import jinja2

HERE = Path(__file__).parent
NAMES = {"oslo": "Oslo", "bergen": "Bergen", "trondheim": "Trondheim", "helsinki": "Helsinki", "tartu": "Tartu"}
COLORS = {"oslo": "#2d69de", "bergen": "#1daa8d", "trondheim": "#db2c2f", "helsinki": "#c69612", "tartu": "#ededeb"}
CENTER = {
    "oslo": (59.915, 10.745),
    "bergen": (60.388, 5.33),
    "trondheim": (63.427, 10.395),
    "helsinki": (60.185, 24.94),
    "tartu": (58.378, 26.729),
}
PAGES = {"hub": [], "norway": ["oslo", "bergen", "trondheim"], "helsinki": ["helsinki"], "tartu": ["tartu"]}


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
    """What the charts of one city need, and nothing more."""
    a, x = R(key), R(f"extras_{key}", {})
    d, f = R(f"dest_{key}"), R(f"forecast_{key}")
    g = a["gravity"]
    p = {
        "name": NAMES[key],
        "center": CENTER[key],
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


# ---------- words
def n0(v):
    return f"{v:,.0f}"


def one(v, d=1):
    return f"{v:,.{d}f}"


def million(v, d=1):
    return f"{v / 1e6:.{d}f} million"


def size(v):
    """A change in percent without its sign, for sentences that already say up or down."""
    return f"{abs(v):.0f}%"


def words(v):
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


ENV = jinja2.Environment(
    loader=jinja2.FileSystemLoader(HERE / "pages"), autoescape=True, trim_blocks=True, lstrip_blocks=True
)


def chg(v):
    return f"{'+' if v > 0 else chr(8722)}{abs(v):.0f}%"


ENV.filters.update(n0=n0, one=one, million=million, size=size, words=words, chg=chg)
ENV.globals.update(NAMES=NAMES, COLORS=COLORS)


def by(rows, **kw):
    """First row whose fields match."""
    return next(q for q in rows if all(q[k] == v for k, v in kw.items()))


ENV.globals["by"] = by
SITES = {
    "hub": "https://meliharik.github.io/nordic-bikes/",
    "norway": "https://meliharik.github.io/norway-bike-analysis/",
    "helsinki": "https://meliharik.github.io/helsinki-bike-analysis/",
    "tartu": "https://meliharik.github.io/tartu-bike-analysis/",
}
REPOS = {
    "hub": "nordic-bikes",
    "norway": "norway-bike-analysis",
    "helsinki": "helsinki-bike-analysis",
    "tartu": "tartu-bike-analysis",
}
ENV.globals.update(SITES=SITES, REPOS=REPOS)


def build(page, results, out):
    R, out = Results(results), Path(out)
    data = out / "data"
    data.mkdir(parents=True, exist_ok=True)
    cities = PAGES[page]
    P = {c: city_pack(R, c) for c in cities}
    from extra import EXTRA

    ctx = {"page": page, "P": P, "R": R}
    pack = {"cities": P}
    if page in EXTRA:
        more = EXTRA[page](R, P)
        pack.update(more.get("pack", {}))
        ctx.update(more.get("ctx", {}))
        for name, obj in more.get("files", {}).items():
            (data / name).write_text(
                obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            )
    (data / "page.json").write_text(json.dumps(pack, ensure_ascii=False, separators=(",", ":")))
    for f in ("site.css", "site.js"):
        shutil.copy(HERE / "assets" / f, out / f)
    script = (HERE / "pages" / f"{page}.js").read_text()
    # every address carries a mark of the content, so a browser never mixes files of two versions
    mark = hashlib.sha1(script.encode())
    for f in [out / "site.css", out / "site.js", *sorted(data.glob("*.json"))]:
        mark.update(f.read_bytes())
    mark = mark.hexdigest()[:8]
    (out / "page.js").write_text(script.replace("'./site.js'", f"'./site.js?v={mark}'"))
    (out / "index.html").write_text(ENV.get_template(f"{page}.html").render(v=mark, **ctx))
    shutil.copytree(HERE / "assets" / "fonts", out / "fonts", dirs_exist_ok=True)
    (out / ".nojekyll").touch()
    print(page, "written to", out, f"page.json {(data / 'page.json').stat().st_size // 1000} kB")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(HERE))
    a = argparse.ArgumentParser()
    a.add_argument("--results", default="results")
    a.add_argument("--only", choices=list(PAGES), required=True)
    a.add_argument("--out", required=True)
    a = a.parse_args()
    build(a.only, a.results, a.out)
