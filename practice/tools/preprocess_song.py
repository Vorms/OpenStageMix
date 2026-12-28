"""CLI for locally preparing aligned music stems for the Practice block POC."""
import argparse
from pathlib import Path
import shutil
import subprocess

from preprocessor.pipeline import AudioConverter, DURATIONS, EXTENSIONS, Preprocessor


def main(argv=None):
    """Import explicitly selected local audio files; never contact a server."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stems", nargs="*", type=Path, help="Aligned stems in desired track order")
    parser.add_argument("--input-dir", type=Path,
                        help="Nonrecursive folder of stems only, sorted by filename")
    parser.add_argument("--output", type=Path, default=Path("fixtures/imported-song"))
    duration = parser.add_mutually_exclusive_group(required=True)
    duration.add_argument("--seconds", type=int, choices=DURATIONS,
                        help="Explicit test duration; crop or silence-pad all stems equally")
    duration.add_argument("--full-song", action="store_true",
                          help="Preserve all source audio; pad to the five-second grid (max 10 min)")
    parser.add_argument("--downmix-stereo", action="store_true",
                        help="Allow stereo input; average left and right into mono")
    parser.add_argument("--wav-only", action="store_true", help="Skip optional AAC encoding")
    args = parser.parse_args(argv)
    if bool(args.stems) == bool(args.input_dir):
        parser.error("Provide either ordered stem paths or --input-dir, not both")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        parser.error("FFmpeg and ffprobe must be installed and on PATH")
    try:
        paths = args.stems
        if args.input_dir:
            paths = sorted((p for p in args.input_dir.iterdir()
                            if p.is_file() and p.suffix.lower() in EXTENSIONS),
                           key=lambda p: (p.name.casefold(), p.name))
        result = Preprocessor(AudioConverter(ffmpeg, ffprobe)).prepare(
            paths, args.output, args.seconds, not args.wav_only, args.downmix_stereo)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"Prepared {result['source_track_count']} source tracks in 16 slots, "
          f"{result['block_count']} blocks, {result['duration_seconds']} s.")
    print(f"Trimmed {result['trimmed_frames']} frames; "
          f"silence-padded {result['silence_pad_frames']} frames per source.")
    for name, info in result["formats"].items():
        size = info.get("bytes", info.get("bytes_including_probe"))
        print(f"{name}: {size:,} bytes")
    print("Private bundle ready. See manifest.json and README for activation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
