import struct
import math
import unittest
from tools.generate_block_fixtures import block_pcm, track_cycle, RATE, BLOCK_SECONDS, PEAK, TRACKS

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

    def test_smooth_blocks_preserve_phase_and_reduce_summed_crest(self):
        cycles = [track_cycle(track, "smooth") for track in range(TRACKS)]
        self.assertEqual(len({bytes(cycle) for cycle in cycles}), TRACKS)
        for cycle in cycles:
            joined = b"".join(block_pcm(cycle, i) for i in range(6))
            self.assertEqual(joined, (cycle * 5)[:30 * RATE * 2])
            self.assertLessEqual(max(abs(s[0]) for s in struct.iter_unpack("<h", cycle)), PEAK)
        # One second contains a whole number of all harmonic cycles.
        mixed = [0] * RATE
        for cycle in cycles:
            for i, (sample,) in enumerate(struct.iter_unpack("<h", cycle[:RATE*2])):
                mixed[i] += sample
        rms = math.sqrt(sum(s*s for s in mixed) / len(mixed))
        crest = max(map(abs, mixed)) / rms
        self.assertGreater(rms, 0)
        self.assertLess(crest, 2.2)

    def test_original_mode_remains_default(self):
        self.assertEqual(track_cycle(3), track_cycle(3, "beating"))
        with self.assertRaises(ValueError):
            track_cycle(0, "invalid")
