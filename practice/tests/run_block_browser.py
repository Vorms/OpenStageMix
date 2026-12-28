"""Real-time browser test for the separate block POC (requires Playwright)."""
import argparse
import json
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect


def run(url, blocks, fixture_format="wav", channel=None, send_report=False):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        try:
            page = browser.new_page()
            page.goto(url)
            version = json.loads((Path(__file__).resolve().parents[1] / "package.json").read_text())["version"]
            label = f"Practice v{version}"
            expect(page.locator("#practice-version")).to_have_text(label)
            expect(page.locator("#diagnostics")).not_to_have_attribute("open", "")
            page.locator("#diagnostics summary").click()
            page.locator("#clear").click()
            page.locator("#format").select_option(fixture_format)
            expect(page.locator("#start")).to_be_enabled()
            page.locator("#duration").select_option(str(blocks))
            page.locator("#start").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing", timeout=30000)
            expect(page.locator("#log")).to_contain_text(label)
            if fixture_format == "m4a":
                expect(page.locator("#log")).to_contain_text("M4A alignment probe passed")
            expect(page.locator("#tracks .track")).to_have_count(16)
            page.locator("#tracks input[type=checkbox]").first.check()
            page.locator("#tracks input[type=checkbox]").first.uncheck()
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "paused")
            position = page.locator("#progress").evaluate("(el) => el.value")
            page.wait_for_timeout(1200)
            assert page.locator("#progress").evaluate("(el) => el.value") == position
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing")
            expect(page.locator("#status")).to_contain_text("ended", timeout=(blocks*5+30)*1000)
            expect(page.locator("#diagnostic-status")).to_contain_text(f"{blocks} blocks complete")
            expect(page.locator("#diagnostic-status")).to_contain_text("peak reserved 29.30 MiB")
            expect(page.locator("#diagnostic-status")).to_contain_text("underruns 0")
            expect(page.locator("#start")).to_be_enabled()
            expect(page.locator("#log")).to_contain_text("decoded PCM")
            expect(page.locator("#log")).to_contain_text("Mix probe:")
            if send_report:
                page.locator("#send-log").click()
                expect(page.locator("#report-status")).to_contain_text("Saved on server:", timeout=20000)
                print(page.locator("#report-status").inner_text())
            print("Chromium", browser.version, ":", page.locator("#diagnostic-status").inner_text())
            # Verify missing block is reported rather than silently skipping audio.
            directory = "blocks-m4a" if fixture_format == "m4a" else "blocks"
            page.route(f"**/fixtures/{directory}/block-000/track-01.{fixture_format}",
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
    parser.add_argument("--format", choices=("wav", "m4a"), default="wav")
    parser.add_argument("--channel", help="Installed browser channel, e.g. chrome for AAC support")
    parser.add_argument("--send-report", action="store_true", help="Explicitly save test report to a running diagnostic server (requires --url)")
    args = parser.parse_args()
    if args.send_report and not args.url:
        parser.error("--send-report requires --url to an explicit local diagnostic server")
    if args.url:
        run(args.url, args.blocks, args.format, args.channel, args.send_report)
    else:
        root = Path(__file__).resolve().parents[1]
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                    partial(SimpleHTTPRequestHandler, directory=str(root)))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/blocks.html", args.blocks, args.format, args.channel)
        finally:
            server.shutdown()
            server.server_close()
