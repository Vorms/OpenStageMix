"""Real-time browser test for the separate block POC (requires Playwright)."""
import argparse
import json
import time
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from playwright.sync_api import sync_playwright, expect


def run(url, blocks, fixture_format="wav", channel=None, send_report=False, buffer=2, parallel=1, late_return=False):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        try:
            page = browser.new_page()
            parts = urlsplit(url)
            query = [(key,value) for key,value in parse_qsl(parts.query)
                     if key not in ("test","buffer","parallel","debug")]
            query.extend((("test",fixture_format),("buffer",str(buffer)),("parallel",str(parallel))))
            page.goto(urlunsplit(parts._replace(query=urlencode(query))))
            expect(page.locator("#diagnostics")).to_be_hidden()
            query.append(("debug","1"))
            page.goto(urlunsplit(parts._replace(query=urlencode(query))))
            expect(page.locator("#diagnostics")).to_be_visible()
            version = json.loads((Path(__file__).resolve().parents[1] / "package.json").read_text())["version"]
            label = f"Practice v{version}"
            expect(page.locator("#practice-version")).to_have_text(label)
            expect(page.locator("#diagnostics")).not_to_have_attribute("open", "")
            stereo = page.evaluate("""async () => {
                const {checkStereoOutput} = await import('./tests/stereo-browser.js');
                return await checkStereoOutput();
            }""")
            print("Offline stereo routing:", stereo)
            def wait_ready():
                expect(page.locator("#start")).to_have_attribute("data-state", "ready", timeout=60000)
                expect(page.locator("#start")).to_be_enabled()
                assert float(page.locator("#progress").evaluate("(el) => el.value")) == 0

            def prepare_and_play():
                expect(page.locator("#start")).to_be_enabled(timeout=60000)
                page.locator("#start").click() # Prepare again after end/stop
                wait_ready()
                page.locator("#tab-mixer").click()
                if page.locator(".track-route").first.is_enabled():
                    page.locator(".track-route").first.select_option("left")
                page.locator("#start").click()

            wait_ready()
            page.wait_for_timeout(800)
            assert float(page.locator("#progress").evaluate("(el) => el.value")) == 0
            page.locator("#diagnostics summary").click()
            page.locator("#audio-diagnostics").check()
            wait_ready()
            page.locator("#duration").select_option(str(blocks))
            wait_ready()
            expect(page.locator("#score-panel")).to_be_visible()
            expect(page.locator("#mixer-panel")).to_be_hidden()
            page.locator("#tab-mixer").click()
            expect(page.locator(".track-route")).to_have_count(16)
            expect(page.locator(".track-route").first).to_have_value("centre")
            stereo_enabled=page.locator(".track-route").first.is_enabled()
            if stereo_enabled:
                page.locator(".track-route").first.select_option("left")
                page.locator(".track-route").nth(1).select_option("right")
            page.locator("#start").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing", timeout=30000)
            expect(page.locator("#log")).to_contain_text(label)
            if fixture_format == "m4a":
                expect(page.locator("#log")).to_contain_text("M4A alignment probe passed")
            expect(page.locator("#tracks .track")).to_have_count(16)
            # Score navigation is an independent UI action during playback.
            expect(page.locator("#score-panel")).to_be_hidden()
            page.locator("#tab-score").click()
            expect(page.locator("#score-panel")).to_be_visible()
            expect(page.locator("#score-viewport img")).to_be_visible(timeout=10000)
            expect(page.locator("#score-sheet")).to_have_attribute("data-start-system","0")
            if page.locator("#score-next").is_enabled():
                page.locator("#score-next").click()
                assert int(page.locator("#score-sheet").get_attribute("data-start-system"))>0
            expect(page.locator("#score-viewport img")).to_be_visible(timeout=10000)
            page.locator("#score-zoomIn").click()
            expect(page.locator("#score-zoom")).to_have_text("125%")
            if page.locator("#score-previous").is_enabled():
                page.locator("#score-previous").click()
            expect(page.locator("#score-viewport img")).to_be_visible(timeout=10000)
            page.locator("#tab-mixer").click()
            expect(page.locator("#score-panel")).to_be_hidden()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing")
            page.locator("#tracks input[type=checkbox]").first.check()
            page.locator("#tracks input[type=checkbox]").first.uncheck()
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "paused")
            if stereo_enabled:
                expect(page.locator(".track-route").first).to_have_value("left")
                expect(page.locator(".track-route").nth(1)).to_have_value("right")
            position = page.locator("#progress").evaluate("(el) => el.value")
            page.wait_for_timeout(1200)
            assert page.locator("#progress").evaluate("(el) => el.value") == position
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing")
            expect(page.locator("#startup-progress")).to_be_hidden()
            expect(page.locator("#status")).to_contain_text("ended", timeout=(blocks*5+30)*1000)
            expect(page.locator("#diagnostic-status")).to_contain_text(f"{blocks} blocks complete")
            expect(page.locator("#diagnostic-status")).to_contain_text(f"peak reserved {buffer*16*240000*4/1048576:.2f} MiB")
            expect(page.locator("#diagnostic-status")).to_contain_text("underruns 0")
            expect(page.locator("#start")).to_be_enabled()
            expect(page.locator("#log")).to_contain_text("decoded PCM")
            expect(page.locator("#log")).to_contain_text("Mix probe:")
            if send_report:
                expect(page.locator("#report-status")).to_contain_text("Saved on server:", timeout=20000)
                print(page.locator("#report-status").inner_text())
            print("Chromium", browser.version, ":", page.locator("#diagnostic-status").inner_text())
            # Seek to a partial final block while paused. The clock and
            # slider remain at the requested position until explicit Resume.
            prepare_and_play()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing", timeout=30000)
            page.locator("#pause").click()
            expect(page.locator("#start")).to_have_attribute("data-state", "paused")
            target = blocks*5-2.5
            page.locator("#progress").evaluate("""(el, seconds) => {
                el.value=seconds;
                el.dispatchEvent(new Event('input'));
                el.dispatchEvent(new Event('change'));
            }""", target)
            expect(page.locator("#log")).to_contain_text(f"Seek ready: {target:.3f} s.", timeout=30000)
            if stereo_enabled:
                expect(page.locator(".track-route").first).to_have_value("left")
            expect(page.locator("#start")).to_have_attribute("data-state", "paused")
            page.wait_for_timeout(600)
            assert float(page.locator("#progress").evaluate("(el) => el.value")) == target
            page.locator("#pause").click()
            expect(page.locator("#status")).to_contain_text("ended", timeout=15000)
            expect(page.locator("#log")).to_contain_text("Playback reached end after seek.")
            expect(page.locator("#diagnostic-status")).to_contain_text("underruns 0")
            expect(page.locator("#start")).to_be_enabled()
            # Simulate actual server unavailability (not only one failed track)
            # long enough to drain even the four-block configuration. Both
            # probe methods fail until the outage expires.
            directory = "blocks-m4a" if fixture_format == "m4a" else "blocks"
            trigger = f"/{directory}/block-{buffer:03d}/track-01.{fixture_format}"
            offline_until = 0.0
            arm = True
            delayed = set()
            duration = 57 if late_return else 18

            def audio_outage(route):
                nonlocal offline_until, arm
                now = time.monotonic()
                if arm and trigger in route.request.url:
                    offline_until = now + duration
                    arm = False
                if now < offline_until:
                    route.abort("connectionreset")
                else:
                    if late_return and offline_until>0 and "/track-01." in route.request.url:
                        key = route.request.url.split("/track-01.")[0]
                        if key not in delayed and len(delayed)<3:
                            delayed.add(key)
                            time.sleep(1.3)
                    route.continue_()

            def probe_outage(route):
                if time.monotonic() < offline_until:
                    route.abort("connectionreset")
                else:
                    route.continue_()

            page.route("**/fixtures/**", audio_outage)
            page.route("**/connectivity.txt*", probe_outage)
            prepare_and_play()
            expect(page.locator("#start")).to_have_attribute("data-state", "playing", timeout=30000)
            expect(page.locator("#log")).to_contain_text("Network waiting:", timeout=30000)
            expect(page.locator("#log")).to_contain_text("Network buffer exhausted at", timeout=30000)
            expect(page.locator("#diagnostic-status")).to_contain_text("recoveries 1/1", timeout=85000)
            expect(page.locator("#log")).to_contain_text("Recovery budget rearmed after 3 s", timeout=20000)
            arm = True
            page.locator("#progress").evaluate("""(el) => {
                el.value=0;
                el.dispatchEvent(new Event('input'));
                el.dispatchEvent(new Event('change'));
            }""")
            expect(page.locator("#log")).to_contain_text("Seek ready: 0.000 s.", timeout=30000)
            expect(page.locator("#diagnostic-status")).to_contain_text("recoveries 2/2", timeout=85000)
            if stereo_enabled:
                expect(page.locator(".track-route").first).to_have_value("left")
            expect(page.locator("#diagnostic-status")).to_contain_text("drains 2")
            page.locator("#stop").click()
            expect(page.locator("#start")).to_be_enabled()
            if late_return:
                # Expire discovery with a persistent outage, then restore and
                # explicitly reconnect at the drained boundary.
                duration = 65
                arm = True
                offline_until = 0.0
                prepare_and_play()
                expect(page.locator("#status")).to_contain_text("Network recovery timed out during discovery", timeout=85000)
                position = float(page.locator("#progress").evaluate("(el) => el.value"))
                assert position == buffer*5
                offline_until = 0.0
                expect(page.locator("#reconnect")).to_be_enabled(timeout=30000)
                page.locator("#reconnect").click()
                expect(page.locator("#log")).to_contain_text(f"Recovery ready: {position:.3f} s.", timeout=30000)
                expect(page.locator("#start")).to_have_attribute("data-state","playing")
                if stereo_enabled:
                    expect(page.locator(".track-route").first).to_have_value("left")
                page.locator("#stop").click()
                expect(page.locator("#start")).to_be_enabled()
                print("Manual reconnect after discovery deadline passed.")
            page.unroute("**/fixtures/**", audio_outage)
            page.unroute("**/connectivity.txt*", probe_outage)
            print(f"Two {57 if late_return else 18}-second network outage simulations passed; no physical speaker measurement.")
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
    parser.add_argument("--buffer",type=int,choices=(2,3,4),default=2)
    parser.add_argument("--parallel",type=int,choices=(1,2,4,8),default=1)
    parser.add_argument("--channel", help="Installed browser channel, e.g. chrome for AAC support")
    parser.add_argument("--late-return", action="store_true", help="Inject two 57-second outages (optional longer scenario)")
    parser.add_argument("--send-report", action="store_true", help="Explicitly save test report to a running diagnostic server (requires --url)")
    args = parser.parse_args()
    if args.send_report and not args.url:
        parser.error("--send-report requires --url to an explicit local diagnostic server")
    if args.url:
        run(args.url, args.blocks, args.format, args.channel, args.send_report,args.buffer,args.parallel,args.late_return)
    else:
        root = Path(__file__).resolve().parents[1]
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                    partial(SimpleHTTPRequestHandler, directory=str(root)))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/blocks.html", args.blocks, args.format, args.channel,buffer=args.buffer,parallel=args.parallel,late_return=args.late_return)
        finally:
            server.shutdown()
            server.server_close()

