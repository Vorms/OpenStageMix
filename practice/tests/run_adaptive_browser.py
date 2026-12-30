"""Adaptive transport integration on local prepared test fixtures, no physical audio measurement."""
import argparse
import re
import time
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from playwright.sync_api import sync_playwright, expect

def run(url):
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch()
        try:
            page=browser.new_page()
            parts=urlsplit(url)
            query=[(key,value) for key,value in parse_qsl(parts.query) if key!="debug"]
            page.goto(urlunsplit(parts._replace(query=urlencode(query))))
            expect(page.locator("#diagnostics")).to_be_hidden()
            query.append(("debug","1"))
            page.goto(urlunsplit(parts._replace(query=urlencode(query))))
            expect(page.locator("#start")).to_have_attribute("data-state","ready",timeout=60000)
            version=json.loads((Path(__file__).resolve().parents[1]/"package.json").read_text())["version"]
            expect(page.locator("#practice-version")).to_have_text(f"Practice v{version}")
            page.locator("#diagnostics summary").click()
            initial=int(re.search(r"buffer=(\d)",page.locator("#diagnostic-status").inner_text())[1])
            assert 2<=initial<=4
            page.locator("#tab-mixer").click()
            stereo=page.locator(".track-route").first.is_enabled()
            if stereo:
                page.locator(".track-route").first.select_option("left")
            offline_until=0.0
            armed=True
            trigger=f"/block-{initial:03d}/track-01."
            def intercept(route):
                nonlocal armed,offline_until
                if armed and trigger in route.request.url:
                    armed=False
                    offline_until=time.monotonic()+18
                if time.monotonic()<offline_until:
                    route.abort("connectionreset")
                else:
                    route.continue_()
            page.route("**/fixtures/**",intercept)
            page.route("**/connectivity.txt*",intercept)
            page.locator("#start").click()
            expect(page.locator("#log")).to_contain_text("Network waiting:",timeout=30000)
            expect(page.locator("#log")).to_contain_text("Recovery ready:",timeout=60000)
            expect(page.locator("#diagnostic-status")).to_contain_text(
                f"(auto target {min(4,initial+1)})")
            if stereo:
                expect(page.locator(".track-route").first).to_have_value("left")
            expect(page.locator("#diagnostic-status")).to_contain_text("underruns 0")
            page.locator("#stop").click()
            print("Adaptive network recovery passed; initial",initial,"target",min(4,initial+1))
        finally:
            browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url",required=True,help="Local blocks.html?test=m4a&buffer=auto&parallel=8 on a >=30 s fixture")
    run(p.parse_args().url)
