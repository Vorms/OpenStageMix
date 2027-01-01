# SPDX-License-Identifier: Apache-2.0
"""Read-only static Practice library. One process per private cache."""
import argparse
import base64
import hashlib
import http.client
import ipaddress
import os
import re
import socket
import ssl
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit
from uuid import uuid4

from library_server import (INVALID, PRACTICE_ROOT, activation, caption, catalogue, grid,
                            label, local, metadata, parse_metadata, published_id, require,
                            serve, server_options, snapshot)

GIB = 1 << 30
SEGMENT = r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}'


def relative(path):
    require(isinstance(path, str) and 0 < len(path) <= 512
            and all(re.fullmatch(SEGMENT, part) for part in path.split('/')))
    return path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Source:
    revalidate = False

    def __init__(self, base, address, test_http=False):
        url = urlsplit(base)
        ip = ipaddress.ip_address(address)
        require(not ip.is_unspecified and not ip.is_multicast and '%' not in address)
        require(url.hostname and re.fullmatch(r'[a-z0-9][a-z0-9.-]*(?::[0-9]{1,5})?', url.netloc)
                and base == url.scheme+'://'+url.netloc+url.path and url.port != 0)
        if url.path not in ('', '/'):
            relative(url.path[1:].removesuffix('/'))
        self.prefix = url.path.removesuffix('/')+'/'
        self.base = base
        self.host = url.hostname
        self.headers = {'Host': url.netloc}
        self.context = None
        if url.scheme == 'https':
            self.context = ssl.create_default_context()
        else:
            require(test_http and url.scheme == 'http' and ip.is_loopback and url.hostname == str(ip))
        self.destination = (str(ip), url.port or (443 if self.context else 80))

    def get(self, path, limit, deadline):
        # Numeric dial only. Keep canonical Host and certificate/SNI identity.
        remaining = deadline - time.monotonic()
        require(remaining > 0 and limit > 0)
        conn = http.client.HTTPConnection(self.host, self.destination[1], timeout=min(5, remaining))
        with socket.create_connection(self.destination, conn.timeout) as raw:
            sock = self.context.wrap_socket(raw, server_hostname=self.host) if self.context else raw
            conn.sock = sock

            def cancel():
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            timer = threading.Timer(min(15, max(0, deadline-time.monotonic())), cancel)
            timer.start()
            try:
                conn.request('GET', self.prefix+relative(path), headers=self.headers)
                with conn.getresponse() as response:
                    lengths = response.headers.get_all('Content-Length', [])
                    require(response.status == 200 and len(lengths) == 1
                            and re.fullmatch('[0-9]{1,10}', lengths[0])
                            and 'Transfer-Encoding' not in response.headers
                            and 'Content-Encoding' not in response.headers)
                    size = int(lengths[0])
                    require(0 < size <= limit)
                    data = response.read(size)
                    require(len(data) == size and time.monotonic() <= deadline)
                    return data
            finally:
                timer.cancel()
                conn.close()


def dav_segment(value):
    """Encode one raw operator segment. Never decode index or manifest paths."""
    require(value and value.isprintable() and value.strip() == value and value not in ('.', '..')
            and not any(c in value for c in '/\\%?#'))
    return quote(value, safe='')


class Nextcloud(Source):
    """Authenticated GET below one service account's published folder."""
    revalidate = True

    def __init__(self, base, address, user, folder, password):
        super().__init__(base, address)
        require(':' not in user and password and password.isprintable())
        parts = [user, *folder.split('/')]
        self.prefix += 'remote.php/dav/files/'+'/'.join(map(dav_segment, parts))+'/'
        self.base = 'https://'+self.headers['Host']+self.prefix
        token = base64.b64encode((user+':'+password).encode('utf8')).decode('ascii')
        self.headers['Authorization'] = 'Basic '+token
        self.headers['Cache-Control'] = 'no-cache'


class Remote:
    def __init__(self, source, cache, budget):
        self.source = source
        self.cache = cache
        self.budget = budget
        self.lock = threading.Lock()
        self.entries = {}
        self.failed = set()
        require(0 < budget <= 10*GIB and not cache.resolve().is_relative_to(PRACTICE_ROOT.parent))
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        local(cache)
        deadline = time.monotonic()+60
        links = []
        for row in self.index(deadline):
            path, digest = row['path'], row['bundle_sha256']
            raw = self.entry(row, deadline)
            song = parse_metadata(raw)
            key = published_id(song)
            require(key == row['id'] and label(song['revision']) == row['revision'])
            token = sha((source.base+'\0'+path+'\0'+sha(raw)+digest).encode())
            page = f'/{key}/{uuid4().hex}/blocks.html'
            self.entries[page] = (row, song, cache/token)
            links.append(f'<li><a href="{page}">{caption(song)}</a></li>')
        self.routes = {'/': catalogue(links)}

    def index(self, deadline):
        index = parse_metadata(self.source.get('index.json', 262144, deadline))
        songs = index['songs']
        require(type(index['version']) is int and index['version'] == 1
                and isinstance(songs, list) and len(songs) <= 256)
        ids, paths = set(), set()
        for row in songs:
            path = relative(row['path'])
            require(path not in paths and row['id'] not in ids)
            paths.add(path)
            ids.add(row['id'])
            digest = row['bundle_sha256']
            require(re.fullmatch('[a-f0-9]{64}', digest))
            require(re.fullmatch('[a-f0-9]{64}', row['song_sha256']))
        return songs

    def entry(self, row, deadline):
        raw = self.source.get(row['path']+'/song.json', 4096, deadline)
        require(sha(raw) == row['song_sha256'])
        return raw

    def check_access(self, row):
        if self.source.revalidate:
            deadline = time.monotonic()+30
            require(row in self.index(deadline))
            self.entry(row, deadline)

    def download(self, stage, path, song):
        remaining = self.budget - sum(p.stat().st_size for p in self.cache.rglob('*') if p.is_file())
        deadline = time.monotonic()+300

        def fetch(name, limit):
            nonlocal remaining
            data = self.source.get(path+'/bundle/'+name, min(limit, remaining), deadline)
            remaining -= len(data)
            dest = stage/'bundle'/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

        fetch('manifest.json', 65536)
        for name in grid(metadata(stage/'bundle/manifest.json')):
            if name != 'manifest.json':
                fetch(name, 65536 if name.endswith('.json') else 1048576)
        if 'analysis_sha256' in song:
            fetch('audio-analysis.json', 512*1024)

    def activate(self, page, routes):
        if page in routes and not self.source.revalidate:
            return True
        if not self.lock.acquire(blocking=False):
            return False
        try:
            if page in self.failed:
                return False
            row, song, target = self.entries[page]
            path, digest = row['path'], row['bundle_sha256']
            if page in routes or target.exists():
                self.check_access(row)
                if page in routes:
                    return True
                names, pin = snapshot(local(target), song, target/'bundle', digest)
            else:
                with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
                    stage = Path(tmp)
                    self.download(stage, path, song)
                    names, pin = snapshot(stage, song, stage/'bundle', digest)
                    self.check_access(row)
                    stage.rename(target)
            routes.update(activation(page.removesuffix('blocks.html'), target/'bundle', names, pin))
            return True
        except INVALID + (http.client.HTTPException,):
            self.failed.add(page)
            return False
        finally:
            self.lock.release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    server_options(parser)
    parser.add_argument('--base', required=True)
    parser.add_argument('--address', required=True)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument('--test-http', action='store_true')
    profile.add_argument('--nextcloud', action='store_true')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--cache-gib', type=int, default=5)
    args = parser.parse_args()
    cache, logs = args.cache.absolute(), args.logs.absolute()
    require(not cache.resolve().is_relative_to(logs.resolve())
            and not logs.resolve().is_relative_to(cache.resolve()))
    try:
        if args.nextcloud:
            source = Nextcloud(args.base, args.address, os.environ['PRACTICE_DAV_USER'],
                               os.environ['PRACTICE_DAV_FOLDER'], os.environ['PRACTICE_DAV_PASSWORD'])
        else:
            source = Source(args.base, args.address, args.test_http)
        remote = Remote(source, cache, args.cache_gib*GIB)
    except INVALID + (http.client.HTTPException,):
        parser.error('Cannot open library. Check configuration, access and publication.')
    with serve(remote.routes, logs, args.port, remote=remote, bind=args.bind,
               origin=args.origin, proxy=args.proxy) as server:
        print(args.origin or f'http://127.0.0.1:{server.server_port}/', flush=True)
        server.serve_forever()
