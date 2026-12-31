# SPDX-License-Identifier: Apache-2.0
"""Matched muted Chrome samples. Pass a Practice baseline directory and fresh log root."""
from pathlib import Path
import json
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.diagnostic_server import ReportStore, make_server


TRACE = """() => {
  const events = window.events = [];
  const mark = (name, t=performance.now(), d=0) => {
    if (events.length < 500) events.push([name, Math.round(t), Math.round(d)]);
  };
  for (const type of ['longtask','resource']) {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) throw Error(type);
    new PerformanceObserver(list => {
      for (const e of list.getEntries()) {
        if (type==='longtask') mark('task',e.startTime,e.duration);
        else if (new URL(e.name).pathname==='/api/diagnostics')
          mark('upload',e.startTime,e.duration);
      }
    }).observe({type,buffered:true});
  }
  addEventListener('resize',()=>mark('resize'));
  addEventListener('click',e=>mark(e.target.id || e.target.tagName),true);
  addEventListener('DOMContentLoaded',()=>{
    new MutationObserver(()=>mark('sheet')).observe(
      document.querySelector('#score-sheet'),{childList:true,subtree:true});
  });
}"""


def sample(pw, root, logs):
    with make_server(("127.0.0.1", 0), ReportStore(logs, root), root) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
            page = browser.new_page(viewport=dict(width=960, height=600))
            page.add_init_script(f"({TRACE})()")
            page.goto(f"http://127.0.0.1:{server.server_port}/blocks.html"
                      "?demo=old-100th&test=m4a&buffer=auto&parallel=8&dsp=1&debug=1")
            start = page.locator("#start")
            expect(start).to_have_attribute("data-state", "ready", timeout=60000)
            start.click()
            zero = page.evaluate("performance.now()")

            def until(seconds):
                page.wait_for_function("t=>performance.now()>=t", arg=zero + seconds * 1000)

            for t in (3, 15):
                until(t)
                page.locator("#score-zoomIn").click()
                page.locator("#tab-mixer").click()
                page.locator("#tab-score").click()
                page.set_viewport_size(dict(width=600, height=960))
                until(t + 2)
                for _ in range(2):
                    page.locator("#rehearsal-panel summary").click()
                page.locator("#score-zoomOut").click()
                page.set_viewport_size(dict(width=960, height=600))
            until(30)
            page.locator("#stop").click()
            until(33)
            events = page.evaluate("events")
            assert len(events) < 500 and any(e[0] == "upload" for e in events)
            print(json.dumps(dict(version=page.locator("#practice-version").text_content(),
                                  chrome=browser.version, zero=round(zero), events=events)))
            browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    baseline, output = (Path(p).resolve() for p in sys.argv[1:])
    output.mkdir()
    with sync_playwright() as playwright:
        for index, tree in enumerate((baseline, ROOT, ROOT, baseline)):
            sample(playwright, tree, output / str(index))
