"""Loopback only. Pass the output of prepare_compact_smoke.py."""
import re
from pathlib import Path
import sys
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from library_server import make_server


def check(page, url):
    page.add_init_script("""const decode=BaseAudioContext.prototype.decodeAudioData;
        window.decodes=0;
        BaseAudioContext.prototype.decodeAudioData=function(...args){
          window.decodes++;
          return decode.apply(this,args);
        };""")
    page.on('pageerror', lambda e: print(str(e)[:130],flush=True))
    page.on('requestfailed', lambda r: print(r.url.split('/')[-1], r.failure,flush=True))
    files = []
    page.on('request', lambda r: files.append(r.url) if r.url.endswith(('.wav', '.m4a')) else None)
    el = page.locator

    def ready(n):
        expect(el('#start')).to_have_attribute('data-state', 'ready', timeout=30000)
        expect(el('#tracks .track')).to_have_count(n)
        expect(el('#reset-mix')).to_be_visible()
        expect(el('#loop-tools')).to_be_visible()
        assert page.evaluate('window.decodes') == len(files) == 2*n, (n,len(files),page.evaluate('window.decodes'))
        assert all(path.endswith('.wav') for path in files)
        files.clear()

    for n in (1,16,3):
        page.goto(url)
        el("li a").filter(has_text=re.compile("Test "+str(n)+"$")).click()
        ready(n)
    level = el('#tracks input[type=range]').first
    pan = el('.track-route').first
    boxes = el('#tracks input[type=checkbox]')
    level.fill('0.27')
    pan.fill('37')
    boxes.first.check()
    boxes.nth(3).check()
    el('#master-level').fill('-8')
    page.reload()
    ready(3)
    expect(pan).to_have_value('37')
    page.goto('about:blank')
    yield
    page.goto(url)
    expect(el('li a').first).to_contain_text('Last opened')
    el('li a').first.click()
    ready(3)
    expect(level).to_have_value('0.27')
    expect(pan).to_have_value('37')
    expect(boxes.first).to_be_checked()
    expect(boxes.nth(3)).not_to_be_checked()
    expect(el('#master-level')).to_have_value('-8')
    el('h1 a').click()
    expect(el('li a').first).to_contain_text('Last opened')
    el('li a').filter(has_text='Test 16').click()
    ready(16)
    expect(pan).to_have_value('0')
    page.goto(url)
    el('li a').filter(has_text='Test 3').click()
    ready(3)
    expect(pan).to_have_value('37')
    page.goto(url)
    page.evaluate('''const k='practice.preferences.v1', p=JSON.parse(localStorage.getItem(k));
      p.last.key=p.last.key.split(':')[0]+':missing';localStorage.setItem(k,JSON.stringify(p))''')
    page.reload()
    expect(el('li a').first).not_to_contain_text('Last opened')
    el('li a').filter(has_text='Test 3').click()
    ready(3)
    el('#reset-mix').click()
    page.reload()
    ready(3)
    expect(pan).to_have_value('0')
    expect(boxes.first).not_to_be_checked()
    page.evaluate("localStorage.setItem('practice.preferences.v1','{')")
    page.reload()
    ready(3)
    page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error()}})")
    page.reload()
    ready(3)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        root = Path(tmp)
        browser = pw.chromium.launch(channel='chrome', args=['--mute-audio'])
        page = browser.new_page(viewport={'width':390,'height':844})
        port = 0
        for name in ('first','restart'):
            cache = root/name
            cache.mkdir()
            with make_server(Path(sys.argv[1])/'entries', cache, root/'logs', port) as server:
                Thread(target=server.serve_forever, daemon=True).start()
                try:
                    if not port:
                        port = server.server_port
                        checks = check(page, f'http://127.0.0.1:{port}/')
                        next(checks)
                    else:
                        assert next(checks, 'done') == 'done'
                finally:
                    server.shutdown()
        browser.close()
        print('Compact browser checks passed')
