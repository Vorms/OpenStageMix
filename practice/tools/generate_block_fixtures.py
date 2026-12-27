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


def track_cycle(track, mode="beating"):
    """Original modulated tones or a steady-phase harmonic stress signal.

    The beating mode is preserved for reproducibility of the loopback report.
    Smooth mode uses distinct harmonics with distributed deterministic phases
    to lower the crest factor of the summed signal, not to change mixer gain.
    """
    if mode not in ("beating", "smooth"):
        raise ValueError("mode must be beating or smooth")
    if not 0 <= track < TRACKS:
        raise ValueError("invalid track index")
    frequency = 330 + 37 * track if mode == "beating" else 75 * (track + 3)
    phase = 0 if mode == "beating" else math.pi * track * (track - 1) / TRACKS
    frames = RATE * PERIOD_SECONDS
    data = bytearray(frames * 2)
    for i in range(frames):
        t = i / RATE
        envelope = 0.65 + 0.35 * math.cos(2 * math.pi * t / PERIOD_SECONDS) if mode == "beating" else 1.0
        sample = round(PEAK * envelope * math.sin(2 * math.pi * frequency * t + phase))
        struct.pack_into("<h", data, i * 2, sample)
    return data


def block_pcm(cycle, index):
    """Slice a periodic source without resetting its phase at chunk boundaries."""
    start = index * RATE * BLOCK_SECONDS * 2 % len(cycle)
    size = RATE * BLOCK_SECONDS * 2
    return (cycle + cycle)[start:start + size]


def generate(root, seconds, mode="beating"):
    if seconds < 10 or seconds > 600 or seconds % BLOCK_SECONDS:
        raise ValueError("seconds must be 10–600 and divisible by 5")
    count = seconds // BLOCK_SECONDS
    for track in range(TRACKS):
        cycle = track_cycle(track, mode)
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
    parser.add_argument("--mode", choices=("beating", "smooth"), default="beating",
                        help="beating: original diagnostic fixture; smooth: steady harmonic endurance test")
    args = parser.parse_args()
    try:
        generate(args.output, args.seconds, args.mode)
    except ValueError as error:
        parser.error(str(error))
