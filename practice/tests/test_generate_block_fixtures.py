import struct
import unittest
from tools.generate_block_fixtures import block_pcm, track_cycle, RATE, BLOCK_SECONDS, PEAK

class BlockFixtureTests(unittest.TestCase):
    def test_blocks_preserve_continuous_waveform_and_length(self):
        cycle=track_cycle(0)
        joined=b''.join(block_pcm(cycle,i) for i in range(6))
        expected=(cycle*5)[:30*RATE*2]
        self.assertEqual(joined,expected)
        self.assertEqual(len(block_pcm(cycle,0)),RATE*BLOCK_SECONDS*2)
        self.assertLessEqual(max(abs(s[0]) for s in struct.iter_unpack('<h',cycle)),PEAK)
    def test_tracks_are_distinct_and_non_silent(self):
        first, second=track_cycle(0),track_cycle(1)
        self.assertNotEqual(first,second)
        self.assertTrue(any(first))
        self.assertTrue(any(second))
