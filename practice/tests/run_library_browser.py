"""Use only the existing synthetic bundle documented in TEST_PLAN."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Thread
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from library_server import make_server


def prepare(root, source):
    for title in ('Prepared', 'Legacy', 'Broken'):
        entry = root/title
        entry.mkdir()
        song = dict(version=1, published=True, id=str(uuid4()), title=title, artist='Synthetic')
        if title == 'Prepared':
            song['analysis_sha256'] = hashlib.sha256((source/'audio-analysis.json').read_bytes()).hexdigest()
        (entry/'song.json').write_text(json.dumps(song))
        if title == 'Broken':
            (entry/'bundle').mkdir()
            (entry/'bundle/manifest.json').write_text('{}')
            continue
        bundle = entry/'bundle'
        shutil.copytree(source, bundle)
        if title == 'Legacy':
            (bundle/'audio-analysis.json').unlink()
            for path in bundle.rglob('manifest.json'):
                data = json.loads(path.read_bytes())
                data['tracks'][0].update(name='Alternate', source_filename='Alternate.wav')
                path.write_text(json.dumps(data))


def check(browser, url):
    page = browser.new_page()
    page.goto(url)
    expect(page.locator('li')).to_have_count(2)
    for title, db in [('Prepared','0'), ('Legacy','-30.1'), ('Prepared','0')]:
        page.get_by_text(title, exact=False).click()
        expect(page.locator('#start')).to_have_attribute('data-state','ready',timeout=30000)
        expect(page.locator('#master-panel input')).to_have_value(db)
        expect(page.locator('#tab-score')).to_be_hidden()
        expect(page.locator('#loop-tools')).to_be_hidden()
        expect(page.locator('#loop-panel')).to_be_hidden()
        expect(page.locator('#tracks')).to_contain_text('Alternate' if title=='Legacy' else '1 ')
        if title=='Prepared':
            expect(page.locator('#tracks')).not_to_contain_text('Alternate')
        expect(page.locator('#guard-status')).to_have_text('Protected')
        page.locator('#start').click()
        page.wait_for_function("document.querySelector('#master-panel meter').value > -60")
        if title == 'Prepared':
            badge = page.locator('#guard-status')
            page.locator('.channel-level input').first.evaluate(
                "(el)=>{el.value=1;el.dispatchEvent(new Event('input'))}")
            expect(badge).to_contain_text('LIMIT')
            page.locator('.channel-level button').first.click()
            page.wait_for_timeout(1500)
            expect(badge).to_contain_text('LIMIT', timeout=200)
            expect(badge).to_have_text('Protected', timeout=2500)
        page.locator('#stop').click()
        page.get_by_role('link',name='Library').click()
    print('Protected selection and reload passed')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root, cache = base/'library', base/'cache'
        root.mkdir()
        cache.mkdir()
        prepare(root, Path(sys.argv[1]))
        with make_server(root, cache, base/'logs', 0) as server, sync_playwright() as pw:
            # An edit after discovery cannot affect this running revision.
            (root/'Prepared/bundle/blocks/manifest.json').write_text('{}')
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                with pw.chromium.launch(channel='chrome',args=['--mute-audio']) as browser:
                    check(browser, f'http://127.0.0.1:{server.server_port}/')
            finally:
                server.shutdown()
