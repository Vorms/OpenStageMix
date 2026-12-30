"""Verify synchronized score on the isolated Old 100th demo in real Chromium."""
import argparse
from pathlib import Path
import json
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from playwright.sync_api import sync_playwright, expect


def run(url, fixture_format, channel=None):
    parts = urlsplit(url)
    query = [(k,v) for k,v in parse_qsl(parts.query) if k not in ("demo","test","buffer","parallel","debug")]
    query.extend((("demo","old-100th"),("test",fixture_format),("buffer","auto"),("parallel","8"),("debug","1")))
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=channel)
        try:
            page = browser.new_page()
            paths=[]
            page.on("request",lambda request: paths.append(request.url))
            page.goto(urlunsplit(parts._replace(query=urlencode(query))))
            version=json.loads((Path(__file__).resolve().parents[1]/"package.json").read_text())["version"]
            expect(page.locator("#practice-version")).to_have_text(f"Practice v{version}")
            expect(page.locator("#start")).to_have_attribute("data-state","ready",timeout=60000)
            expect(page.locator("#metadata-status")).to_contain_text("Old 100th demonstration")
            expect(page.locator("#score-panel")).to_be_visible()
            expect(page.locator("#mixer-panel")).to_be_hidden()
            expect(page.locator("#score-follow")).to_be_checked()
            expect(page.locator("#score-highlight")).to_be_visible(timeout=10000)
            expect(page.locator("#score-sheet")).to_have_attribute("data-start-system","0")
            expect(page.locator("#score-tempo")).to_have_text("♩ = 120 BPM")
            base_columns=int(page.locator("#score-sheet").get_attribute("data-notes-per-line"))
            base_width=int(page.locator("#score-sheet").get_attribute("data-layout-width"))
            page.locator("#expand-view").click()
            expect(page.locator("#expand-view")).to_have_attribute("aria-pressed","true")
            expect(page.locator("#start")).to_be_visible()
            page.locator("#expand-view").click()
            expect(page.locator("#expand-view")).to_have_attribute("aria-pressed","false")
            page.locator("#diagnostics summary").click()
            page.locator("#start").click()
            expect(page.locator("#start")).to_have_attribute("data-state","playing")
            # Full playback with natural page turn (24 s) and a zoom change.
            page.locator("#score-zoomIn").click()
            page.locator("#tab-mixer").click()
            expect(page.locator("#score-panel")).to_be_hidden()
            expect(page.locator("#progress")).to_be_visible()
            # Keep the same DOM controls while the score catches up in the background.
            stereo = page.locator(".track-route").first.is_enabled()
            if stereo:
                page.locator(".track-route").first.select_option("left")
            mute = page.locator("#tracks input[type=checkbox]").first
            mute.check()
            page.locator("#tab-score").click()
            expect(page.locator("#score-zoom")).to_have_text("125%")
            expect(page.locator("#start")).to_have_attribute("data-state","playing")
            page.locator("#tab-mixer").click()
            expect(mute).to_be_checked()
            if stereo:
                expect(page.locator(".track-route").first).to_have_value("left")
            mute.uncheck()
            # Stay in the mixer across the natural page boundary.
            page.wait_for_function("Number(document.getElementById('progress').value) >= 25",timeout=35000)
            page.locator("#tab-score").click()
            expect(page.locator("#score-highlight")).to_be_visible(timeout=10000)
            expect(page.locator("#score-highlight")).to_be_visible(timeout=10000)
            expect(page.locator("#status")).to_contain_text("ended",timeout=40000)
            expect(page.locator("#diagnostic-status")).to_contain_text("10 blocks complete")
            expect(page.locator("#diagnostic-status")).to_contain_text("underruns 0")
            expect(page.locator("#score-highlight")).to_be_hidden()
            assert any("/fixtures/score-demo/" in path for path in paths)
            assert not any("/fixtures/blocks" in path for path in paths)

            # Zoom below 100% and retain it across a page reload.
            for _ in range(3):
                page.locator("#score-zoomOut").click()
            expect(page.locator("#score-zoom")).to_have_text("75%")
            assert int(page.locator("#score-sheet").get_attribute("data-notes-per-line"))>base_columns
            assert int(page.locator("#score-sheet").get_attribute("data-layout-width"))==base_width
            page.reload()
            expect(page.locator("#start")).to_have_attribute("data-state","ready",timeout=60000)
            expect(page.locator("#score-zoom")).to_have_text("75%")
            assert int(page.locator("#score-sheet").get_attribute("data-notes-per-line"))>base_columns
            assert int(page.locator("#score-sheet").get_attribute("data-layout-width"))==base_width
            page.locator("#diagnostics summary").click()
            page.locator("#start").click()
            expect(page.locator("#start")).to_have_attribute("data-state","playing")
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state","paused")
            def seek(seconds):
                page.locator("#progress").evaluate("""(el, t) => {
                    el.value=t; el.dispatchEvent(new Event('input')); el.dispatchEvent(new Event('change'));
                }""",seconds)
                expect(page.locator("#log")).to_contain_text(f"Seek ready: {seconds:.3f} s.",timeout=30000)
                expect(page.locator("#score-highlight")).to_be_visible(timeout=10000)
                expect(page.locator("#start")).to_have_attribute("data-state","paused")
            seek(38)
            style=page.locator("#score-highlight").get_attribute("style")
            page.wait_for_timeout(1500)
            assert page.locator("#score-highlight").get_attribute("style")==style
            # Tap a mapped note at the displayed zoom; use real pointer
            # coordinates and verify that the existing seek kept audio paused.
            def tap_note(seconds):
                cue = page.evaluate("""async (seconds) => {
                    const {SCORE_MAP}=await import('./src/score-map.js');
                    const {groupRect,layoutForNote}=await import('./src/score-layout.js');
                    const cue=SCORE_MAP.cues.find(c=>c.start===seconds*SCORE_MAP.sampleRate);
                    const sheet=document.getElementById('score-sheet');
                    const zoom=parseInt(document.getElementById('score-zoom').textContent);
                    const count=Number(sheet.dataset.systemCount);
                    const group=layoutForNote(0,zoom,Number(sheet.dataset.layoutWidth),count*130*zoom/100+1);
                    return groupRect({...group,start:Number(sheet.dataset.startSystem),count},cue);
                }""", seconds)
                img=page.locator("#score-viewport img")
                expect(img).to_be_visible(timeout=10000)
                bounds=img.bounding_box()
                x,y,w,h=cue
                img.click(position={"x":(x+w/2)*bounds["width"],"y":(y+h/2)*bounds["height"]})
                expect(page.locator("#log")).to_contain_text(f"Seek ready: {seconds:.3f} s.",timeout=30000)
                expect(page.locator("#start")).to_have_attribute("data-state","paused")
                assert float(page.locator("#progress").evaluate("(el) => el.value"))==seconds
            tap_note(39)
            for _ in range(3):
                page.locator("#score-zoomIn").click()
            expect(page.locator("#score-zoom")).to_have_text("125%")
            page.locator("#score-follow").uncheck()
            while page.locator("#score-previous").is_enabled():
                page.locator("#score-previous").click()
            tap_note(2)
            page.locator("#score-follow").check()
            expect(page.locator("#score-highlight")).to_be_visible(timeout=10000)
            seek(5)
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state","playing")
            page.locator("#stop").click()
            print(f"Chromium {browser.version}: {fixture_format} full playback, page turn, zoom, pause and bidirectional seek passed.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",required=True,help="Local blocks.html URL with score demo prepared")
    parser.add_argument("--format",choices=("wav","m4a"),default="m4a")
    parser.add_argument("--channel",default=None)
    args=parser.parse_args()
    run(args.url,args.format,args.channel)
