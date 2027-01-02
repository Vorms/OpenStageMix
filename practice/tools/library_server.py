# SPDX-License-Identifier: Apache-2.0
"""Individual practice, using a private startup snapshot of published bundles."""
import argparse
import hashlib
import html
import json
import re
import tempfile
from collections import Counter
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from uuid import UUID, uuid4

from diagnostic_origin_proof import OriginProof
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
    return parse_metadata(raw)


def parse_metadata(raw):
    obj = json.loads(raw.decode('utf8'), object_pairs_hook=unique)
    require(isinstance(obj, dict))
    return obj


def label(value):
    require(isinstance(value, str) and 0 < len(value) <= 255 and value.strip() and value.isprintable())
    return value


def grid(m):
    n, frames = m['block_count'], m['source_frames']
    require(type(n) is int and 2 <= n <= 120 and type(frames) is int and 0 < frames < 2**53)
    require(type(m['channels']) is int and type(m['played_source_frames']) is int)
    compact = m['schema_version'] == 3
    require(type(m['schema_version']) is int and m['schema_version'] in (2, 3) and m['sample_rate'] == 48000 and m['channels'] == 1
            and m['block_seconds'] == 5 and m['duration_seconds'] == 5*n
            and m['played_source_frames'] == min(frames, n*240000))
    count = m['source_track_count']
    require(type(count) is int and 1 <= count <= 16)
    slots = count if compact else 16
    require(isinstance(m['tracks'], list) and len(m['tracks']) == slots)
    if compact:
        ids = [track['id'] for track in m['tracks']]
        require(all(isinstance(k, str) and str(UUID(k)) == k for k in ids) and len(set(ids)) == count)
        require(set(m['formats']) == {'wav', 'm4a'} and frames <= n*240000)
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
        yield directory+'/manifest.json'
        if fmt == 'm4a':
            yield directory+'/probe.m4a'
        for b in range(n):
            for i in range(1, slots+1):
                yield f'{directory}/block-{b:03}/track-{i:02}.{fmt}'


def files(root):
    manifest = root/'manifest.json'
    checked = set()
    for name in grid(metadata(manifest)):
        path = root/name
        if path.parent not in checked:
            local(path.parent)
            checked.add(path.parent)
        if name.endswith('/manifest.json'):
            metadata(path)
            require(path.read_bytes() == manifest.read_bytes())
        yield name


def check_compact_report(m, report):
    ids = [track['id'] for track in m['tracks']]
    n = len(ids)
    require(report['schema_version'] == 2 and report['preprocessor_version'] == '0.0.41'
            and report['mode'] == 'common_gain' and report['verified'] is True
            and report['gain_applied'] is True and report['recommended_playback_gain_db'] == 0
            and type(report['total_slots']) is int and isinstance(report['roles'], list)
            and report['track_ids'] == ids and report['total_slots'] == n
            and report['source_frames'] == m['source_frames'] and report['sample_rate'] == 48000
            and report['grid_frames'] == 240000*m['block_count']
            and report['reference_gains_db'] == [0]*n and len(report['roles']) == n
            and all(role in ('music', 'click', 'guide', 'unknown') for role in report['roles'])
            and all(isinstance(report['outputs'][fmt]['tracks'], list)
                    and len(report['outputs'][fmt]['tracks']) == n for fmt in ('wav', 'm4a')))


def snapshot(entry, song, target, expected=None):
    return verified_snapshot(entry, song, target, expected)[:2]


def verified_snapshot(entry, song, target, expected=None):
    root = local(entry/'bundle')
    names = sorted(files(root))
    copying = root != target
    if copying:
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
        if copying:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        h = hashlib.sha256(data)
        digest.update(name.encode()+b'\0'+h.digest())
        hashes[name] = h.hexdigest()
    if copying:
        require(sorted(files(target)) == names)
    if expected is not None:
        require(digest.hexdigest() == expected)
    manifest = metadata(target/'manifest.json')
    formats = manifest['formats']
    compact = manifest['schema_version'] == 3
    if compact:
        require('analysis_sha256' in song)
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
        if compact:
            check_compact_report(manifest, report)
        else:
            require(report.get('schema_version', 1) == 1)
        pin = dict(bundle=digest.hexdigest(), analysis=song['analysis_sha256'],
                   wav=hashes['blocks/manifest.json'], m4a=hashes['blocks-m4a/manifest.json'])
        if copying:
            (target/'audio-analysis.json').write_bytes(raw)
        names.append('audio-analysis.json')
    return names, pin, digest.hexdigest()


INVALID = (ValueError, KeyError, TypeError, OSError, RecursionError, OverflowError)


def published_id(song):
    key = song['id']
    require(isinstance(key, str) and str(UUID(key)) == key)
    require(type(song['version']) is int and song['version'] == 1 and song['published'] is True)
    if 'parent_song_id' in song or 'production_name' in song:
        parent = song['parent_song_id']
        require(isinstance(parent, str) and str(UUID(parent)) == parent and parent != key)
        label(song['production_name'])
        label(song['revision'])
    return key


def caption(song):
    title = html.escape(label(song['title']))
    if 'production_name' in song:
        title += ' · '+html.escape(label(song['production_name']))
    if 'artist' in song:
        title += ' &mdash; '+html.escape(label(song['artist']))
    if 'revision' in song:
        label(song['revision'])
    return title


def activation(prefix, target, names, pin, song, source, scope):
    routes = {}
    template = (PRACTICE_ROOT/'blocks.html').read_text(encoding='utf8')
    page = template.replace('<h1>OpenStageMix Practice ',
                            f'<h1><a href="/">Library</a> <span id="production-title" data-key="{scope}:{song["id"]}">{caption(song)}</span> <small>{source}</small> ')
    media = prefix+'fixtures/'
    if pin:
        media += pin['bundle']+'/'
        page = page.replace('name="practice-activation" content=""',
                            "name=\"practice-activation\" content='"+json.dumps(pin)+"'")
    routes[prefix+'blocks.html'] = page.encode()
    routes.update({media+name: target/name for name in names})
    return routes


def discover(root, cache):
    scope = hashlib.sha256(('local\0'+str(local(root))).encode()).hexdigest()
    candidates = []
    for entry in local(root).iterdir():
        try:
            song = metadata(local(entry)/'song.json', 4096)
            key = published_id(song)
            candidates.append((key, song, entry))
        except INVALID:
            continue
    counts = Counter(k for k, _, _ in candidates)
    routes, links = {}, []
    for key, song, entry in candidates:
        try:
            require(counts[key] == 1)
            title = caption(song)
            target = cache/key
            names, pin = snapshot(entry, song, target)
        except INVALID:
            continue
        prefix = '/'+key+'/'+uuid4().hex+'/'
        routes.update(activation(prefix, target, names, pin, song, 'Local', scope))
        links.append(f'<li><a href="{prefix}blocks.html" data-entry="{key}">{title}</a></li>')
    routes['/'] = catalogue(links, "Local", scope)
    return routes


def catalogue(links, source, scope):
    return ('<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width">'
                   '<title>Practice library</title><style>body{font:18px system-ui;max-width:42rem;'
                   'margin:2rem auto;padding:1rem;background:#eef2f6;color:#18283a}ul{list-style:none;padding:0}a{display:block;padding:1rem;color:#145780;background:white;border-radius:10px;margin:.6rem 0;overflow-wrap:anywhere}a:hover,a:focus{outline:2px solid #145780}</style>'
                   f'<script type="module" src="/src/preferences.js"></script><h1 data-library="{scope}">Practice library</h1><p role="status">{source} · {len(links)} available</p><ul>'+''.join(sorted(links))+'</ul>').encode()


def private_address(value):
    ip = IPv4Address(value)
    require(ip.is_loopback or any(ip in IPv4Network(net) for net in
                                  ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
    return str(ip)


def endpoint(bind, origin, proxy):
    if origin is None:
        require(bind == '127.0.0.1' and proxy is None)
        return None
    require(proxy and private_address(proxy) and private_address(bind))
    return OriginProof(origin).origin.removeprefix('https://')


class LibraryHandler(DiagnosticHandler):
    def expected_origin(self, host):
        return self.server.origin or super().expected_origin(host)

    def log_message(self, *args):
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        host = self.server.canonical or '127.0.0.1:'+str(self.server.server_port)
        origins = self.headers.get_all('Origin', [])
        if (self.headers.get_all('Host') != [host]
                or origins and origins != [self.expected_origin(host)]
                or self.server.proxy and self.client_address[0] != self.server.proxy
                or any(k.lower() == 'forwarded' or k.lower().startswith('x-forwarded-')
                       for k in self.headers)):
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
        remote = self.server.remote
        pending = failure = None
        if remote and path in remote.entries:
            if self.path == path+'?retry=1':
                remote.retry(path)
                self.send_response(303)
                self.send_header('Location', path)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return None
            pending = remote.prepare(path)
            if not pending and not remote.activate(path, self.server.routes):
                failure = remote.failed.get(path, 'Library busy. Please wait a moment.')
        if failure:
            item = ('<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width">'
                    f'<title>Unavailable</title><h1>{remote.label}</h1><p role="alert">{failure}</p>'
                    '<a href="?retry=1">Retry</a> · <a href="/">Library</a>').encode()
        elif pending:
            item = ('<!doctype html><meta charset=utf-8><meta http-equiv="refresh" content="2">'
                    '<meta name="viewport" content="width=device-width">'
                    f'<title>Preparing Practice</title><h1>{remote.label} · Preparing music</h1><p role="status">'
                    +html.escape(pending)+'</p><a href="/">Library</a>').encode()
        else:
            item = self.server.routes.get(path)
        if item is None:
            self.send_error(404)
            return None
        data = item if isinstance(item, bytes) else item.read_bytes()
        self.send_response(503 if failure else 202 if pending else 200)
        self.send_header('Content-Type', 'text/html; charset=utf-8' if isinstance(item, bytes) else self.guess_type(path))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        return BytesIO(data)


def make_server(root, cache, logs, port, **options):
    require(not cache.resolve().is_relative_to(root.resolve()))
    require(not logs.resolve().is_relative_to(root.resolve()) and not root.resolve().is_relative_to(logs.resolve()))
    return serve(discover(root, cache), logs, port, **options)


def serve(routes, logs, port, *, bind='127.0.0.1', origin=None, proxy=None, remote=None):
    canonical = endpoint(bind, origin, proxy)
    for path in [PRACTICE_ROOT/'score-first.css', PRACTICE_ROOT/'connectivity.txt',
                 *(PRACTICE_ROOT/'src').glob('*.js')]:
        routes['/'+path.relative_to(PRACTICE_ROOT).as_posix()] = path
    server = ThreadingHTTPServer((bind, port), partial(
        LibraryHandler, store=ReportStore(logs), directory=PRACTICE_ROOT))
    server.canonical, server.origin, server.proxy = canonical, origin, proxy
    server.remote = remote
    server.routes = routes
    return server


def server_options(parser):
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--origin')
    parser.add_argument('--proxy')
    parser.add_argument('--logs', type=Path, required=True)
    parser.add_argument('--port', type=int, default=18037)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    server_options(parser)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        with make_server(args.library.absolute(), Path(tmp), args.logs, args.port,
                         bind=args.bind, origin=args.origin, proxy=args.proxy) as server:
            print(args.origin or f'http://127.0.0.1:{server.server_port}/', flush=True)
            server.serve_forever()
