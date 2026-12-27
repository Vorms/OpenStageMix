"""Regression and audible-fixture tests; no audio hardware required."""
import math
from pathlib import Path
import struct
import tempfile
import unittest
import wave

from tools.generate_test_audio import generate, tone_cycle


class GeneratorTests(unittest.TestCase):
    def test_default_impulse_pattern_unchanged(self):
        for rate in (44100, 48000):
            with self.subTest(rate=rate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                generate(root, rate, 2, 2, False)
                for track in range(2):
                    expected = bytearray(rate * 2)
                    struct.pack_into("<h", expected, 2 * round(rate * (0.1 + 0.035 * track)), 16000)
                    with wave.open(str(root / f"track-{track+1:02}.wav"), "rb") as source:
                        self.assertEqual(source.getparams()[:4], (1, 2, rate, 2 * rate))
                        self.assertEqual(source.readframes(2 * rate), expected * 2)

    def test_tone_slots_and_frequencies(self):
        rate = 48000
        count = 16
        slot = rate // 4
        duration = rate // 5
        for track in range(count):
            with self.subTest(track=track):
                data = tone_cycle(rate, track, count)
                samples = [value for (value,) in struct.iter_unpack("<h", data)]
                self.assertEqual(len(samples), slot * count)
                start = track * slot
                self.assertFalse(any(samples[:start]))
                self.assertFalse(any(samples[start + duration:]))
                tone = samples[start:start + duration]
                self.assertEqual(tone[0], 0)
                self.assertEqual(tone[-1], 0)
                self.assertLessEqual(max(map(abs, tone)), 16000)
                self.assertGreater(max(map(abs, tone)), 15000)
                rms = math.sqrt(sum(value * value for value in tone) / duration)
                self.assertGreater(rms, 9000)
                # Count positive-going crossings in the full-amplitude interval.
                middle = tone[480:-480]
                crossings = sum(a <= 0 < b for a, b in zip(middle, middle[1:]))
                self.assertAlmostEqual(crossings / (len(middle) / rate), 440 + 55 * track, delta=7)

    def test_tone_wav_exact_length_and_repeat_partial_cycle(self):
        for rate in (44100, 48000):
            with self.subTest(rate=rate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                generate(root, rate, 5, 8, False, "tone")
                for track in range(8):
                    cycle = tone_cycle(rate, track, 8)
                    expected = cycle * 2 + cycle[:rate * 2]
                    path = root / f"track-{track+1:02}.wav"
                    with wave.open(str(path), "rb") as source:
                        self.assertEqual(source.getparams()[:4], (1, 2, rate, 5 * rate))
                        self.assertEqual(source.readframes(5 * rate), expected)
                    self.assertEqual(path.stat().st_size, 44 + 5 * rate * 2)

    def test_invalid_mode_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                generate(Path(directory), 48000, 1, 1, False, "unknown")


if __name__ == "__main__":
    unittest.main()
