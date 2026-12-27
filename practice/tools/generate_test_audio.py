"""Deterministic non-musical impulse fixtures. No downloaded content."""
import argparse
from pathlib import Path
import struct
import subprocess
import wave

def generate(root, rate, seconds, count, m4a):
    root.mkdir(parents=True, exist_ok=True)
    for track in range(count):
        path = root / f"track-{track+1:02}.wav"
        # Unique marker offsets in each second, identical on every repeat.
        data = bytearray(rate * 2)
        index = round(rate * (0.1 + 0.035 * track))
        struct.pack_into("<h", data, 2 * index, 16000)
        with wave.open(str(path), "wb") as output:
            output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            for _ in range(seconds):
                output.writeframesraw(data)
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
    a=p.parse_args()
    if not 1 <= a.count <= 16 or not 1 <= a.seconds <= 600: p.error("count 1–16, seconds 1–600")
    generate(a.output,a.rate,a.seconds,a.count,a.m4a)
