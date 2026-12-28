"""Unit and real FFmpeg integration checks for the private import pipeline."""
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from preprocessor.pipeline import AudioConverter, FixtureWriter, Preprocessor, validate_inputs, full_song_seconds
from generate_m4a_blocks import validate_wav, ENCODED_FRAMES

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def write_source(path, frames, channels=1, rate=48000):
    """Deterministic non-musical ramp with variation across a block edge."""
    with wave.open(str(path), "wb") as output:
        output.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        for start in range(0, frames, 48000):
            samples = [((i % 1009) - 500) * 8
                       for i in range(start, min(start + 48000, frames))]
            if channels == 2:
                samples = [value for sample in samples for value in (sample, -sample)]
            output.writeframes(struct.pack(f"<{len(samples)}h", *samples))


class PreprocessorUnitTests(unittest.TestCase):
    def test_input_validation_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ("b.wav", "a.M4A"))
            a.touch()
            b.touch()
            self.assertEqual(validate_inputs([a, b], 30), [a, b])
            for paths, seconds in [([], 30), ([a, a], 30), ([a], 31),
                                   ([a] * 17, 30)]:
                with self.subTest(paths=paths, seconds=seconds), self.assertRaises(ValueError):
                    validate_inputs(paths, seconds)
            unsupported = Path(tmp) / "score.pdf"
            unsupported.touch()
            with self.assertRaises(ValueError):
                validate_inputs([unsupported], 30)

    def test_full_song_grid(self):
        self.assertEqual(full_song_seconds(1), 10)
        self.assertEqual(full_song_seconds(48000 * 180 + 1), 185)
        self.assertEqual(full_song_seconds(48000 * 600), 600)
        with self.assertRaises(ValueError):
            full_song_seconds(48000 * 600 + 1)

    def test_writer_exact_grid_and_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            writer = FixtureWriter(Path(tmp), 10, "unused", False)
            pcm = b"\x01\x02" * 240000 + b"\x03\x04"
            writer.write_track(1, io.BytesIO(pcm))
            writer.write_track(2)
            for index in range(2):
                path = Path(tmp) / f"blocks/block-{index:03}/track-01.wav"
                validate_wav(path)
                self.assertEqual(path.stat().st_size, 480044)
                with wave.open(str(path), "rb") as wav:
                    expected = pcm[:480000] if index == 0 else pcm[480000:].ljust(480000, b"\0")
                    self.assertEqual(wav.readframes(240000), expected)
                with wave.open(str(path.with_name("track-02.wav")), "rb") as silent:
                    self.assertEqual(silent.readframes(240000), bytes(480000))


@unittest.skipUnless(FFMPEG and FFPROBE, "FFmpeg and ffprobe required for integration")
class PreprocessorIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.converter = AudioConverter(FFMPEG, FFPROBE)
        self.processor = Preprocessor(self.converter)

    def test_end_to_end_wav_aac_and_manifest(self):
        a, b = self.root / "03-Échantillon.WAV", self.root / "02_Unknown.name.wav"
        write_source(a, 240001)
        write_source(b, 240001, channels=2)
        original = a.read_bytes()
        output = self.root / "bundle"
        result = self.processor.prepare([a, b], output, downmix_stereo=True)
        self.assertEqual(a.read_bytes(), original)
        self.assertEqual(json.loads((output / "manifest.json").read_text()), result)
        self.assertEqual(result["schema_version"], 2)
        for directory in ("blocks", "blocks-m4a"):
            self.assertEqual((output / directory / "manifest.json").read_bytes(),
                             (output / "manifest.json").read_bytes())
        self.assertEqual([x["source_filename"] for x in result["tracks"][:2]],
                         ["03-Échantillon.WAV", "02_Unknown.name.wav"])
        self.assertTrue(all(x["source_filename"] is None for x in result["tracks"][2:]))
        self.assertEqual(result["source_frames"], 240001)
        self.assertEqual(result["silence_pad_frames"], 1440000 - 240001)
        self.assertEqual(result["source_track_count"], 2)
        self.assertEqual([x["name"] for x in result["tracks"][:2]], ["03-Échantillon", "02_Unknown.name"])
        self.assertTrue(all(x["silent"] for x in result["tracks"][2:]))
        wavs = sorted((output / "blocks").glob("block-*/*.wav"))
        aacs = sorted((output / "blocks-m4a").rglob("*.m4a"))
        self.assertEqual(len(wavs), 96)
        self.assertEqual(len(aacs), 97)
        for path in wavs:
            validate_wav(path)
        with wave.open(str(a), "rb") as source:
            pcm = source.readframes(240001)
        for index in range(6):
            with wave.open(str(output / f"blocks/block-{index:03}/track-01.wav"), "rb") as track:
                self.assertEqual(track.readframes(240000),
                                 pcm[index * 480000:(index + 1) * 480000].ljust(480000, b"\0"))
            for number in (2, 16):
                with wave.open(str(output / f"blocks/block-{index:03}/track-{number:02}.wav"), "rb") as track:
                    self.assertEqual(track.readframes(240000), bytes(480000))
        for path in (aacs[0], aacs[-1], output / "blocks-m4a/block-001/track-01.m4a"):
            decoded = subprocess.check_output([FFMPEG, "-v", "error", "-i", str(path),
                                               "-f", "f32le", "-c:a", "pcm_f32le", "-"])
            self.assertEqual(len(decoded), ENCODED_FRAMES * 4)
        self.assertEqual(result["formats"]["wav"]["bytes"], sum(p.stat().st_size for p in wavs))
        self.assertEqual(result["formats"]["m4a"]["bytes_including_probe"],
                         sum(p.stat().st_size for p in aacs))
        with self.assertRaisesRegex(ValueError, "Output exists"):
            self.processor.prepare([a], output)

    def test_reject_stereo_without_permission_and_mismatched_lengths(self):
        a, b = self.root / "a.wav", self.root / "b.wav"
        write_source(a, 4800)
        write_source(b, 4801, channels=2)
        output = self.root / "bundle"
        with self.assertRaisesRegex(ValueError, "downmix-stereo"):
            self.processor.prepare([a, b], output, with_aac=False)
        with self.assertRaisesRegex(ValueError, "Unaligned decoded lengths"):
            self.processor.prepare([a, b], output, with_aac=False, downmix_stereo=True)
        self.assertFalse(output.exists())
        self.assertEqual(list(self.root.glob(".practice-import-*")), [])

    def test_full_song_retains_all_samples(self):
        source = self.root / "full.wav"
        frames = 48000 * 11 + 1
        write_source(source, frames)
        output = self.root / "bundle"
        result = self.processor.prepare([source], output, seconds=None, with_aac=False)
        self.assertEqual(result["duration_seconds"], 15)
        self.assertEqual(result["played_source_frames"], frames)
        self.assertEqual(result["trimmed_frames"], 0)
        with wave.open(str(source), "rb") as original:
            pcm = original.readframes(frames)
        with wave.open(str(output / "blocks/block-002/track-01.wav"), "rb") as tail:
            self.assertEqual(tail.readframes(240000), pcm[960000:].ljust(480000, b"\0"))

    def test_resample_and_explicit_crop(self):
        a = self.root / "a.wav"
        write_source(a, 31 * 44100, rate=44100)
        output = self.root / "bundle"
        result = self.processor.prepare([a], output, with_aac=False)
        self.assertEqual(result["source_frames"], 31 * 48000)
        self.assertEqual(result["trimmed_frames"], 48000)
        self.assertEqual(result["silence_pad_frames"], 0)
        self.assertNotIn("m4a", result["formats"])
        self.assertFalse((output / "blocks-m4a").exists())
        self.assertEqual((output / "blocks/manifest.json").read_bytes(), (output / "manifest.json").read_bytes())

    def test_supported_compressed_inputs(self):
        source = self.root / "source.wav"
        write_source(source, 48000)
        for ext, codec in (("flac", "flac"), ("mp3", "libmp3lame"), ("m4a", "aac")):
            with self.subTest(ext=ext):
                path = self.root / f"stem.{ext}"
                subprocess.run([FFMPEG, "-v", "error", "-i", str(source),
                                "-c:a", codec, str(path)], check=True)
                stem = self.converter.inspect(path)
                raw = self.root / f"decoded-{ext}.pcm"
                frames = self.converter.decode(stem, raw)
                # Lossy containers can have distinct codec padding; never
                # infer alignment based on nominal duration.
                self.assertGreaterEqual(frames, 48000)
                self.assertLess(frames, 48000 + 2048)
                self.assertEqual(raw.stat().st_size, frames * 2)
                if ext == "flac":
                    with wave.open(str(source), "rb") as original:
                        self.assertEqual(raw.read_bytes(), original.readframes(48000))

    def test_invalid_audio_does_not_publish(self):
        a = self.root / "bad.wav"
        a.write_bytes(b"not audio")
        with self.assertRaises(subprocess.CalledProcessError):
            self.processor.prepare([a], self.root / "bundle", with_aac=False)
        self.assertFalse((self.root / "bundle").exists())


if __name__ == "__main__":
    unittest.main()
