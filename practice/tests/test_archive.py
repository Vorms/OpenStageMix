# SPDX-License-Identifier: Apache-2.0
"""Only small synthetic grids. No live publication or credentials."""
import json
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
import zipfile

from test_http_library import encode, fixture
from http_library import GIB, Remote, sha
from package_library import package
from practice_archive import MAX_FILES, extract


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root/'cache'
        self.files, self.song, self.digest = fixture()

    def test_reject_members(self):
        z = self.root/'bad.zip'
        link = zipfile.ZipInfo('manifest.json')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        manifest = self.files['/root/item/bundle/manifest.json']
        for names in [['../escape'], ['/absolute'], ['C:/absolute'], ['a\\b'], ['unknown'],
                      ['manifest.json'], []]:
            with self.subTest(names=names), warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                with zipfile.ZipFile(z, 'w') as w:
                    for path, raw in self.files.items():
                        name = path.removeprefix('/root/item/bundle/')
                        if names or name != 'blocks/manifest.json':
                            w.writestr(name, raw)
                    for name in names:
                        w.writestr(name, b'x')
                self.reject(z)
        for kind in ('link', 'deflate', 'oversize', 'encrypted', 'count', 'corrupt'):
            with self.subTest(kind=kind):
                with zipfile.ZipFile(z, 'w') as w:
                    w.writestr(link if kind == 'link' else 'manifest.json',
                               bytes(65537) if kind == 'oversize' else manifest,
                               zipfile.ZIP_DEFLATED if kind == 'deflate' else 0)
                    if kind == 'count':
                        for n in range(MAX_FILES):
                            w.writestr(str(n), b'x')
                if kind in ('encrypted', 'corrupt'):
                    with z.open('r+b') as f:
                        f.seek(6 if kind == 'encrypted' else 50)
                        f.write(b'\x01')
                self.reject(z)

    def reject(self, z):
        with self.assertRaises((ValueError, zipfile.BadZipFile)):
            extract(z, self.root/'out', self.song, GIB, lambda _: None)
        self.assertFalse((self.root/'out').exists())

    def test_packaging_integrity_quota_cleanup(self):
        entry = self.root/'source'
        for path, raw in self.files.items():
            dest = entry/path.removeprefix('/root/item/')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        (entry/'song.json').write_bytes(encode(self.song))
        output = self.root/'output'
        package(entry, output)
        with self.assertRaises(ValueError):
            package(entry, output)
        index = json.loads((output/'index.json').read_bytes())
        row = index['songs'][0]
        self.assertEqual(row['bundle_sha256'], self.digest)
        spec = row['archive']
        calls = []

        class Source:
            base = 'synthetic'
            revalidate = True

            def get(self, path, limit, deadline, *, output=None, progress=None):
                calls.append(path)
                if path == 'index.json':
                    return encode(index)
                if output is None:
                    return (entry/'song.json').read_bytes()
                raw = archive.read_bytes()
                output.write_bytes(raw[:-1] if fault == 'truncated' else raw)
                if fault == 'abort':
                    raise OSError()
                if fault == 'cancel':
                    remote.cancel.set()
                if fault == 'timeout':
                    remote.deadline = 0
                progress('Downloaded')
                return sha(raw)

        archive = output/spec['path']
        for invalid in (dict(path='../outside.zip'), dict(bytes=True), dict(sha256='invalid')):
            row['archive'] = {**spec, **invalid}
            with self.assertRaises(ValueError):
                Remote(Source(), self.cache, GIB)
        row['archive'] = spec
        space = spec['bytes'] + sum(map(len, self.files.values()))
        for fault in ('archive', 'bundle', 'quota', 'truncated', 'abort', 'cancel', 'timeout', 'valid'):
            with self.subTest(fault=fault):
                spec['sha256'] = '0'*64 if fault == 'archive' else sha(archive.read_bytes())
                row['bundle_sha256'] = '0'*64 if fault == 'bundle' else self.digest
                remote = Remote(Source(), self.cache, space - (fault == 'quota'))
                page = next(iter(remote.entries))
                calls.clear()
                self.assertEqual(remote.activate(page, remote.routes), fault == 'valid')
                self.assertEqual(calls.count(spec['path']), 1)
                self.assertFalse(any('/bundle/' in name for name in calls))
                if fault != 'valid':
                    self.assertNotIn(page, remote.routes)
                    self.assertEqual(list(self.cache.iterdir()), [])
        self.assertFalse(list(self.cache.rglob('*.zip')))
        self.assertIn(self.digest.encode(), remote.routes[page])
