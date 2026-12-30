"""Score space, native disclosure and independent client controls."""
import argparse
from playwright.sync_api import expect, sync_playwright


def check_layout(page, url):
    page.goto(url+'?demo=old-100th&dsp=1&test=wav&parallel=8&buffer=auto')
    el = page.locator
    expect(el('#start')).to_have_attribute('data-state', 'ready', timeout=60000)
    expect(el('#tempo-percent')).to_be_hidden()
    expect(el('#rehearsal-values')).to_have_text('100% · 0 st')
    for width, height in [(360,640),(640,360),(600,960),(960,600),
                          (768,1024),(1024,768),(1366,768),(900,1440),(1440,900)]:
        page.set_viewport_size(dict(width=width, height=height))
        page.wait_for_function("""() => {
          const sheet=document.querySelector('#score-sheet');
          return +sheet.dataset.layoutWidth===sheet.parentElement.clientWidth &&
            sheet.querySelector('img')?.complete;
        }""")
        expect(el('#score-highlight')).to_be_visible()
        y = el('#score-viewport').bounding_box()['y']
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert y + 130 <= height, (width, height, y)
        assert y < (300 if width < 650 else 200), (width, height, y)
        assert el('#score-sheet img').bounding_box()['width'] == el('#score-viewport').bounding_box()['width']
        print(width, height, round(y), el('#score-sheet').get_attribute('data-system-count'))
    page.set_viewport_size(dict(width=960, height=600))
    el('#rehearsal-panel summary').focus()
    page.keyboard.press('Enter')
    el('#tempo-percent').select_option('75')
    el('#pitch-steps').select_option('2')
    el('#rehearsal-panel summary').tap()
    expect(el('#rehearsal-values')).to_have_text('75% · +2 st')
    expect(el('#score-tempo')).to_contain_text('90 BPM')
    el('#start').tap()
    expect(el('#start')).to_have_attribute('data-state','playing')
    el('#tab-mixer').tap()
    el('#rehearsal-panel summary').tap()
    expect(el('#pitch-steps')).to_be_disabled()
    expect(el('#normal-speed')).to_be_disabled()
    el('#rehearsal-panel summary').tap()
    el('#tab-score').tap()
    expect(el('#score-highlight')).to_be_visible()
    el('#stop').tap()


def check_pending_report(page, url):
    page.goto(url+'?demo=old-100th&test=m4a&parallel=8&buffer=auto')
    start = page.locator('#start')
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)
    start.click()
    expect(start).to_have_attribute('data-state', 'playing')
    page.wait_for_timeout(1800)
    held = []
    page.route('**/api/diagnostics', lambda route: held.append(route))
    # Observe the same event turn, before the next 250 ms UI refresh.
    with page.expect_request('**/api/diagnostics'):
        disabled = page.evaluate("""() => {
          document.querySelector('#stop').click();
          return document.querySelector('#start').disabled;
        }""")
    try:
        assert disabled, 'Prepare again must be disabled immediately after Stop during upload'
        expect(start).to_be_disabled()
    finally:
        for request in held:
            request.continue_()
        page.unroute('**/api/diagnostics')
    expect(start).to_be_enabled(timeout=15000)
    start.click()
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)


def check_clients(browser, url):
    # Default automatic format policy. Isolated sessions share no local storage.
    pages = [browser.new_page() for _ in range(5)]
    for page in pages:
        page.goto(url+'?demo=old-100th')
    for i, page in enumerate(pages):
        el = page.locator
        expect(el('#start')).to_have_attribute('data-state','ready', timeout=60000)
        expect(el('#rehearsal-panel')).to_be_hidden()
        expect(el('#diagnostics')).to_be_hidden()
        if i == 0:
            el('#score-zoomOut').click()
        el('#tab-mixer').click()
        if i == 0:
            el('#tracks input[type=checkbox]').first.check()
            el('.track-route').first.select_option('left')
        el('#start').click()
    for i, page in enumerate(pages):
        el = page.locator
        expect(el('#start')).to_have_attribute('data-state','playing')
        assert el('#tracks input[type=checkbox]').first.is_checked() == (i == 0)
        expect(el('.track-route').first).to_have_value('left' if i == 0 else 'centre')
        el('#tab-score').click()
        expect(el('#score-zoom')).to_have_text('90%' if i == 0 else '100%')
    for page in pages:
        page.locator('#stop').click()
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    base = parser.parse_args().url
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        page = browser.new_page(has_touch=True)
        check_layout(page, base)
        page.close()
        page = browser.new_page()
        check_pending_report(page, base)
        page.close()
        check_clients(browser, base)
        browser.close()
        print('Compact layout, panel and five independent contexts passed.')
