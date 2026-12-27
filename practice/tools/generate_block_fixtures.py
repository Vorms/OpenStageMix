"""Generate aligned, non-musical 5-second WAV chunks for the block POC."""
import argparse
import math
from pathlib import Path
import struct
import wave

RATE = 48000
TRACKS = 16
BLOCK_SECONDS = 5
# A seven-second periodic waveform crosses most five-second chunk boundaries.
PERIOD_SECONDS = 7
PEAK = 4000


def track_cycle(track):
    """Overlapping continuous tones at distinct frequencies with soft modulation."""
    frequency = 330 + 37 * track
    frames = RATE * PERIOD_SECONDS
    data = bytearray(frames * 2)
    for i in range(frames):
        t = i / RATE
        envelope = 0.65 + 0.35 * math.cos(2 * math.pi * t / PERIOD_SECONDS)
        sample = round(PEAK * envelope * math.sin(2 * math.pi * frequency * t))
        struct.pack_into("<h", data, i * 2, sample)
    return data


def block_pcm(cycle, index):
    """Slice a periodic source without resetting its phase at chunk boundaries."""
    start = index * RATE * BLOCK_SECONDS * 2 % len(cycle)
    size = RATE * BLOCK_SECONDS * 2
    return (cycle + cycle)[start:start + size]


def generate(root, seconds):
    if seconds < 10 or seconds > 600 or seconds % BLOCK_SECONDS:
        raise ValueError("seconds must be 10–600 and divisible by 5")
    count = seconds // BLOCK_SECONDS
    for track in range(TRACKS):
        cycle = track_cycle(track)
        for index in range(count):
            directory = root / f"block-{index:03}"
            directory.mkdir(parents=True, exist_ok=True)
            with wave.open(str(directory / f"track-{track+1:02}.wav"), "wb") as output:
                output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                output.writeframes(block_pcm(cycle, index))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--output", type=Path, default=Path("fixtures/blocks"))
    args = parser.parse_args()
    try:
        generate(args.output, args.seconds)
    except ValueError as error:
        parser.error(str(error))
