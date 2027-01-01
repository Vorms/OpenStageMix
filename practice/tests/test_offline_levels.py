"""Synthetic signals only. Exercise the offline CLI and the actual codec boundary."""
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from preprocessor.levels import gain_plan, measure, sum_tracks, TARGET_DBTP
from preprocessor.offline import prepare_levels
from preprocessor.pipeline import AudioConverter
from preprocessor.verification import (decode_aac, fingerprint, require_headroom, require_consistent_gain,
                                       verify_probe)

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def signal(path, amplitude, frames=48000, rate=48000, stereo=False):
    """Periodic 1 kHz quadrature-free sine with a deterministic sample grid."""
    period = [round(amplitude * math.sin(2*math.pi*i/48)) for i in range(48)]
    if stereo:
        period = [v for x in period for v in (x, -x)]
    with wave.open(str(path), "wb") as w:
        w.setparams((2 if stereo else 1, 2, rate, 0, "NONE", ""))
        raw = struct.pack(f"<{len(period)}h", *period)
        w.writeframes((raw * (frames // 48 + 1))[:frames * w.getnchannels() * 2])
    return path


class Policy(unittest.TestCase):
    def plan(self, peak, cap=12, reserve=0.5):
        return gain_plan({"max_true_peak_dbtp": peak, "tracks": [],
                          "reference": {"silent": False, "true_peak_dbtp": peak}}, cap, reserve)

    def test_round_down_and_cap(self):
        self.assertEqual(self.plan(-30)["candidate_db"], 12)
        self.assertEqual(self.plan(-30, 4)["candidate_db"], 4)
        self.assertEqual(self.plan(-2.234)["candidate_db"], -1.27)
        self.assertEqual(self.plan(-21, 0)["candidate_db"], 0)
        weak = {"max_true_peak_dbtp": -5, "tracks": [],
                "reference": {"silent": False, "true_peak_dbtp": -50}}
        self.assertIn("near_cancellation", gain_plan(weak, 12)["review"])
        for value in (math.nan, math.inf, -1, 13):
            with self.assertRaises(ValueError):
                self.plan(-10, value)
        with self.assertRaises(ValueError):
            self.plan(-10, reserve=-1)

    def test_fail_closed_after_encoding_or_duplicate_gain(self):
        for fmt in ("wav", "m4a"):
            outputs = {key: {"max_true_peak_dbtp": -3} for key in ("wav", "m4a")}
            require_headroom(outputs)
            outputs[fmt]["max_true_peak_dbtp"] = -2.999
            with self.assertRaisesRegex(ValueError, fmt):
                require_headroom(outputs)
        track = {"sample_peak_dbfs": -20, "rms_dbfs": -23, "silent": False}
        source = {"tracks": [track], "reference": track}
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            require_consistent_gain(source, {"wav": source, "m4a": source}, 2)

    def test_short_decode_and_empty_probe_rejected(self):
        with patch("preprocessor.verification.run", return_value=b""):
            with self.assertRaisesRegex(ValueError, "grid"):
                decode_aac("unused", "unused")
        with patch("preprocessor.verification.decode_aac", return_value=bytes(240000*4)):
            with self.assertRaisesRegex(ValueError, "marker"):
                verify_probe("unused", "unused")


@unittest.skipUnless(FFMPEG and FFPROBE, "needs ffmpeg and ffprobe")
class Offline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.converter = AudioConverter(FFMPEG, FFPROBE)

    def prepare(self, paths, dest="out", **kwargs):
        return prepare_levels(self.converter, paths, self.root / dest, **kwargs)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(TOOLS / "preprocess_song.py"),
                               *map(str, args)], text=True, capture_output=True)

    def test_true_peak_above_full_scale_and_boundary(self):
        path = self.root / "inter.f32"
        path.write_bytes(struct.pack("<ffff", .8, .8, -.8, -.8)*12000)
        single = measure(FFMPEG, path, 48000, 48000)
        self.assertLess(single["sample_peak_dbfs"], 0)
        self.assertGreater(single["true_peak_dbtp"], 1)
        mix = sum_tracks(FFMPEG, [path, path], self.root / "sum.f32")
        double = measure(FFMPEG, mix, 48000, 48000)
        self.assertAlmostEqual(double["true_peak_dbtp"] - single["true_peak_dbtp"],
                               20*math.log10(2), places=4)
        # Overshoot exists only when interpolation spans the block edge.
        path.write_bytes(bytes(239999*4) + struct.pack("<ff", .7, .7) + bytes(1000*4))
        boundary = measure(FFMPEG, path, 241001, 241001)
        self.assertGreater(boundary["true_peak_dbtp"], boundary["sample_peak_dbfs"] + 1)
        self.assertEqual(boundary["seam_steps"], [0])

    def test_review_silence_noise_clipping_and_cancellation(self):
        silent = signal(self.root / "zero.wav", 0)
        self.assertEqual(self.prepare([silent])["plan"]["candidate_db"], 0)
        with self.assertRaisesRegex(ValueError, "Silent input"):
            self.prepare([silent], "reject", apply=True, reviewed=True)
        quiet = signal(self.root / "quiet.wav", 3)
        with self.assertRaisesRegex(ValueError, "very_low_level"):
            self.prepare([quiet], "reject", apply=True)
        noise = self.root / "noise.wav"
        with wave.open(str(noise), "wb") as w:
            w.setparams((1, 2, 48000, 0, "NONE", ""))
            w.writeframes(struct.pack("<hh", 1500, -1500)*24000)
        self.assertIn("possible_noise_1", self.prepare([noise], "noise")["plan"]["review"])
        hot = signal(self.root / "hot.wav", 32767)
        self.assertIn("possible_source_clipping", self.prepare([hot], "hot")["plan"]["review"])
        a = signal(self.root / "a.wav", 29000)
        b = signal(self.root / "b.wav", -29000)
        report = self.prepare([a, b], "cancel")
        self.assertTrue(report["source"]["reference"]["silent"])
        self.assertIn("reference_cancels", report["plan"]["review"])
        self.assertLess(report["plan"]["candidate_db"], 0)
        self.assertFalse((self.root / "reject").exists())

    def test_cli_legacy_and_analysis_only(self):
        p = signal(self.root / "tone.wav", 1000)
        out = self.root / "analysis"
        args = [p, "--full-song", "--output", out, "--analyze-only"]
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([f.name for f in out.iterdir()], ["audio-analysis.json"])
        meta = json.loads((out / "audio-analysis.json").read_text())
        self.assertFalse(meta["gain_applied"])
        self.assertIsNone(meta["source"]["music_only_lufs"])
        self.assertEqual(meta["plan"]["candidate_db"], 12)
        self.assertNotEqual(self.cli(*args).returncode, 0)
        self.assertNotEqual(self.cli(p, "--seconds", 30, "--apply-common-gain").returncode, 0)
        old = self.root / "legacy"
        result = self.cli(p, "--full-song", "--output", old, "--wav-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((old / "audio-analysis.json").exists())
        with wave.open(str(old / "blocks/block-000/track-01.wav")) as w:
            self.assertEqual(struct.unpack("<13h", w.readframes(13))[-1], 1000)

    def test_stereo_consent_alignment_roles_and_no_overwrite(self):
        p = signal(self.root / "stereo.wav", 12000, frames=44100, rate=44100, stereo=True)
        with self.assertRaisesRegex(ValueError, "downmix"):
            self.prepare([p])
        with self.assertRaisesRegex(ValueError, "role"):
            self.prepare([p], roles=["unsupported"])
        report = self.prepare([p], downmix_stereo=True)
        self.assertEqual(report["source_frames"], 48000)
        self.assertTrue(report["source"]["reference"]["silent"])
        self.assertIsNotNone(report["source"]["tracks"][0]["input_sample_peak_dbfs"])
        q = signal(self.root / "short.wav", 500, frames=47999)
        with self.assertRaisesRegex(ValueError, "Unaligned"):
            self.prepare([p, q], "bad", downmix_stereo=True)
        with self.assertRaisesRegex(ValueError, "exists"):
            self.prepare([q], "short.wav", apply=True)
        self.assertFalse((self.root / "bad").exists())

    def test_reviewed_quiet_tone_has_bounded_positive_gain(self):
        p = signal(self.root / "quiet.wav", 32)
        report = self.prepare([p], apply=True, reviewed=True)
        self.assertEqual(report["applied_common_gain_db"], 12)
        self.assertEqual(report["plan"]["review"], ["very_low_level_1"])
        self.assertTrue(report["input_review_confirmed"])
        self.assertTrue(report["verified"])

    def test_correlated_mix_attenuation_and_padding(self):
        paths = [signal(self.root / f"{i}.wav", amp) for i, amp in enumerate((29000, 29000, 0))]
        original = paths[0].read_bytes()
        base = self.prepare(paths[:2], "two")
        report = self.prepare(paths, apply=True)
        self.assertEqual(base["plan"], report["plan"])
        self.assertGreater(report["source"]["reference"]["sample_peak_dbfs"], 0)
        self.assertLess(report["applied_common_gain_db"], 0)
        self.assertEqual(report["recommended_playback_gain_db"], 0)
        self.assertEqual(paths[0].read_bytes(), original)
        for codec in ("wav", "m4a"):
            stats = report["outputs"][codec]
            self.assertTrue(stats["tracks"][2]["silent"])
            self.assertLessEqual(stats["max_true_peak_dbtp"], TARGET_DBTP)
            self.assertFalse(stats["reference"]["possible_clipping"])

    def test_shared_boost_across_seam_and_determinism(self):
        paths = [signal(self.root / f"tone{i}.wav", a, 249731) for i, a in enumerate((1200, 600))]
        args = [*paths, "--full-song", "--apply-common-gain", "--roles", "music,guide",
                "--boost-cap-db", "6"]
        for directory in ("first", "second"):
            result = self.cli(*args, "--output", self.root / directory)
            self.assertEqual(result.returncode, 0, result.stderr)
        out = self.root / "first"
        raw = (out / "audio-analysis.json").read_bytes()
        self.assertEqual(raw, (self.root / "second/audio-analysis.json").read_bytes())
        report = json.loads(raw)
        self.assertEqual(report["applied_common_gain_db"], 6)
        self.assertTrue(report["gain_applied"])
        self.assertEqual(report["source_frames"], 249731)
        self.assertEqual(report["grid_frames"], 480000)
        self.assertEqual(len(report["bundle_sha256"]), 64)
        self.assertEqual(fingerprint(out), report["bundle_sha256"])
        self.assertNotEqual(report["source"]["music_only_lufs"],
                            report["source"]["reference"]["integrated_lufs"])
        comparison = report["outputs"]["comparison"]
        self.assertTrue(comparison["wav_pcm_exact"])
        self.assertEqual(comparison["excluded_aac_tail_per_block"], 640)
        self.assertLess(abs(comparison["reference"]["aac_minus_wav_rms_db"]), .2)
        for fmt in ("wav", "m4a"):
            x, y = report["outputs"][fmt]["tracks"]
            self.assertAlmostEqual(x["rms_dbfs"] - y["rms_dbfs"], 6.02, delta=.1)
        for j in (0, 1):
            with wave.open(str(out / f"blocks/block-{j:03}/track-01.wav")) as w:
                self.assertEqual(w.getnframes(), 240000)
                self.assertEqual(struct.unpack("<13h", w.readframes(13))[-1],
                                 round(1200*10**.3))
        with self.assertRaisesRegex(ValueError, "exists"):
            self.prepare(paths, "first", apply=True)

    def test_sixteen_in_phase_float_inputs_and_guide_safety(self):
        paths = [signal(self.root / f"tone{i}.wav", 4096) for i in range(16)]
        report = self.prepare(paths, roles=["music"] * 14 + ["click", "guide"])
        source = report["source"]
        stem = source["tracks"][0]["true_peak_dbtp"]
        self.assertAlmostEqual(source["reference"]["true_peak_dbtp"] - stem,
                               20*math.log10(16), places=4)
        self.assertLessEqual(report["plan"]["candidate_db"] + source["max_true_peak_dbtp"],
                             TARGET_DBTP)
        self.assertGreater(source["reference"]["integrated_lufs"], source["music_only_lufs"])

    def test_real_aac_zero_reserve_checks_measured_peak(self):
        # AAC overshoot depends on the installed encoder. Both safe outcomes
        # must be possible, and an unsafe measured bundle must never appear.
        p = signal(self.root / "edge.wav", 16384, 259200)
        try:
            report = self.prepare([p], apply=True, reserve=0)
        except ValueError as exc:
            self.assertIn("above -3.0 dBTP ceiling", str(exc))
            self.assertFalse((self.root / "out").exists())
        else:
            for fmt in ("wav", "m4a"):
                self.assertLessEqual(report["outputs"][fmt]["max_true_peak_dbtp"], TARGET_DBTP)

    def test_overshoot_never_publishes(self):
        p = signal(self.root / "gain.wav", 3000)
        bad = {"wav": {"max_true_peak_dbtp": -3.2}, "m4a": {"max_true_peak_dbtp": -2.8}}
        with patch("preprocessor.offline.verify", return_value=bad):
            with self.assertRaisesRegex(ValueError, "m4a measured"):
                self.prepare([p], apply=True)
        self.assertFalse((self.root / "out").exists())
        self.assertEqual(list(self.root.iterdir()), [p])
