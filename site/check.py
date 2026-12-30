"""Walk through finished pages like a visitor and complain about everything that is not right.

    python site/check.py hub=docs norway=../norway-bike-analysis/docs tartu=../tartu-bike-analysis/docs

The folders are served under their public addresses, so links between the pages work as they do online.
"""

import mimetypes
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

WEB = "https://meliharik.github.io/"
REPO = {"hub": "nordic-bikes", "norway": "norway-bike-analysis", "helsinki": "helsinki-bike-analysis"}
REPO["tartu"] = "tartu-bike-analysis"
PAGES = {"hub": ["", "thesis/"], "norway": ["", "oslo/", "bergen/", "trondheim/"], "helsinki": [""], "tartu": [""]}
WINDOWS = [(1470, 800), (1100, 700), (1280, 640), (1024, 768), (900, 700), (1920, 1080), (2560, 1300)]
PHONES = [(390, 664), (360, 640), (414, 896), (820, 1180)]
SPOTS = [(900, 400), (1000, 300), (1100, 420), (800, 430)]
SPOTS += [(x, y) for x in range(660, 1440, 45) for y in range(150, 740, 45)]  # and then everywhere

NOW = "document.querySelector('section.now').id"
IDS = "[...document.querySelectorAll('main > section')].map(s => s.id)"
QUIET = "document.documentElement.style.scrollBehavior = 'auto'"
TIP = "(t => t.classList.contains('on') ? t.innerText : '')(document.querySelector('#tip'))"
WIDER = "document.documentElement.scrollWidth - innerWidth"
ROOM = """[...document.querySelectorAll('main > section')].map(s => { const p = s.querySelector('.panel');
    return [s.id, p.offsetTop, s.offsetHeight - p.offsetTop - p.offsetHeight] })"""
OPEN = "[document.querySelector('#stage').style.opacity, document.body.classList.contains('cut')]"
NOTE = "[document.querySelector('#note').open, document.querySelectorAll('#note tbody tr').length]"
SHORT = {
    "brief",
    "method",
    "numbers",
    "diary",
    "day",
    "night",
    "bike",
    "speed",
    "calm",
    "way",
    "end",
    "guess",
    "hurry",
    "graphs",
    "network",
    "next",
}  # nothing to point at
VOICES = """[...document.querySelectorAll('main > section')].map(s => [s.id, ...['.plain', '.tech', '.voice'].map(
    q => s.querySelectorAll(q).length)])"""


class Visitor:
    def __init__(self, browser, folders):
        self.browser, self.folders, self.faults = browser, folders, []

    def serve(self, route):
        """Answers with the file that GitHub Pages would send."""
        u = urlsplit(route.request.url)
        repo, _, rest = u.path.lstrip("/").partition("/")
        f = self.folders.get(repo)
        f = f and f / rest
        if f and f.is_dir():
            f = f / "index.html"
        if not f or not f.exists():
            self.fault(f"{u.path} is missing")
            return route.fulfill(status=404)
        kind = "image/webp" if f.suffix == ".webp" else mimetypes.guess_type(f)[0] or "application/octet-stream"
        return route.fulfill(body=f.read_bytes(), content_type=kind)

    def fault(self, text):
        self.faults.append(text)
        print("   FAULT", text)

    def page(self, size, **how):
        c = self.browser.new_context(viewport={"width": size[0], "height": size[1]}, **how)
        c.route("**/*", lambda r: r.fulfill(status=200, body="elsewhere"))
        c.route(WEB + "**", self.serve)
        p = c.new_page()
        p.on("pageerror", lambda e: self.fault(f"error {str(e)[:300]}"))
        p.on("console", lambda m: self.fault(f"console {m.text[:300]}") if m.type == "error" else None)
        return p

    def walk(self, url):
        p = self.page(WINDOWS[0])
        p.goto(url)
        p.wait_for_timeout(1500)
        ids, seen = p.evaluate(IDS), [p.evaluate(NOW)]
        for _ in range(3 * len(ids)):  # a long screen takes more than one step
            if seen[-1] == ids[-1]:
                break
            p.keyboard.press("ArrowDown")
            p.wait_for_timeout(1300)
            if p.evaluate(NOW) != seen[-1]:
                seen.append(p.evaluate(NOW))
        if seen != ids:
            self.fault(f"the arrow keys lead to {seen}")
        with p.context.expect_page() as other:
            p.keyboard.press("s")
        if not other.value.url.startswith("https://github.com/meliharik/"):
            self.fault(f"the star leads to {other.value.url}")
        p.evaluate(QUIET)
        for i in ids:
            p.evaluate(f"document.getElementById('{i}').scrollIntoView()")
            photo = p.evaluate(f"['photo', 'doors'].some(k => k in document.getElementById('{i}').dataset)")
            p.wait_for_timeout(1200 if photo else 3000)
            if photo or i in SHORT:
                continue
            if p.evaluate(OPEN) != ["1", False]:
                self.fault(f"{i}: the photo is still in the way, {p.evaluate(OPEN)}")
            for x, y in SPOTS:
                p.mouse.move(x, y)
                p.wait_for_timeout(40)
                if p.evaluate(TIP):
                    break
            else:
                self.fault(f"{i}: nothing answers the pointer")
        self.notes(p, ids)
        self.next(p)
        for w, h in WINDOWS:
            p.set_viewport_size({"width": w, "height": h})
            for voice in self.voices(p):
                p.wait_for_timeout(400)
                if p.evaluate(WIDER) > 0:
                    self.fault(f"{w} x {h}: wider than the window")
                for i, top, below in p.evaluate(ROOM):
                    if top < 52 or below < 12:
                        self.fault(f"{w} x {h}: no room in {i}, {top} above and {below} below, {voice}")
        p.context.close()
        return ids

    def voices(self, p):
        """The page in plain words, and then in technical ones. Both explain the same screens."""
        for i, plain, tech, switch in p.evaluate(VOICES):
            if not plain == tech == switch or plain > 1:
                self.fault(f"{i}: {plain} plain, {tech} technical and {switch} switches")
        for voice in ("plain", "tech"):
            if p.evaluate("document.querySelectorAll('[data-voice]').length"):
                p.evaluate(f"document.querySelector('[data-voice={voice}]').click()")
                shown = p.evaluate(
                    "[...document.querySelectorAll('.plain, .tech')].filter(q => q.offsetHeight).map(q => q.className)"
                )
                if set(shown) != {voice}:
                    self.fault(f"the voice {voice} shows {set(shown)}")
            elif voice == "tech":
                return
            yield voice

    def next(self, p):
        """The last screen leads to all other cities and to nothing that is not there."""
        here = p.url.split("#")[0].split("?")[0]
        links = p.evaluate("[...document.querySelectorAll('#next a')].map(a => a.href)")
        known = {f"{WEB}{REPO[s]}/{sub}" for s, some in PAGES.items() for sub in some}
        if here in links or not set(links) <= known or len(links) < 5 or len(set(links)) < len(links):
            self.fault(f"the last screen leads to {links}")
        blank = p.evaluate("[...document.querySelectorAll('#next img')].filter(i => !i.naturalWidth).length")
        if blank:
            self.fault(f"the last screen has {blank} empty pictures")

    def notes(self, p, ids):
        """Every drawing has a note with a table, and every number of the page can be downloaded."""
        links = p.evaluate("[...document.querySelectorAll('.how')].map(a => [a.closest('section').id, a.href])")
        drawn = p.evaluate(
            "[...document.querySelectorAll('section:not(.tall, [data-photo], [data-doors])')].map(s => s.id)"
        )
        if [i for i, _ in links] != drawn:
            self.fault(f"notes for {[i for i, _ in links]}, but drawings are {drawn}")
        for i, _ in links:
            p.evaluate(f"document.getElementById('{i}').scrollIntoView()")
            p.wait_for_timeout(250)
            p.evaluate(f"document.querySelector('#{i} .how').click()")
            p.wait_for_timeout(250)
            opened, rows = p.evaluate(NOTE)
            if not opened or rows < 2:
                self.fault(f"{i}: the note has {rows} rows")
            p.keyboard.press("ArrowDown")
            if p.evaluate(NOW) != i:
                self.fault(f"{i}: the arrow keys turn the page behind the note")
            p.keyboard.press("Escape")
            if p.evaluate(NOTE)[0]:
                self.fault(f"{i}: the note stays open")
        here = "[...document.querySelectorAll('.finds a[href^=\"#\"]')].map(a => a.hash.slice(1))"
        for u in p.evaluate(here):
            if u not in ids:
                self.fault(f"a finding leads to {u}, which is not there")

    def phones(self, url):
        for size in PHONES:
            p = self.page(size, has_touch=True, is_mobile=True, device_scale_factor=2)
            p.goto(url)
            p.wait_for_timeout(700)
            if p.evaluate(WIDER) > 0:
                self.fault(f"phone {size}: wider than the screen")
            if (
                size[1] < 1000
                and min(
                    top for i, top, _ in p.evaluate(ROOM) if i not in ("numbers", "brief", "method", "open", "next")
                )
                < 250
            ):
                self.fault(f"phone {size}: the text covers the picture")
            p.context.close()

    def calm(self, url, ids):
        """Someone who asked for less motion gets the same pages without it."""
        p = self.page(WINDOWS[0], reduced_motion="reduce")
        p.goto(url + "#" + ids[1])
        p.wait_for_timeout(700)
        if p.evaluate(NOW) != ids[1]:
            self.fault(f"a link to {ids[1]} leads to {p.evaluate(NOW)}")
        for i in [*ids, "star"]:
            p.evaluate(f"document.getElementById('{i}').scrollIntoView()")
            p.wait_for_timeout(350)
        if p.evaluate("getComputedStyle(document.querySelector('#stage')).visibility") != "hidden":
            self.fault("without motion the last photo stays covered")
        p.context.close()


def main(sites):
    folders = {REPO[k]: Path(v) for k, v in sites.items()}
    with sync_playwright() as play:
        v = Visitor(play.chromium.launch(), folders)
        for site in sites:
            for sub in PAGES[site]:
                url = f"{WEB}{REPO[site]}/{sub}"
                before = len(v.faults)
                ids = v.walk(url)
                v.phones(url)
                v.calm(url, ids)
                print(url, len(ids), "screens,", "fine" if len(v.faults) == before else "see above", flush=True)
        v.browser.close()
    return len(v.faults)


if __name__ == "__main__":
    sys.exit(main(dict(a.split("=", 1) for a in sys.argv[1:])) > 0)
