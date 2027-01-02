# SPDX-License-Identifier: Apache-2.0
"""Loopback only. No external accounts, OS trust changes or stored credentials."""
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import tempfile
from threading import Thread
import time
import unittest

from test_http_library import encode, fixture
from http_library import GIB, Nextcloud, Remote, Source, sha

IP = '127.0.0.1'
PREFIX = '/cloud/remote.php/dav/files/reader%20%C3%A9/Group/Set%20%C3%A9/'


class NextcloudTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.cache = root/'cache'
        self.cert = root/'cert.pem'
        key = root/'key.pem'
        openssl = shutil.which('openssl') or 'C:/Program Files/Git/usr/bin/openssl.exe'
        subprocess.run([openssl, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-subj', '/CN=storage.test', '-addext', 'subjectAltName=DNS:storage.test',
                        '-keyout', key, '-out', self.cert], check=True, stderr=subprocess.DEVNULL)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.cert, key)
        self.password = secrets.token_hex()
        expected = 'Basic '+base64.b64encode(('reader é:'+self.password).encode()).decode()
        files, song, digest = fixture()
        files['/root/item/song.json'] = encode(song)
        self.row = dict(id=song['id'], revision=song['revision'], path='item',
                        song_sha256=sha(encode(song)), bundle_sha256=digest)
        files['/root/index.json'] = encode(dict(version=1, songs=[self.row]))
        self.files = files
        self.calls = []
        self.errors = {}
        test = self

        class Publisher(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                auth = self.headers.get('Authorization')
                test.calls.append((self.path, auth is not None))
                if self.path == '/cloud/anonymous' and auth is None:
                    payload = b'ok'
                elif self.path.startswith(PREFIX) and auth == expected:
                    name = self.path.removeprefix(PREFIX)
                    if name in test.errors:
                        self.send_response(test.errors[name])
                        self.send_header('Location', '/outside')
                        self.end_headers()
                        return
                    payload = files['/root/'+name]
                else:
                    self.send_error(401)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = HTTPServer((IP, 0), Publisher)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f'https://storage.test:{server.server_port}/cloud'
        self.source = self.profile(self.password)

    def profile(self, password):
        source = Nextcloud(self.base, IP, 'reader é', 'Group/Set é', password)
        source.context.load_verify_locations(cafile=self.cert)
        return source

    def open(self):
        remote = Remote(self.source, self.cache, GIB)
        return remote, next(iter(remote.entries))

    def test_scope_tls_and_anonymous_default(self):
        for folder in ('../x', 'x//y', 'x\\y', '%2e%2e', 'a%252fb', 'a?b', '/x'):
            with self.assertRaises(ValueError):
                Nextcloud(self.base, IP, 'test', folder, self.password)
        with self.assertRaises(ValueError):
            Nextcloud('http://127.0.0.1/', IP, 'test', 'folder', self.password)
        with self.assertRaises(ValueError):
            self.profile('')
        with self.assertRaises(ssl.SSLCertVerificationError):
            Nextcloud(self.base, IP, 'test', 'folder', self.password).get(
                'index.json', 1024, time.monotonic()+5)
        with self.assertRaises(ValueError):
            Remote(self.profile('wrong'), self.cache, GIB)
        self.errors['index.json'] = 302
        with self.assertRaises(ValueError):
            self.open()
        self.assertEqual(self.calls, [(PREFIX+'index.json', True)]*2)
        anonymous = Source(self.base, IP)
        anonymous.context.load_verify_locations(cafile=self.cert)
        self.assertEqual(anonymous.get('anonymous', 16, time.monotonic()+5), b'ok')
        self.assertFalse(self.calls[-1][1])

    def test_cached_access_and_revocation(self):
        cold, page = self.open()
        self.assertTrue(cold.activate(page, cold.routes))
        self.assertNotIn(self.password.encode(), cold.routes[page])
        self.assertNotIn(b'Authorization', cold.routes[page])
        warm, page = self.open()
        self.calls.clear()
        self.assertTrue(warm.activate(page, warm.routes))
        self.assertEqual(self.calls, [(PREFIX+n, True) for n in ('index.json', 'item/song.json')])
        self.errors['index.json'] = 403
        self.assertFalse(warm.activate(page, warm.routes))
        self.errors.clear()
        for name, status in [('index.json', 401), ('item/song.json', 403), ('index.json', 503)]:
            remote, page = self.open()
            self.errors[name] = status
            self.assertFalse(remote.activate(page, remote.routes))
            self.assertNotIn(page, remote.routes)
            self.errors.clear()
        for name, data in [('index.json', encode(dict(version=1, songs=[]))),
                           ('index.json', encode(dict(version=1, songs=[dict(self.row, revision='v2')]))),
                           ('item/song.json', b'{}')]:
            remote, page = self.open()
            key = '/root/'+name
            original = self.files[key]
            self.files[key] = data
            self.assertFalse(remote.activate(page, remote.routes))
            self.assertNotIn(page, remote.routes)
            self.files[key] = original

    def test_manual_retry(self):
        from http.client import HTTPConnection
        from library_server import serve
        remote, page = self.open()
        self.assertTrue(remote.activate(page, remote.routes))
        with serve(remote.routes, self.cache.parent/'logs', 0, remote=remote) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                def get(path, status):
                    with_http = HTTPConnection(IP, server.server_port, timeout=5)
                    try:
                        with_http.request('GET', path)
                        response = with_http.getresponse()
                        self.assertEqual(response.status, status)
                        return response.read()
                    finally:
                        with_http.close()
                self.errors['index.json'] = 401
                self.calls.clear()
                body = get(page, 503)
                self.assertIn(b'Access denied', body)
                self.assertNotIn(b'refresh', body)
                self.assertNotIn(self.password.encode(), body)
                get(page, 503)
                self.assertEqual(len(self.calls), 1)
                self.errors.clear()
                get(page+'?retry=1', 303)
                get(page, 200)
                self.assertEqual(len(self.calls), 3)
            finally:
                server.shutdown()

    def test_compact_archive(self):
        files, song, digest = fixture(compact=3)
        self.files.clear()
        self.files.update(files)
        self.files['/root/item/song.json'] = encode(song)
        self.row.update(id=song['id'], song_sha256=sha(encode(song)), bundle_sha256=digest)
        self.check_archive(17)

    def test_archive_stream_and_cached_denial(self):
        self.check_archive(69)

    def check_archive(self, count):
        import io
        import zipfile

        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as z:
            for key, raw in self.files.items():
                if key.startswith('/root/item/bundle/'):
                    z.writestr(key.removeprefix('/root/item/bundle/'), raw)
            self.assertEqual(len(z.namelist()), count)
        payload = stream.getvalue()
        self.files['/root/item/grid.zip'] = payload
        spec = dict(path='item/grid.zip', bytes=len(payload), sha256=sha(payload))
        self.row['archive'] = spec
        self.files['/root/index.json'] = encode(dict(version=1, songs=[self.row]))
        self.errors['item/grid.zip'] = 403
        remote, page = self.open()
        self.assertFalse(remote.activate(page, remote.routes))
        self.assertEqual(list(self.cache.iterdir()), [])
        self.errors.clear()
        self.calls.clear()
        remote, page = self.open()
        self.assertTrue(remote.activate(page, remote.routes))
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.calls[2], (PREFIX+'item/grid.zip', True))
        self.calls.clear()
        remote, page = self.open()
        self.assertTrue(remote.activate(page, remote.routes))
        self.assertEqual(len(self.calls), 4)
        self.assertFalse(any(path.endswith('.zip') for path, _ in self.calls))
        self.errors['item/song.json'] = 403
        self.assertFalse(remote.activate(page, remote.routes))
