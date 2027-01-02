# SPDX-License-Identifier: Apache-2.0
"""Read-only static Practice library. One process per private cache."""
import argparse
import base64
import getpass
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
from zipfile import BadZipFile

from library_server import (INVALID, PRACTICE_ROOT, activation, caption, catalogue, grid,
                            label, local, metadata, parse_metadata, published_id, require,
                            serve, server_options, snapshot)
from practice_archive import MAX_ARCHIVE, extract

GIB = 1 << 30
SEGMENT = r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}'


def relative(path):
    require(isinstance(path, str) and 0 < len(path) <= 512
            and all(re.fullmatch(SEGMENT, part) for part in path.split('/')))
    return path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class AccessDenied(ValueError):
    pass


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

    def get(self, path, limit, deadline, *, output=None, progress=None):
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
            timeout = max(0, deadline-time.monotonic())
            timer = threading.Timer(min(15, timeout) if output is None else timeout, cancel)
            timer.start()
            try:
                conn.request('GET', self.prefix+relative(path), headers=self.headers)
                with conn.getresponse() as response:
                    if response.status in (401, 403):
                        raise AccessDenied()
                    if response.status >= 500:
                        raise ConnectionError()
                    lengths = response.headers.get_all('Content-Length', [])
                    require(response.status == 200 and len(lengths) == 1
                            and re.fullmatch('[0-9]{1,10}', lengths[0])
                            and 'Transfer-Encoding' not in response.headers
                            and 'Content-Encoding' not in response.headers)
                    size = int(lengths[0])
                    require(0 < size <= limit)
                    if output is not None:
                        require(size == limit)
                        digest = hashlib.sha256()
                        with output.open('xb') as stream:
                            while stream.tell() < size:
                                chunk = response.read1(min(size-stream.tell(), 128*1024))
                                require(chunk and time.monotonic() <= deadline)
                                digest.update(chunk)
                                stream.write(chunk)
                                progress(f'Downloading archive: {stream.tell():,} / {size:,} bytes')
                        return digest.hexdigest()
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
    def __init__(self, source, cache, budget, timeout=300):
        self.source = source
        self.label = 'Nextcloud' if source.revalidate else 'Remote library'
        self.cache = cache
        self.budget = budget
        self.lock = threading.Lock()
        self.entries = {}
        self.scope = sha((self.label+'\0'+source.base).encode())
        self.failed = {}
        require(1 <= timeout <= 900)
        self.timeout = timeout
        self.jobs = threading.Lock()
        self.worker = None
        self.cancel = threading.Event()
        self.status = ''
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
            links.append(f'<li><a href="{page}" data-entry="{key}">{caption(song)}</a></li>')
        self.routes = {'/': catalogue(links, self.label, self.scope)}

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
            if 'archive' in row:
                spec = row['archive']
                require(isinstance(spec, dict) and set(spec) == {'path', 'bytes', 'sha256'})
                require(relative(spec['path']).endswith('.zip'))
                require(type(spec['bytes']) is int and 0 < spec['bytes'] <= MAX_ARCHIVE)
                require(re.fullmatch('[a-f0-9]{64}', spec['sha256']))
        return songs

    def entry(self, row, deadline):
        raw = self.source.get(row['path']+'/song.json', 4096, deadline)
        require(sha(raw) == row['song_sha256'])
        return raw

    def check_access(self, row, cutoff=None):
        if self.source.revalidate:
            deadline = time.monotonic()+30
            if cutoff is not None:
                deadline = min(deadline, cutoff)
            require(row in self.index(deadline))
            self.entry(row, deadline)

    def retry(self, page):
        with self.jobs:
            if not self.worker or not self.worker.is_alive():
                self.failed.pop(page, None)

    def prepare(self, page):
        # One cold job for this private cache. Polling never grants access itself.
        with self.jobs:
            if self.worker and self.worker.is_alive():
                return self.status if self.current == page else 'Waiting for another selection'
            if (self.cancel.is_set() or page in self.failed or page in self.routes
                    or self.entries[page][2].exists()):
                return None
            self.current = page
            self.status = 'Starting download'
            self.worker = threading.Thread(target=self.activate, args=(page, self.routes), daemon=False)
            self.worker.start()
            return self.status

    def stop(self):
        with self.jobs:
            self.cancel.set()
            if self.worker:
                self.worker.join()

    def progress(self, message):
        require(not self.cancel.is_set() and time.monotonic() < self.deadline)
        self.status = message

    def download(self, stage, row, song):
        remaining = self.budget - sum(p.stat().st_size for p in self.cache.rglob('*') if p.is_file())
        deadline = self.deadline
        path = row['path']
        if 'archive' in row:
            spec = row['archive']
            size = spec['bytes']
            require(size <= remaining)
            archive = stage/'transport.zip'
            actual = self.source.get(spec['path'], size, deadline, output=archive, progress=self.progress)
            require(archive.stat().st_size == size and actual == spec['sha256'])
            extract(archive, stage/'bundle', song, remaining-size, self.progress)
            archive.unlink()
            return
        count = 0

        def fetch(name, limit):
            nonlocal remaining, count
            count += 1
            self.progress(f"Downloading file {count}")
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
        if self.cancel.is_set():
            return False
        if page in routes and not self.source.revalidate:
            return True
        if not self.lock.acquire(blocking=False):
            return False
        try:
            if page in self.failed:
                return False
            row, song, target = self.entries[page]
            digest = row['bundle_sha256']
            if page in routes or target.exists():
                self.check_access(row)
                if page in routes:
                    return True
                names, pin = snapshot(local(target), song, target/'bundle', digest)
            else:
                with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
                    stage = Path(tmp)
                    self.deadline = time.monotonic()+self.timeout
                    self.download(stage, row, song)
                    self.progress('Checking bundle integrity')
                    names, pin = snapshot(stage, song, stage/'bundle', digest)
                    self.progress('Checking publication')
                    self.check_access(row, self.deadline)
                    self.progress('Publishing verified cache')
                    stage.rename(target)
            routes.update(activation(page.removesuffix('blocks.html'), target/'bundle', names, pin, song, self.label, self.scope))
            return True
        except INVALID + (http.client.HTTPException, BadZipFile, NotImplementedError) as error:
            if isinstance(error, AccessDenied):
                reason = 'Access denied. Ask the operator to check read permission.'
            elif isinstance(error, (ConnectionError, TimeoutError, ssl.SSLError, http.client.HTTPException)):
                reason = 'Source unavailable. Check network and secure connection.'
            else:
                reason = 'Check the publication, integrity and available cache space.'
            self.failed[page] = reason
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
    default = Path(os.environ['LOCALAPPDATA'])/'OpenStagePractice'/'Cache' if os.name == 'nt' else None
    parser.add_argument('--cache', type=Path, default=default, required=default is None)
    parser.add_argument('--timeout', type=int, default=300)
    parser.add_argument('--prompt-password', action='store_true')
    parser.add_argument('--cache-gib', type=int, default=5)
    args = parser.parse_args()
    if args.prompt_password:
        import sys
        if not args.nextcloud or not sys.stdin.isatty() or sys.stdin is not sys.__stdin__:
            parser.error('Password prompt requires an interactive Nextcloud session.')
    cache, logs = args.cache.absolute(), args.logs.absolute()
    require(not cache.resolve().is_relative_to(logs.resolve())
            and not logs.resolve().is_relative_to(cache.resolve()))
    try:
        if args.nextcloud:
            secret = (getpass.getpass('App password: ') if args.prompt_password
                      else os.environ['PRACTICE_DAV_PASSWORD'])
            source = Nextcloud(args.base, args.address, os.environ['PRACTICE_DAV_USER'],
                               os.environ['PRACTICE_DAV_FOLDER'], secret)
            del secret
        else:
            source = Source(args.base, args.address, args.test_http)
        remote = Remote(source, cache, args.cache_gib*GIB, args.timeout)
    except AccessDenied:
        parser.error('Catalogue access denied. Check service account and read permission.')
    except (ConnectionError, TimeoutError, ssl.SSLError, http.client.HTTPException):
        parser.error('Catalogue unavailable. Check network and secure connection.')
    except INVALID:
        parser.error('Cannot open library. Check configuration, access and publication.')
    with serve(remote.routes, logs, args.port, remote=remote, bind=args.bind,
               origin=args.origin, proxy=args.proxy) as server:
        print(args.origin or f'http://127.0.0.1:{server.server_port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            remote.stop()
