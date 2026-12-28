"""Encode existing aligned local WAV fixtures as independently padded AAC-LC blocks."""
import argparse
import math
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import wave

from generate_block_fixtures import RATE, TRACKS, BLOCK_SECONDS

FRAMES = RATE * BLOCK_SECONDS
# AAC-LC has 1024-sample frames. Explicit tail padding avoids relying on
# browser-specific trimming of partial AAC frames at the end of a file.
PAD_FRAMES = (-FRAMES) % 1024
ENCODED_FRAMES = FRAMES + PAD_FRAMES
BITRATE = "128k"
MARKERS = (RATE, 4 * RATE)
MARKER_HALF_WIDTH = 2048
MAX_BYTES = 256 * 1024


def validate_wav(path):
    with wave.open(str(path), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate(),
                source.getnframes(), source.getcomptype()) != (1, 2, RATE, FRAMES, "NONE"):
            raise ValueError(f"Expected 5 s mono PCM16/48 kHz WAV: {path.name}")


def write_probe(path):
    """Two isolated windowed tone bursts; energy centroid identifies AAC priming."""
    data = bytearray(FRAMES * 2)
    for center, frequency in zip(MARKERS, (997, 1409)):
        for offset in range(-MARKER_HALF_WIDTH, MARKER_HALF_WIDTH + 1):
            window = (1 + math.cos(math.pi * offset / MARKER_HALF_WIDTH)) / 2
            value = round(16000 * window * math.sin(2 * math.pi * frequency * offset / RATE))
            struct.pack_into("<h", data, (center + offset) * 2, value)
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        output.writeframes(data)


def encode(source, target, ffmpeg):
    validate_wav(source)
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
                    "-i", str(source), "-af", f"apad=pad_len={PAD_FRAMES}",
                    "-c:a", "aac", "-profile:a", "aac_low", "-b:a", BITRATE,
                    "-movflags", "+faststart", "-movie_timescale", str(RATE),
                    str(target)], check=True)
    size = target.stat().st_size
    if not 0 < size <= MAX_BYTES:
        raise ValueError("Encoded M4A block exceeds fixture size limit")
    return size


def generate(source, output, seconds, ffmpeg="ffmpeg"):
    if seconds < 10 or seconds > 600 or seconds % BLOCK_SECONDS:
        raise ValueError("seconds must be 10–600 and divisible by 5")
    if output.exists():
        raise ValueError("Output already exists; preserve or rename the previous fixture set")
    # Validate all inputs before encoding; do not modify original WAV files.
    paths = [Path(f"block-{i:03}") / f"track-{j:02}.wav"
             for i in range(seconds // BLOCK_SECONDS) for j in range(1, TRACKS + 1)]
    for path in paths:
        validate_wav(source / path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aac-fixtures-", dir=output.parent) as tmp:
        staging = Path(tmp) / "output"
        staging.mkdir()
        probe = Path(tmp) / "probe.wav"
        write_probe(probe)
        encode(probe, staging / "probe.m4a", ffmpeg)
        total_bytes = 0
        for path in paths:
            target = staging / path.with_suffix(".m4a")
            target.parent.mkdir(exist_ok=True)
            total_bytes += encode(source / path, target, ffmpeg)
        staging.rename(output)
    return total_bytes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("fixtures/blocks"))
    parser.add_argument("--output", type=Path, default=Path("fixtures/blocks-m4a"))
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        parser.error("FFmpeg must be installed and on PATH")
    try:
        size = generate(args.source, args.output, args.seconds, ffmpeg)
    except (ValueError, OSError, wave.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"M4A fixture generation failed: {error}\n")
    print(f"Encoded {args.seconds // BLOCK_SECONDS * TRACKS} blocks: {size:,} bytes "
          f"({size * 8 / args.seconds / 1e6:.3f} Mbit/s), plus one alignment probe.")
