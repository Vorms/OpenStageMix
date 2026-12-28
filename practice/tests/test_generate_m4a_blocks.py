"""Fixture-only checks; real AAC codec test is a separate optional preflight."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import generate_m4a_blocks as m4a


class GenerateM4aTests(unittest.TestCase):
    def test_padding_and_alignment_probe(self):
        self.assertEqual(m4a.PAD_FRAMES, 640)
        self.assertEqual(m4a.ENCODED_FRAMES % 1024, 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.wav"
            m4a.write_probe(path)
            m4a.validate_wav(path)
            with wave.open(str(path), "rb") as wav:
                data = wav.readframes(m4a.FRAMES)
            self.assertEqual(data[:(m4a.MARKERS[0]-2048)*2], bytes((m4a.MARKERS[0]-2048)*2))
            self.assertNotEqual(data[(m4a.MARKERS[0]-1024)*2:(m4a.MARKERS[0]+1024)*2], bytes(4096))

    def test_invalid_input_and_existing_output_are_rejected_before_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"src"
            output = Path(tmp)/"out"
            output.mkdir()
            with patch.object(m4a, "encode") as encoder:
                with self.assertRaisesRegex(ValueError, "Output already exists"):
                    m4a.generate(source, output, 30)
                output.rmdir()
                with self.assertRaises(FileNotFoundError):
                    m4a.generate(source, output, 30)
                encoder.assert_not_called()
            self.assertFalse(output.exists())

    def test_invalid_wav_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"invalid.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((2,2,48000,0,"NONE","not compressed"))
                wav.writeframes(bytes(16))
            with self.assertRaisesRegex(ValueError, "Expected 5 s mono"):
                m4a.validate_wav(path)
