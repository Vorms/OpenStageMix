"""Deterministic non-musical impulse or audible-tone fixtures. No downloaded content."""
import argparse
import math
from pathlib import Path
import struct
import subprocess
import wave

# Keep peak amplitude equal to the original marker; do not change mixer gain.
TONE_AMPLITUDE = 16000
TONE_SECONDS = 0.2
SLOT_SECONDS = 0.25
FADE_SECONDS = 0.01
BASE_HZ = 440
STEP_HZ = 55

def tone_cycle(rate, track, count):
    """One sequential tone cycle: 200 ms signal and 50 ms gap per track.

    Track is zero-based; count sets the cycle duration. A 10 ms linear
    fade at each edge avoids discontinuities. PCM16 little-endian, mono.
    """
    slot_frames = round(rate * SLOT_SECONDS)
    tone_frames = round(rate * TONE_SECONDS)
    fade_frames = round(rate * FADE_SECONDS)
    data = bytearray(slot_frames * count * 2)
    frequency = BASE_HZ + STEP_HZ * track
    start_frame = slot_frames * track
    for i in range(tone_frames):
        envelope = min(1, i / fade_frames, (tone_frames - 1 - i) / fade_frames)
        sample = round(TONE_AMPLITUDE * envelope * math.sin(2 * math.pi * frequency * i / rate))
        struct.pack_into("<h", data, 2 * (start_frame + i), sample)
    return data

def generate(root, rate, seconds, count, m4a, mode="impulse"):
    """Write aligned WAVs of exactly seconds * rate frames per track.

    The default impulse mode retains the original one-second marker pattern.
    Tone mode is for subjective listening only, not marker timing.
    """
    if mode not in ("impulse", "tone"):
        raise ValueError("mode must be impulse or tone")
    root.mkdir(parents=True, exist_ok=True)
    for track in range(count):
        path = root / f"track-{track+1:02}.wav"
        if mode == "tone":
            data = tone_cycle(rate, track, count)
        else:
            # Unique marker offsets in each second, identical on every repeat.
            data = bytearray(rate * 2)
            index = round(rate * (0.1 + 0.035 * track))
            struct.pack_into("<h", data, 2 * index, 16000)
        with wave.open(str(path), "wb") as output:
            output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            repeats, remainder = divmod(seconds * rate * 2, len(data))
            for _ in range(repeats):
                output.writeframesraw(data)
            if remainder:
                output.writeframesraw(data[:remainder])
        if m4a:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-c:a", "aac",
                            "-b:a", "128k", str(path.with_suffix(".m4a"))], check=True)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("fixtures"))
    p.add_argument("--rate",type=int,choices=[44100,48000],default=48000)
    p.add_argument("--seconds",type=int,default=2)
    p.add_argument("--count",type=int,default=16)
    p.add_argument("--m4a", action="store_true")
    p.add_argument("--mode", choices=["impulse", "tone"], default="impulse",
                   help="impulse: synchronization markers; tone: audible device test (default: impulse)")
    a=p.parse_args()
    if not 1 <= a.count <= 16 or not 1 <= a.seconds <= 600: p.error("count 1–16, seconds 1–600")
    generate(a.output,a.rate,a.seconds,a.count,a.m4a,a.mode)
