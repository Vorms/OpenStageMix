"""Real-time browser test for the separate block POC (requires Playwright)."""
import argparse
import json
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect


def run(url, blocks):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            page.goto(url)
            version = json.loads((Path(__file__).resolve().parents[1] / "package.json").read_text())["version"]
            label = f"Practice v{version}"
            expect(page.locator("#practice-version")).to_have_text(label)
            page.locator("#clear").click()
            page.locator("#duration").select_option(str(blocks))
            page.locator("#start").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing", timeout=30000)
            expect(page.locator("#log")).to_contain_text(label)
            expect(page.locator("#tracks .track")).to_have_count(16)
            page.locator("#tracks input[type=checkbox]").first.check()
            page.locator("#tracks input[type=checkbox]").first.uncheck()
            expect(page.locator("#status")).to_contain_text("ended", timeout=(blocks*5+30)*1000)
            expect(page.locator("#status")).to_contain_text(f"{blocks} blocks complete")
            expect(page.locator("#status")).to_contain_text("peak reserved 29.30 MiB")
            expect(page.locator("#status")).to_contain_text("underruns 0")
            expect(page.locator("#start")).to_be_enabled()
            print("Chromium", browser.version, ":", page.locator("#status").inner_text())
            # Verify missing block is reported rather than silently skipping audio.
            page.route("**/fixtures/blocks/block-000/track-01.wav",
                       lambda route: route.fulfill(status=404))
            page.locator("#start").click()
            expect(page.locator("#status")).to_contain_text("HTTP 404", timeout=15000)
            expect(page.locator("#start")).to_be_enabled()
            print("Missing-file test passed; no physical speaker measurement.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blocks", type=int, choices=(6, 60, 120), default=6)
    parser.add_argument("--url", help="Optional existing server blocks.html URL")
    args = parser.parse_args()
    if args.url:
        run(args.url, args.blocks)
    else:
        root = Path(__file__).resolve().parents[1]
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                    partial(SimpleHTTPRequestHandler, directory=str(root)))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/blocks.html", args.blocks)
        finally:
            server.shutdown()
            server.server_close()
