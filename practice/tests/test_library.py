import http.client
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from library_server import discover, make_server, metadata, files


class LibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base/'published'
        self.root.mkdir()
        self.cache = self.base/'cache'
        self.cache.mkdir()

    def test_unpublished_duplicates_and_bad_ids(self):
        key = str(uuid4())
        for i, value in enumerate([key, key, '../x', '/x', str(uuid4())]):
            entry = self.root/str(i)
            entry.mkdir()
            (entry/'song.json').write_text(json.dumps(dict(
                id=value, title='Test', published=i!=4, version=1)))
        from unittest.mock import patch
        with patch('library_server.snapshot') as snapshot:
            self.assertEqual(list(discover(self.root,self.cache)), ['/'])
            snapshot.assert_not_called()

    def test_bad_metadata(self):
        path = self.root/'manifest.json'
        for text in ['{"id":1,"id":2}', '[]', ' '*65536+'{}']:
            path.write_text(text)
            with self.assertRaises(ValueError):
                metadata(path)
        path.write_text('{"block_count":121,"source_frames":100}')
        with self.assertRaises(ValueError):
            list(files(self.root))

    def test_link(self):
        target = self.base/'outside'
        target.write_text('{}')
        link = self.root/'manifest.json'
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest('Symlink creation unavailable')
        with self.assertRaises(ValueError):
            metadata(link)

    def test_allowlist(self):
        with make_server(self.root,self.cache,self.base/'reports',0) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                for path in ['/../song.json','/src/%2e%2e/blocks.html','/C:/file',
                             '/blocks.html','/src/','/tools/library_server.py','/reports/']:
                    conn = http.client.HTTPConnection(*server.server_address, timeout=3)
                    conn.request('GET',path)
                    self.assertEqual(conn.getresponse().status,404)
                    conn.close()
            finally:
                server.shutdown()
