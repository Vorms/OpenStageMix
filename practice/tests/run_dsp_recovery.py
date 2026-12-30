"""Exercise automatic buffering and recovery with an active stereo processor."""
import argparse
import re
import time

from playwright.sync_api import expect, sync_playwright
from run_bypass_browser import WATCH


def interrupt(page, url, fmt):
    page.add_init_script(WATCH)
    page.goto(f'{url}?test={fmt}&buffer=auto&parallel=8&dsp=1&debug=1')
    el = page.locator
    expect(el('#start')).to_have_attribute('data-state', 'ready', timeout=60000)
    el('#diagnostics summary').click()
    initial = int(re.search(r'buffer=(\d)', el('#diagnostic-status').inner_text())[1])
    el('#rehearsal-panel summary').click()
    el('#tempo-percent').select_option('125')
    el('#pitch-steps').select_option('3')
    el('#tab-mixer').click()
    el('.track-route').first.select_option('left')
    deadline = None

    def intercept(route):
        nonlocal deadline
        if deadline is None and f'/block-{initial:03d}/track-01.' in route.request.url:
            deadline = time.monotonic() + 18
        if deadline is not None and time.monotonic() < deadline:
            route.abort('connectionreset')
        else:
            route.continue_()

    page.route('**/fixtures/**', intercept)
    page.route('**/connectivity.txt*', intercept)
    el('#start').click()
    expect(el('#log')).to_contain_text('Network waiting:', timeout=30000)
    expect(el('#log')).to_contain_text(f'Recovery ready: {initial*5}.000 s.', timeout=60000)
    expect(el('#diagnostic-status')).to_contain_text(f'(auto target {min(initial+1,4)})')
    expect(el('.track-route').first).to_have_value('left')
    expect(el('#diagnostic-status')).to_contain_text('underruns 0')
    expect(el('#log')).to_contain_text('Recovery budget rearmed after 3 s', timeout=20000)
    graph = page.evaluate('graph')
    assert graph['processors'] == 2 and set(graph['rates']) == {1.25}
    el('#stop').click()
    print(fmt, 'resumed at', initial*5, 's with pitch, rate, routing and rearm')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        for fmt in ('m4a', 'wav'):
            page = browser.new_page()
            interrupt(page, args.url, fmt)
            page.close()
        browser.close()
