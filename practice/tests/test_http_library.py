# SPDX-License-Identifier: Apache-2.0
"""Synthetic static publisher and same-origin backend, loopback only."""
import hashlib
import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from uuid import uuid4

from test_diagnostic_server import sample

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from http_library import GIB, Remote, Source, sha
from library_server import discover, endpoint, grid, serve


def encode(obj):
    return json.dumps(obj).encode()


def fixture(compact=None):
    wav = b'RIFF'+bytes(480040)
    aac = b'0000ftyp'
    m = dict(block_count=2, schema_version=2, sample_rate=48000, channels=1,
             block_seconds=5, duration_seconds=10, source_frames=480000,
             played_source_frames=480000, source_track_count=1,
             tracks=[dict(number=i, silent=i > 1, name='tone',
                          source_filename='tone.wav' if i == 1 else None) for i in range(1, 17)],
             formats=dict(wav=dict(directory='blocks', bytes=len(wav)*32),
                          m4a=dict(directory='blocks-m4a', bytes_including_probe=len(aac)*33)))
    if compact:
        ids = [str(uuid4()) for _ in range(compact)]
        m.update(schema_version=3, source_track_count=compact,
                 tracks=[dict(m['tracks'][0], number=i+1, id=k) for i,k in enumerate(ids)])
        m['formats']['wav']['bytes'] = len(wav)*2*compact
        m['formats']['m4a']['bytes_including_probe'] = len(aac)*(2*compact+1)
    files = {}
    digest = hashlib.sha256()
    for name in sorted(grid(m)):
        data = encode(m) if name.endswith('.json') else wav if name.endswith('.wav') else aac
        files['/root/item/bundle/'+name] = data
        digest.update(name.encode()+b'\0'+hashlib.sha256(data).digest())
    analysis = dict(bundle_sha256=digest.hexdigest())
    if compact:
        analysis.update(schema_version=2, preprocessor_version='0.0.41', mode='common_gain',
                        verified=True, gain_applied=True, recommended_playback_gain_db=0,
                        total_slots=compact, track_ids=ids, sample_rate=48000, grid_frames=480000,
                        source_frames=480000, reference_gains_db=[0]*compact, roles=['music']*compact,
                        outputs={fmt: dict(tracks=[{}]*compact) for fmt in ('wav', 'm4a')})
    report = encode(analysis)
    files['/root/item/bundle/audio-analysis.json'] = report
    song = dict(id=str(uuid4()), revision='v1', version=1, published=True,
                title='A & B', analysis_sha256=sha(report))
    return files, song, digest.hexdigest()


class LibraryHTTP(unittest.TestCase):
    def start(self, server):
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root/'cache'
        self.files, self.song, self.digest = fixture()
        self.calls = []
        files, calls = self.files, self.calls

        class Publisher(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                calls.append(self.path)
                data = files.get(self.path)
                if data is None:
                    self.send_response(302)
                    self.send_header('Location', '/outside')
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(data) or 1))
                self.end_headers()
                self.wfile.write(data)

        port = self.start(HTTPServer(('127.0.0.1', 0), Publisher)).server_port
        self.source = Source(f'http://127.0.0.1:{port}/root/', '127.0.0.1', True)

    def open(self, budget=GIB, duplicate=False, **changes):
        raw = encode(self.song)
        self.files['/root/item/song.json'] = raw
        row = dict(id=self.song['id'], revision=self.song['revision'], path='item',
                   song_sha256=sha(raw), bundle_sha256=self.digest)
        row.update(changes)
        self.files['/root/index.json'] = encode(dict(version=1, songs=[row]*(2 if duplicate else 1)))
        remote = Remote(self.source, self.cache, budget)
        return remote, next(iter(remote.entries))

    def test_cache_and_local(self):
        remote, page = self.open()
        self.assertEqual(len(self.calls), 2)
        self.assertIn(b'A &amp; B', remote.routes['/'])
        self.assertTrue(remote.activate(page, remote.routes))
        self.assertIn(self.digest.encode(), remote.routes[page])
        self.calls.clear()
        remote, page = self.open()
        self.assertTrue(remote.activate(page, remote.routes))
        self.assertEqual(len(self.calls), 2)
        self.song['revision'] = 'v2'
        del self.song['analysis_sha256']
        remote, page = self.open()
        self.assertTrue(remote.activate(page, remote.routes))
        self.assertGreater(len(self.calls), 2)
        self.assertIn(b'name="practice-activation" content=""', remote.routes[page])
        self.assertEqual(len(list(self.cache.iterdir())), 2)
        published = self.root/'published'
        for path, data in self.files.items():
            dest = published/path.removeprefix('/root/')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        local_cache = self.root/'local'
        local_cache.mkdir()
        self.assertIn(b'A &amp; B', discover(published, local_cache)['/'])

    def test_busy_and_corrupt_cache(self):
        remote, page = self.open()
        with remote.lock:
            self.assertFalse(remote.activate(page, remote.routes))
        self.assertTrue(remote.activate(page, remote.routes))
        track = next(self.cache.rglob('*.wav'))
        with track.open('r+b') as stream:
            stream.seek(100)
            stream.write(b'x')
        remote, page = self.open()
        self.assertFalse(remote.activate(page, remote.routes))
        self.assertNotIn(page, remote.routes)

    def test_invalid_catalogue_and_scope(self):
        for options in [dict(duplicate=True), dict(song_sha256='0'*64), dict(revision='old'),
                        *(dict(path=p) for p in ('../item', '/a', '%2e%2e', 'a\\b', 'https://x'))]:
            with self.assertRaises(ValueError):
                self.open(**options)
        with self.assertRaises(ValueError):
            Source(self.source.base, '127.0.0.1')
        with self.assertRaises(ValueError):
            Source('http://example.test/', '192.0.2.1', True)
        self.assertTrue(Source('https://example.test/', '192.0.2.1').context.check_hostname)

    def test_no_partial_publication(self):
        for options in [dict(budget=20), dict(bundle_sha256='0'*64)]:
            remote, page = self.open(**options)
            self.assertFalse(remote.activate(page, remote.routes))
            self.assertNotIn(page, remote.routes)
        self.files['/root/item/bundle/audio-analysis.json'] = b'{}'
        remote, page = self.open()
        self.assertFalse(remote.activate(page, remote.routes))
        path = '/root/item/bundle/manifest.json'
        self.files[path] = b''
        remote, page = self.open()
        self.assertFalse(remote.activate(page, remote.routes))
        del self.files[path]
        remote, page = self.open()
        self.assertFalse(remote.activate(page, remote.routes))
        self.assertNotIn('/outside', self.calls)
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_proxy(self):
        remote, page = self.open()
        host = 'practice.example.test'
        origin = 'https://'+host
        with self.assertRaises(ValueError):
            endpoint('0.0.0.0', origin, '127.0.0.1')
        server = self.start(serve(remote.routes, self.root/'logs', 0, remote=remote,
                                  origin=origin, proxy='127.0.0.1'))

        def request(path, extra=(), post=False):
            conn = http.client.HTTPConnection(*server.server_address, timeout=8)
            try:
                conn.putrequest('POST' if post else 'GET', path, skip_host=True)
                conn.putheader('Host', host)
                for key, value in extra:
                    conn.putheader(key, value)
                body = encode(sample()) if post else b''
                conn.putheader('Content-Type', 'application/json')
                conn.putheader('Content-Length', str(len(body)))
                conn.endheaders(body)
                with conn.getresponse() as response:
                    response.read()
                    return response.status
            finally:
                conn.close()

        self.assertEqual(request(page), 202)
        remote.worker.join(timeout=8)
        self.assertFalse(remote.worker.is_alive())
        self.assertEqual(request(page), 200)
        prefix = page.removesuffix('blocks.html')
        self.assertEqual(request(prefix+'src/version.js'), 200)
        api = prefix+'api/diagnostics'
        self.assertEqual(request(api, [('Origin', origin)], True), 201)
        self.assertEqual(request(api, post=True), 403)
        for headers in [[('Host', host)], [('Origin', origin)]*2, [('Origin', 'http://'+host)],
                        [('Forwarded', 'proto=https')], [('X-Forwarded-Host', host)]]:
            self.assertEqual(request('/', headers), 403)
        server.proxy = '127.0.0.2'
        self.assertEqual(request('/'), 403)
