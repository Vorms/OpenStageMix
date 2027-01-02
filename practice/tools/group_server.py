"""Single-use loopback rehearsal with a fixed synthetic 30 s song. No persistent state."""
import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import shutil
import tempfile
from threading import Condition, BoundedSemaphore
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
LEAD, ACK_MARGIN, LEASE, TTL = 2500, 1000, 1200, 900000  # milliseconds
FINAL = ('abort', 'stop')


def now():
    return perf_counter() * 1000


def require(ok):
    if not ok:
        raise ValueError('Invalid group request')


class Session:
    """One roster and one launch per generation. Caller serializes mutations."""
    def __init__(self, size, settings, clock=now):
        require(type(size) is int and 2 <= size <= 8)
        self.clock = clock
        self.expires = clock() + TTL
        self.generation = secrets.token_hex(16)
        self.settings = settings
        self.keys = [secrets.token_urlsafe(24) for _ in range(size)]
        self.members = {}
        self.phase, self.target, self.revision = 'prepare', None, 0
        self.reason = ''

    def change(self, phase, reason=''):
        self.phase, self.reason = phase, reason
        self.revision += 1

    def tick(self):
        t = self.clock()
        if self.phase in FINAL:
            return
        if t >= self.expires or any(t-m['seen'] > LEASE for m in self.members.values()):
            self.change('abort', 'Session or member expired')
        elif self.phase == 'start-at' and t >= self.target-ACK_MARGIN:
            self.change('abort', 'Missing scheduling acknowledgement')
        elif self.phase == 'commit' and t >= self.target:
            self.change('playing')

    def snapshot(self, slot):
        self.tick()
        return dict(v=1, generation=self.generation, revision=self.revision,
                    role='participant' if slot else 'controller', settings=self.settings,
                    phase=self.phase, reason=self.reason, target=self.target,
                    ready=sum(m['ready'] for m in self.members.values()), size=len(self.keys))

    def accept(self, p):
        require(type(p) is dict and set(p) == {'v','key','client','generation','seq','type','data'})
        require(type(p['v']) is int and p['v'] == 1 and p['key'] in self.keys)
        slot = self.keys.index(p['key'])
        op, seq, data, client = p['type'], p['seq'], p['data'], p['client']
        require(type(seq) is int and 0 < seq < 2**31 and type(client) is str and len(client)==36)
        require(op in ('join','poll','sync','ready','launch','ack','abort','stop'))
        require(p['generation'] == (None if op=='join' else self.generation))
        require(slot == 0 or op not in ('launch','stop'))
        require(type(data) is dict)
        if op == 'ready':
            require(json.dumps(data,sort_keys=True) == json.dumps(self.settings,sort_keys=True))
        else:
            require(not data)
        self.tick()
        m = self.members.get(slot)
        if m is None:
            require(op=='join' and seq==1 and self.phase=='prepare')
            m = self.members[slot] = dict(client=client, seq=0, ready=False, ack=False, seen=self.clock())
        require(client == m['client'] and seq >= m['seq'])
        if seq == m['seq']:
            require(m['op']==op)
            return slot
        if self.phase not in FINAL:
            if op=='join':
                require(m['seq']==0)
            elif op=='ready':
                require(self.phase=='prepare' and not m['ready'])
                m['ready']=True
                self.revision += 1
            elif op=='launch':
                require(self.phase=='prepare' and len(self.members)==len(self.keys)
                        and all(x['ready'] for x in self.members.values()))
                self.target = self.clock()+LEAD
                self.change('start-at')
            elif op=='ack':
                require(self.phase=='start-at' and not m['ack'])
                m['ack']=True
                if all(x['ack'] for x in self.members.values()):
                    self.change('commit')
            elif op in FINAL:
                self.change(op, 'Stopped locally' if op=='stop' else 'Member disarmed')
        m.update(seq=seq, op=op, seen=self.clock())
        return slot


class GroupServer(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True

    def __init__(self, session, files, port=0):
        self.session, self.files = session, files
        self.condition = Condition()
        self.slots = BoundedSemaphore(64)
        super().__init__(('127.0.0.1', port), Handler)
        self.host = '127.0.0.1:'+str(self.server_port)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        request.settimeout(3)
        super().process_request(request,address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request,address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, mime):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Group-Song',self.server.session.settings['song'])
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name = self.path.split('?')[0]
        path = self.server.files.get(name)
        if not path or self.headers.get('Host')!=self.server.host:
            self.send_error(404)
            return
        mime = 'text/javascript' if name.endswith('.js') else mimetypes.guess_type(name)[0]
        self.send(path.read_bytes(),mime or 'application/octet-stream')

    def do_POST(self):
        s = self.server.session
        try:
            require(self.path=='/group' and self.headers.get('Host')==self.server.host)
            require(self.headers.get('Origin')=='http://'+self.server.host)
            require(self.headers.get('Content-Type')=='application/json')
            size = int(self.headers['Content-Length'])
            require(0<size<=2048)
            p = json.loads(self.rfile.read(size))
            t1 = now()
            cv = self.server.condition
            with cv:
                rev = s.revision
                slot = s.accept(p)
                if s.revision!=rev:
                    cv.notify_all()
                if p['type']=='poll' and s.phase not in FINAL:
                    cv.wait(timeout=.12)
                reply = dict(s.snapshot(slot), seq=p['seq'], t1=t1, t2=now())
        except (ValueError, TypeError, RecursionError, OverflowError):
            self.send_error(400)
            return
        self.send(json.dumps(reply).encode(),'application/json')


def fixtures(directory, fmt):
    # Generate into a private temporary directory, never serve the user's fixtures.
    from generate_block_fixtures import generate
    wav = directory/'blocks'
    generate(wav,30)
    if fmt=='m4a':
        from generate_m4a_blocks import generate as encode
        encode(wav,directory/'blocks-m4a',30,shutil.which('ffmpeg'))
    folder = directory/('blocks' if fmt=='wav' else 'blocks-m4a')
    files = {'/fixtures/'+p.relative_to(directory).as_posix():p for p in folder.rglob('*.'+fmt)}
    digest = sha256()
    for name in sorted(files):
        digest.update(name.encode())
        digest.update(files[name].read_bytes())
    for path in [ROOT/'blocks.html', ROOT/'score-first.css', *list((ROOT/'src').glob('*.js'))]:
        files['/'+path.relative_to(ROOT).as_posix()] = path
    return files, digest.hexdigest()


def settings(song, fmt, frame, tempo, pitch):
    require(fmt in ('wav','m4a') and type(frame) is int and 0<=frame<30*48000)
    require(tempo in range(50,126,5) and pitch in range(-6,7))
    return dict(song=song,format=fmt,version='0.0.40',frame=frame,tempo=tempo,pitch=pitch)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size',type=int,choices=range(2,9),default=2)
    parser.add_argument('--format',choices=['wav','m4a'],default='wav')
    parser.add_argument('--frame',type=int,default=0)
    parser.add_argument('--tempo',type=int,default=100)
    parser.add_argument('--pitch',type=int,default=0)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        files,song=fixtures(Path(tmp),args.format)
        group=Session(args.size,settings(song,args.format,args.frame,args.tempo,args.pitch))
        with GroupServer(group,files) as server:
            print('http://'+server.host+'/blocks.html?group=1&test='+args.format+'&parallel=8&buffer=auto&dsp=1')
            for i,key in enumerate(group.keys):
                print('Participant' if i else 'Controller',i+1,key,flush=True)
            server.serve_forever()
