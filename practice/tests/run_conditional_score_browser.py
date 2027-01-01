"""Check ordinary synthetic blocks and the isolated public demo in Chrome."""
import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def manifest(schema):
    return {
        "schema_version": schema, "sample_rate": 48000, "channels": 1,
        "block_seconds": 5, "block_count": 6, "duration_seconds": 30,
        "source_frames": 1440000, "played_source_frames": 1440000,
        "source_track_count": 16,
        "formats": {"wav": {"directory": "blocks"}, "m4a": {"directory": "blocks-m4a"}},
        "tracks": [dict(number=i, name=f"Tone {i}", silent=False,
                        **({"source_filename": f"Tone {i}.wav"} if schema == 2 else {}))
                   for i in range(1, 17)],
    }


def mixer(page):
    el = page.locator
    expect(el("#tab-score")).to_be_hidden()
    expect(el("#score-panel")).to_be_hidden()
    expect(el("#score-sheet img")).to_have_count(0)
    expect(el("#tab-mixer")).to_have_attribute("aria-selected", "true")
    expect(el("#mixer-panel")).to_be_visible()
    el("#tab-mixer").press("Home")
    expect(el("#tab-mixer")).to_be_focused()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check(browser, url, fmt):
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
    el = page.locator
    requests, errors = [], []
    page.on("request", lambda r: requests.append(urlsplit(r.url).path))
    page.on("pageerror", lambda error: errors.append(str(error)))
    ordinary = f"{url}?test={fmt}&buffer=auto&parallel=8"
    demo = ordinary + "&demo=old-100th"

    def ready():
        expect(el("#start")).to_have_attribute("data-state", "ready", timeout=30000)
        expect(el("#tracks .track")).to_have_count(16)

    def no_assets():
        assert not [p for p in requests if "/score-demo/" in p or
                    "/examples/score/" in p or
                    p.endswith(("/score-map.js", "/score-notation.js", "/score-viewer.js"))]

    for schema in (1, 2):
        page.route("**/manifest.json", lambda route: route.fulfill(json=manifest(schema)))
        requests.clear()
        page.goto(ordinary)
        ready()
        expect(el("#tracks")).to_contain_text("Tone 1")
        mixer(page)
        page.reload()
        ready()
        mixer(page)
        no_assets()
        page.unroute("**/manifest.json")

    page.goto(demo)
    ready()
    expect(el("#score-sheet img")).to_be_visible()
    expect(el("#score-follow")).to_be_checked()
    el("#score-follow").uncheck()
    if el("#score-next").is_enabled():
        el("#score-next").click()
        expect(el("#score-previous")).to_be_enabled()
        el("#score-previous").click()
    el("#score-follow").check()
    el("#score-zoomIn").click()
    expect(el("#score-zoom")).to_have_text("125%")
    requests.clear()
    page.goto(ordinary)
    ready()
    mixer(page)
    no_assets()

    # A valid music manifest with the wrong identity cannot unlock notation.
    page.route("**/manifest.json", lambda route: route.fulfill(json=manifest(2)))
    requests.clear()
    page.goto(demo)
    expect(el("#metadata-status")).to_contain_text("Score demo unavailable")
    mixer(page)
    assert not any(p.endswith("/score-notation.js") for p in requests)
    page.unroute("**/manifest.json")

    # An unavailable viewer must leave the valid demo audio usable.
    page.goto(demo)
    ready()
    expect(el("#score-sheet img")).to_be_visible()
    el("#score-sheet img").dispatch_event("error")
    expect(el("#metadata-status")).to_contain_text("Score unavailable")
    mixer(page)
    expect(el("#score-tempo")).to_be_hidden()
    expect(el("#start")).to_be_enabled()

    page.route("**/score-notation.js", lambda route: route.abort())
    page.goto(demo)
    ready()
    expect(el("#metadata-status")).to_contain_text("Score unavailable")
    mixer(page)
    el("#start").click()
    expect(el("#start")).to_have_attribute("data-state", "playing")
    el("#stop").click()
    assert not errors, errors
    page.close()
    print(fmt, "conditional score checks passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    base = parser.parse_args().url
    assert urlsplit(base).hostname in ("localhost", "127.0.0.1")
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", args=["--mute-audio"])
        for codec in ("wav", "m4a"):
            check(chrome, base, codec)
        chrome.close()
