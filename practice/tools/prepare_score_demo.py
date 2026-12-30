"""Prepare the existing public-domain hymn in its own private fixture directory.

No existing fixture directory is moved, overwritten or deleted. Requires FFmpeg.
"""
import argparse
import array
import math
from pathlib import Path
import tempfile
import shutil

from generate_hymn import NOTES, BEAT, RATE, voice, write_wav
from preprocessor.pipeline import AudioConverter, Preprocessor


def prepare(output, with_aac=True):
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError("Score demonstration already exists; preserve it or rename it first.")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise ValueError("FFmpeg and ffprobe must be installed.")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        melody, octave, click = [root / name for name in ("melody.wav", "octave.wav", "click.wav")]
        write_wav(melody, voice(0))
        write_wav(octave, voice(-12))
        one = array.array("h", [0]) * round(BEAT * RATE)
        for i in range(480):
            one[i] = round(4500 * (1-i/480) * math.sin(2*math.pi*1000*i/RATE))
        write_wav(click, one * sum(beats for _, beats in NOTES))
        return Preprocessor(AudioConverter(ffmpeg, ffprobe)).prepare(
            [melody, octave, click], output, seconds=None, with_aac=with_aac)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "fixtures" / "score-demo")
    parser.add_argument("--wav-only", action="store_true")
    args = parser.parse_args()
    manifest = prepare(args.output, not args.wav_only)
    print(f"Score demo ready: {manifest['source_frames']/RATE:g} s music, {manifest['duration_seconds']} s grid; {args.output}")
