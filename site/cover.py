"""Photograph the drawing at the top of a page as its cover for link previews.

python site/cover.py ../norway-bike-analysis/docs
"""

import functools
import http.server
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

QUIET = ".bar, .deck, .hero .pick, .toc { display: none !important } .hero { height: 630px !important; min-height: 0 !important } .hero .say { bottom: 44px !important }"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def photograph(folder, share=0.82):
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
        page.wait_for_timeout(2500)
        page.add_style_tag(content=QUIET)
        page.wait_for_timeout(600)
        page.evaluate(
            """share => { const play = document.querySelector('.play'); if (play.getAttribute('aria-label') === 'Pause') play.click();
            const r = document.querySelector('.scrub input'); r.value = r.max * share; r.dispatchEvent(new Event('input')); }""",
            share,
        )
        page.wait_for_timeout(500)
        page.screenshot(
            path=f"{folder}/cover.jpg", type="jpeg", quality=84, clip={"x": 0, "y": 0, "width": 1200, "height": 630}
        )
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    for f in sys.argv[1:]:
        photograph(f)
        print(f"{f}/cover.jpg")
