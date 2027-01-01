import json
from pathlib import Path
import unittest
from tools.group_server import Session, settings, ACK_MARGIN, LEASE


class Protocol(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.opts = settings('test','wav',0,100,0)
        self.s = Session(2,self.opts,lambda:self.t)
        self.seq = [0,0]

    def test_advertised_version_matches_player(self):
        package = Path(__file__).resolve().parents[1] / "package.json"
        self.assertEqual(self.opts["version"], json.loads(package.read_text(encoding="utf-8"))["version"])

    def send(self,i,op,**overrides):
        self.seq[i]+=1
        p=dict(v=1,key=self.s.keys[i],client=str(i)*36,type=op,
               generation=None if op=='join' else self.s.generation,
               seq=self.seq[i],data=self.opts if op=='ready' else {})
        self.s.accept(dict(p,**overrides))

    def ready(self):
        for i in range(2):
            self.send(i,'join')
            self.send(i,'ready')

    def test_roles_replay_and_disjoint_sessions(self):
        self.ready()
        for args in [dict(key='foreign'),dict(generation=Session(2,self.opts).generation),
                     dict(client='z'*36),dict(seq=1),dict(seq=True),dict(extra=1)]:
            with self.assertRaises(ValueError):
                self.send(0,'poll',**args)
        for op in ['stop','launch','seek','join']:
            with self.assertRaises(ValueError):
                self.send(1,op)
        self.send(0,'launch')
        t=self.s.target
        self.t+=50
        self.send(0,'launch',seq=self.seq[0])
        self.assertEqual(self.s.target,t)
        for i in range(2):
            self.send(i,'ack')
        self.assertEqual(self.s.phase,'commit')
        self.send(1,'abort')
        self.assertEqual(self.s.phase,'abort')

    def test_expiry_and_lost_ack(self):
        self.ready()
        self.send(0,'launch')
        self.send(0,'ack')
        self.t+=800
        for i in range(2):
            self.send(i,'poll')
        self.t=self.s.target-ACK_MARGIN
        self.send(1,'ack')
        self.assertEqual(self.s.phase,'abort')

    def test_disconnect_after_commit(self):
        self.ready()
        self.send(0,'launch')
        for i in range(2):
            self.send(i,'ack')
        self.t=LEASE+1
        self.s.tick()
        self.assertEqual(self.s.phase,'abort')

    def test_mismatch_and_roster(self):
        for n in (1,9):
            with self.assertRaises(ValueError):
                Session(n,self.opts)
        self.send(0,'join')
        for k in self.opts:
            with self.assertRaises(ValueError):
                self.send(0,'ready',data={**self.opts,k:'different'})
        self.send(0,'ready')
        with self.assertRaises(ValueError):
            self.send(0,'launch')
        self.assertEqual(self.s.phase,'prepare')
