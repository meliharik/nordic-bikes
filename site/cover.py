"""Photograph the first screen of finished pages as the picture that link previews show.

python site/cover.py hub=docs norway=../norway-bike-analysis/docs
"""

import sys
from pathlib import Path

from check import PAGES, REPO, WEB, Visitor
from playwright.sync_api import sync_playwright

ONLY = """header, .nums, .row, .credit { display: none !important }
#open .panel { width: 560px !important; gap: 22px !important }
#open h1 { font-size: 92px !important; max-width: 5.6em }
#open h1.long { font-size: 78px !important; max-width: 7.4em }
#open .panel > p { font-size: 27px !important; line-height: 1.35 !important; max-width: 17em !important }
[data-doors] { padding-top: 44px !important } #open[data-doors] .panel { width: 1000px !important; gap: 10px !important }
#open[data-doors] h1 { max-width: none; font-size: 76px !important } #open[data-doors] .panel > p { max-width: 40em !important; font-size: 25px !important }
#doors strong { font-size: 34px !important } #doors span { font-size: 19px !important }"""


def main(sites):
    with sync_playwright() as play:
        v = Visitor(play.chromium.launch(), {REPO[k]: Path(f) for k, f in sites.items()})
        for site, folder in sites.items():
            for sub in PAGES[site]:
                p = v.page((1200, 630))
                p.goto(f"{WEB}{REPO[site]}/{sub}")
                p.add_style_tag(content=ONLY)
                p.evaluate(
                    "for (const q of document.querySelectorAll('[data-doors] p')) q.textContent = q.textContent.split('.')[0] + '.'"
                )
                p.evaluate("dispatchEvent(new Event('resize'))")
                p.wait_for_timeout(1500)
                p.screenshot(path=f"{folder}/{sub}cover.jpg", type="jpeg", quality=86)
                p.context.close()
                print(f"{folder}/{sub}cover.jpg")
        v.browser.close()


if __name__ == "__main__":
    main(dict(a.split("=", 1) for a in sys.argv[1:]))
