"""Run the browser integration page against a local HTTP server."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        channel = os.environ.get("PRACTICE_BROWSER_CHANNEL")
        browser = p.chromium.launch(headless=True, channel=channel)
        print("Browser", channel or "bundled chromium", browser.version)
        try:
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/tests/browser.html")
            page.wait_for_function("document.body.dataset.result !== undefined", timeout=60000)
            print(page.locator("#report").inner_text())
            assert page.locator("body").get_attribute("data-result") == "pass"
        finally:
            browser.close()
finally:
    server.shutdown()
    server.server_close()
