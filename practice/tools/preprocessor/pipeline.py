"""Prepare a private fixture bundle without changing source files or playback."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tempfile
import wave

from generate_block_fixtures import BLOCK_SECONDS, RATE, TRACKS
from generate_m4a_blocks import BITRATE, FRAMES, PAD_FRAMES, encode, write_probe

EXTENSIONS = frozenset({".wav", ".m4a", ".mp3", ".flac"})
DURATIONS = (30, 300, 600)
SAMPLE_BYTES = 2
BLOCK_BYTES = FRAMES * SAMPLE_BYTES


@dataclass(frozen=True)
class Stem:
    """Source metadata; channel count is restricted to mono or stereo."""
    path: Path
    channels: int
    sample_rate: int


class AudioConverter:
    """Inspect and decode full source tracks to a common mono PCM16 grid."""

    def __init__(self, ffmpeg="ffmpeg", ffprobe="ffprobe"):
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe

    def inspect(self, path):
        """Reject ambiguous stream selection and unsupported channel layouts."""
        result = subprocess.run([
            self.ffprobe, "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=channels,sample_rate", "-of", "json", str(path)
        ], check=True, capture_output=True, text=True)
        streams = json.loads(result.stdout)["streams"]
        if len(streams) != 1:
            raise ValueError(f"Expected exactly one audio stream: {path.name}")
        channels = int(streams[0]["channels"])
        rate = int(streams[0]["sample_rate"])
        if channels not in (1, 2) or rate <= 0:
            raise ValueError(f"Expected mono or stereo audio: {path.name}")
        return Stem(path, channels, rate)

    def decode(self, stem, target):
        """Resample once per complete stem; return exact output frame count."""
        filters = ["-af", "pan=mono|c0=0.5*c0+0.5*c1"] if stem.channels == 2 else []
        subprocess.run([
            self.ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror",
            "-n", "-i", str(stem.path), "-map", "0:a:0", *filters,
            "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le",
            "-f", "s16le", str(target)
        ], check=True)
        size = target.stat().st_size
        if size == 0 or size % SAMPLE_BYTES:
            raise ValueError(f"Invalid decoded PCM: {stem.path.name}")
        return size // SAMPLE_BYTES


def validate_inputs(paths, seconds):
    """Preserve explicit input order; reject duplicates and unsupported files."""
    if seconds is not None and seconds not in DURATIONS:
        raise ValueError(f"Duration must be one of {DURATIONS} seconds")
    paths = [Path(path).resolve(strict=True) for path in paths]
    if not 1 <= len(paths) <= TRACKS:
        raise ValueError(f"Select 1–{TRACKS} aligned audio stems")
    if len(set(paths)) != len(paths):
        raise ValueError("Duplicate source file")
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            raise ValueError(f"Unsupported source: {path.name}")
    return paths


def full_song_seconds(frames):
    """Return the bounded grid duration without cropping any source frames."""
    if not isinstance(frames, int) or frames <= 0:
        raise ValueError("Invalid source frame count")
    seconds = max(2, (frames + FRAMES - 1) // FRAMES) * BLOCK_SECONDS
    if seconds > max(DURATIONS):
        raise ValueError("Full song exceeds the ten-minute playback limit")
    return seconds


class FixtureWriter:
    """Write exact 44-byte-header WAV chunks and optionally matching AAC chunks."""

    def __init__(self, root, seconds, ffmpeg, with_aac):
        self.root = root
        self.block_count = seconds // BLOCK_SECONDS
        self.ffmpeg = ffmpeg
        self.with_aac = with_aac
        self.wav_bytes = 0
        self.aac_bytes = 0

    def prepare(self):
        """Initialize the AAC probe using the existing validated fixture encoder."""
        if self.with_aac:
            directory = self.root / "blocks-m4a"
            directory.mkdir()
            probe = self.root / "probe.wav"
            write_probe(probe)
            self.aac_bytes += encode(probe, directory / "probe.m4a", self.ffmpeg)
            probe.unlink()

    def write_track(self, number, source=None):
        """Copy consecutive PCM blocks; pad only the selected test's trailing silence."""
        for index in range(self.block_count):
            relative = Path(f"block-{index:03}") / f"track-{number:02}.wav"
            target = self.root / "blocks" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            data = source.read(BLOCK_BYTES) if source is not None else b""
            data = data.ljust(BLOCK_BYTES, b"\0")
            with wave.open(str(target), "wb") as output:
                output.setparams((1, SAMPLE_BYTES, RATE, 0, "NONE", "not compressed"))
                output.writeframes(data)
            self.wav_bytes += target.stat().st_size
            if self.with_aac:
                encoded = self.root / "blocks-m4a" / relative.with_suffix(".m4a")
                encoded.parent.mkdir(parents=True, exist_ok=True)
                self.aac_bytes += encode(target, encoded, self.ffmpeg)


def new_output(directory):
    """Apply the same private destination policy to all CLI modes."""
    requested_output = Path(directory)
    if requested_output.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    output = requested_output.resolve()
    project = Path(__file__).resolve().parents[3]
    private = project / "practice" / "fixtures"
    if output.is_relative_to(project) and not output.is_relative_to(private):
        raise ValueError("Repository-local imports must be under practice/fixtures")
    if output.exists():
        raise ValueError("Output exists; preserve or rename the previous bundle")
    return output


def write_manifest(stage, manifest):
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    # Keep each format's metadata beside its audio so activation moves
    # them together; root copy remains the operator-facing manifest.
    (stage / "manifest.json").write_text(manifest_text, encoding="utf-8")
    for info in manifest["formats"].values():
        (stage / info["directory"] / "manifest.json").write_text(
            manifest_text, encoding="utf-8")


class Preprocessor:
    """Create an all-or-nothing private import bundle from aligned stems.

    Existing bundles are never overwritten. The caller explicitly chooses the
    playback duration and stereo downmix policy; input tracks must already
    share a timeline, with identical decoded lengths after resampling.
    """

    def __init__(self, converter=None):
        self.converter = converter or AudioConverter()

    def prepare(self, paths, output, seconds=30, with_aac=True, downmix_stereo=False):
        """Return the JSON manifest; publish output only after all tracks succeed."""
        paths = validate_inputs(paths, seconds)
        output = new_output(output)
        stems = [self.converter.inspect(path) for path in paths]
        if not downmix_stereo and any(stem.channels == 2 for stem in stems):
            raise ValueError("Stereo stems require explicit --downmix-stereo consent")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".practice-import-", dir=output.parent) as tmp:
            work = Path(tmp)
            stage = work / "bundle"
            stage.mkdir()
            expected_frames = None
            # One decoded track on disk at a time, with one block read in RAM.
            raw = work / "source.pcm"
            for number, stem in enumerate(stems, 1):
                frames = self.converter.decode(stem, raw)
                if expected_frames is None:
                    expected_frames = frames
                    if seconds is None:
                        seconds = full_song_seconds(frames)
                    writer = FixtureWriter(stage, seconds, self.converter.ffmpeg, with_aac)
                    writer.prepare()
                elif frames != expected_frames:
                    raise ValueError(
                        f"Unaligned decoded lengths: {stem.path.name} has {frames} frames; "
                        f"expected {expected_frames}. Align stems before import."
                    )
                with raw.open("rb") as stream:
                    writer.write_track(number, stream)
                raw.unlink()
            for number in range(len(stems) + 1, TRACKS + 1):
                writer.write_track(number)
            manifest = self._manifest(stems, expected_frames, seconds, writer)
            write_manifest(stage, manifest)
            if output.exists():
                raise ValueError("Output appeared during import; refusing replacement")
            stage.rename(output)
        return manifest

    @staticmethod
    def _manifest(stems, frames, seconds, writer):
        """Private metadata, with no absolute source paths or inferred labels."""
        tracks = [
            {"number": i, "name": stem.path.stem, "source_filename": stem.path.name,
             "source_channels": stem.channels,
             "source_sample_rate": stem.sample_rate, "silent": False}
            for i, stem in enumerate(stems, 1)
        ]
        tracks.extend({"number": i, "name": f"Silent {i}", "source_filename": None, "silent": True}
                      for i in range(len(stems) + 1, TRACKS + 1))
        target_frames = seconds * RATE
        formats = {"wav": {"directory": "blocks", "bytes": writer.wav_bytes}}
        if writer.with_aac:
            formats["m4a"] = {"directory": "blocks-m4a", "bytes_including_probe": writer.aac_bytes,
                              "bitrate": BITRATE, "tail_pad_frames": PAD_FRAMES,
                              "probe": "probe.m4a"}
        return {"schema_version": 2, "sample_rate": RATE, "channels": 1,
                "pcm_bits": 16, "block_seconds": BLOCK_SECONDS,
                "block_count": writer.block_count, "duration_seconds": seconds,
                "source_frames": frames, "played_source_frames": min(frames, target_frames),
                "trimmed_frames": max(0, frames - target_frames),
                "silence_pad_frames": max(0, target_frames - frames),
                "source_track_count": len(stems), "tracks": tracks, "formats": formats}
