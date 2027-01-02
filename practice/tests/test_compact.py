import json
import unittest
from uuid import uuid4

from test_http_library import fixture
from library_server import check_compact_report, grid


class Compact(unittest.TestCase):
    def test_counts_ids_and_report(self):
        for n in (0, 1, 3, 16, 17):
            m = json.loads(fixture()[0]['/root/item/bundle/manifest.json'])
            ids = [str(uuid4()) for _ in range(n)]
            m.update(schema_version=3, source_track_count=n,
                     tracks=[dict(m['tracks'][0], number=i+1, id=k) for i, k in enumerate(ids)])
            if n in (0, 17):
                with self.assertRaises(ValueError):
                    list(grid(m))
                continue
            self.assertEqual(len(list(grid(m))), 4*n+4)
            report = dict(schema_version=2, preprocessor_version='0.0.41', mode='common_gain',
                          verified=True, gain_applied=True, recommended_playback_gain_db=0,
                          total_slots=n, track_ids=ids, sample_rate=48000, grid_frames=480000,
                          source_frames=480000, reference_gains_db=[0]*n, roles=['music']*n,
                          outputs={fmt: dict(tracks=[{}]*n) for fmt in ('wav', 'm4a')})
            check_compact_report(m, report)
            for patch in [dict(track_ids=[str(uuid4())]*n), dict(total_slots=n+1),
                          dict(roles=[]), dict(schema_version=1)]:
                with self.assertRaises(ValueError):
                    check_compact_report(m, {**report, **patch})
            m['tracks'][0]['silent'] = True
            with self.assertRaises(ValueError):
                list(grid(m))

    def test_named_siblings(self):
        from library_server import caption, published_id
        parent = str(uuid4())
        for name in ('Guide & click', 'Full <mix>'):
            song = dict(id=str(uuid4()), version=1, published=True, revision='v1',
                        title='Song', parent_song_id=parent, production_name=name)
            self.assertNotEqual(published_id(song), parent)
            self.assertNotIn('<mix>', caption(song))
            self.assertIn('Song', caption(song))
            with self.assertRaises(ValueError):
                published_id(dict(song, parent_song_id=song['id']))
