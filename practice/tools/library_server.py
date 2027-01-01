# SPDX-License-Identifier: Apache-2.0
"""Individual practice, using a private startup snapshot of published bundles."""
import argparse
import hashlib
import html
import json
import re
import shutil
import tempfile
from collections import Counter
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from diagnostic_server import DiagnosticHandler, PRACTICE_ROOT, ReportStore


def require(ok):
    if not ok:
        raise ValueError("Invalid library entry")


def local(path):
    require(not path.is_symlink() and not getattr(path, 'is_junction', lambda: False)())
    require(path.resolve(strict=True) == path.absolute())
    return path


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def metadata(path, limit=65536):
    require(local(path).is_file())
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit)
    obj = json.loads(raw.decode('utf8'), object_pairs_hook=unique)
    require(isinstance(obj, dict))
    return obj


def label(value):
    require(isinstance(value, str) and 0 < len(value) <= 255 and value.strip() and value.isprintable())
    return value


def files(root):
    m = metadata(root/'manifest.json')
    n, frames = m['block_count'], m['source_frames']
    require(type(n) is int and 2 <= n <= 120 and type(frames) is int and 0 < frames < 2**53)
    require(type(m['channels']) is int and type(m['played_source_frames']) is int)
    require(m['schema_version'] == 2 and m['sample_rate'] == 48000 and m['channels'] == 1
            and m['block_seconds'] == 5 and m['duration_seconds'] == 5*n
            and m['played_source_frames'] == min(frames, n*240000))
    count = m['source_track_count']
    require(type(count) is int and 1 <= count <= 16 and len(m['tracks']) == 16)
    for i, track in enumerate(m['tracks']):
        require(type(track['number']) is int and track['number'] == i+1 and track['silent'] is (i >= count))
        name, source = label(track['name']), track['source_filename']
        if i < count:
            require(re.fullmatch(r'[^/\\:]+\.(wav|m4a|mp3|flac)', label(source), re.I)
                    and source.rsplit('.', 1)[0] == name)
        else:
            require(source is None)
    yield 'manifest.json'
    formats = m['formats']
    require(set(formats) in ({'wav'}, {'wav', 'm4a'}))
    for fmt in formats:
        directory = 'blocks' if fmt == 'wav' else 'blocks-m4a'
        require(formats[fmt]['directory'] == directory)
        folder = local(root/directory)
        require(metadata(folder/'manifest.json') == m and
                (folder/'manifest.json').read_bytes() == (root/'manifest.json').read_bytes())
        yield directory+'/manifest.json'
        if fmt == 'm4a':
            yield directory+'/probe.m4a'
        for b in range(n):
            block = local(folder/f'block-{b:03}')
            for i in range(1, 17):
                yield f'{directory}/{block.name}/track-{i:02}.{fmt}'


def snapshot(entry, song, target):
    root = local(entry/'bundle')
    names = sorted(files(root))
    target.mkdir()
    digest = hashlib.sha256()
    hashes = {}
    for name in names:
        source = local(root/name)
        require(source.is_file() and source.stat().st_nlink == 1 and 0 < source.stat().st_size <= 2**20)
        with source.open('rb') as stream:
            data = stream.read(1048577)
        require(len(data) <= 1048576)
        if name.endswith('.wav'):
            require(len(data) == 480044 and data[:4] == b'RIFF')
        if name.endswith('.m4a'):
            require(data[4:8] == b'ftyp')
        dest = target/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        h = hashlib.sha256(data)
        digest.update(name.encode()+b'\0'+h.digest())
        hashes[name] = h.hexdigest()
    require(sorted(files(target)) == names)
    formats = metadata(target/'manifest.json')['formats']
    for fmt, info in formats.items():
        size = sum((target/name).stat().st_size for name in names if name.endswith('.'+fmt))
        require(size == info['bytes' if fmt == 'wav' else 'bytes_including_probe'])
    pin = None
    analysis = root/'audio-analysis.json'
    if 'analysis_sha256' in song:
        report = metadata(analysis, 512*1024)
        raw = analysis.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == song['analysis_sha256'])
        require(report['bundle_sha256'] == digest.hexdigest())
        pin = dict(bundle=digest.hexdigest(), analysis=song['analysis_sha256'],
                   wav=hashes['blocks/manifest.json'], m4a=hashes['blocks-m4a/manifest.json'])
        (target/'audio-analysis.json').write_bytes(raw)
        names.append('audio-analysis.json')
    return names, pin


INVALID = (ValueError, KeyError, TypeError, OSError, RecursionError, OverflowError)


def discover(root, cache):
    candidates = []
    for entry in local(root).iterdir():
        try:
            song = metadata(local(entry)/'song.json', 4096)
            key = song['id']
            require(isinstance(key, str) and str(UUID(key)) == key)
            require(type(song['version']) is int and song['version'] == 1 and song['published'] is True)
            candidates.append((key, song, entry))
        except INVALID:
            continue
    counts = Counter(k for k, _, _ in candidates)
    routes, links = {}, []
    template = (PRACTICE_ROOT/'blocks.html').read_text(encoding='utf8')
    for key, song, entry in candidates:
        try:
            require(counts[key] == 1)
            title = html.escape(label(song['title']))
            if 'artist' in song:
                title += ' &mdash; '+html.escape(label(song['artist']))
            if 'revision' in song:
                label(song['revision'])
            target = cache/key
            names, pin = snapshot(entry, song, target)
        except INVALID:
            continue
        prefix = '/'+key+'/'+uuid4().hex+'/'
        page = template.replace('<h1>OpenStageMix Practice ', '<h1><a href="/">Library</a> ')
        media = prefix+'fixtures/'
        if pin:
            media += pin['bundle']+'/'
            page = page.replace('name="practice-activation" content=""',
                                "name=\"practice-activation\" content='"+json.dumps(pin)+"'")
        routes[prefix+'blocks.html'] = page.encode()
        routes.update({media+name: target/name for name in names})
        links.append(f'<li><a href="{prefix}blocks.html">{title}</a></li>')
    routes['/'] = ('<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width">'
                   '<title>Practice library</title><style>body{font:18px system-ui;max-width:42rem;'
                   'margin:2rem auto;padding:1rem}a{display:block;padding:1rem;color:#145780}</style>'
                   '<h1>Practice library</h1><ul>'+''.join(sorted(links))+'</ul>').encode()
    return routes


class LibraryHandler(DiagnosticHandler):
    def log_message(self, *args):
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.headers.get('Host') != '127.0.0.1:'+str(self.server.server_port):
            self.send_error(403)
            return False
        prefix = '/'.join(self.path.split('/')[:3])+'/'
        if prefix+'blocks.html' in self.server.routes:
            rest = self.path[len(prefix):]
            if rest in ('api/diagnostics', 'connectivity.txt', 'score-first.css') or rest.startswith(('src/', 'connectivity.txt?')):
                self.path = '/'+rest
        return True

    def send_head(self):
        path = self.path.partition('?')[0]
        item = self.server.routes.get(path)
        if item is None:
            self.send_error(404)
            return None
        data = item if isinstance(item, bytes) else item.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8' if isinstance(item, bytes) else self.guess_type(path))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        return BytesIO(data)


def make_server(root, cache, logs, port):
    require(not cache.resolve().is_relative_to(root.resolve()))
    require(not logs.resolve().is_relative_to(root.resolve()) and not root.resolve().is_relative_to(logs.resolve()))
    routes = discover(root, cache)
    for path in [PRACTICE_ROOT/'score-first.css', PRACTICE_ROOT/'connectivity.txt',
                 *(PRACTICE_ROOT/'src').glob('*.js')]:
        routes['/'+path.relative_to(PRACTICE_ROOT).as_posix()] = path
    server = ThreadingHTTPServer(('127.0.0.1', port), partial(
        LibraryHandler, store=ReportStore(logs), directory=PRACTICE_ROOT))
    server.routes = routes
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    parser.add_argument('--logs', type=Path, required=True)
    parser.add_argument('--port', type=int, default=18037)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        with make_server(args.library.absolute(), Path(tmp), args.logs, args.port) as server:
            print(f'http://127.0.0.1:{server.server_port}/', flush=True)
            server.serve_forever()
