"""CLI for locally preparing aligned music stems for the Practice block POC."""
import argparse
from pathlib import Path
import shutil
import subprocess

from preprocessor.levels import MAX_BOOST_DB, VERSION
from preprocessor.offline import prepare_levels
from preprocessor.pipeline import AudioConverter, DURATIONS, EXTENSIONS, Preprocessor


def main(argv=None):
    """Import explicitly selected local audio files; never contact a server."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"OpenStagePreprocessor {VERSION}")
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--analyze-only", action="store_true", help="Write only audio-analysis.json")
    mode.add_argument("--apply-common-gain", action="store_true",
                      help="Prepare verified WAV and AAC with a single baked gain")
    parser.add_argument("--roles", help="Comma-separated input roles in order: music,click,guide")
    parser.add_argument("--boost-cap-db", type=float, help="Maximum boost from 0 to 12 dB (default 12)")
    parser.add_argument("--reserve-db", type=float, help="Extra codec margin from 0 to 24 dB (default 0.5)")
    parser.add_argument("--reviewed-input", action="store_true", help="Confirm manual review of flagged sources")
    parser.add_argument('--compact', action='store_true', help='Verified compact dual-format production')
    parser.add_argument('--track-ids', help='Ordered comma-separated stable UUIDs for compact tracks')
    args = parser.parse_args(argv)
    if args.compact and not args.apply_common_gain or args.track_ids is not None and not args.compact:
        parser.error('Use --compact with --apply-common-gain and optional --track-ids')
    offline = args.analyze_only or args.apply_common_gain
    if offline and (not args.full_song or args.wav_only):
        parser.error("Offline levels require --full-song and do not accept --wav-only")
    if not offline and any(x is not None for x in (args.roles, args.boost_cap_db, args.reserve_db)):
        parser.error("Level options require --analyze-only or --apply-common-gain")
    if args.reviewed_input and not args.apply_common_gain:
        parser.error("--reviewed-input requires --apply-common-gain")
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
        converter = AudioConverter(ffmpeg, ffprobe)
        if offline:
            report = prepare_levels(
                converter, paths, args.output, apply=args.apply_common_gain, compact=args.compact,
                track_ids=args.track_ids.split(',') if args.track_ids is not None else None,
                downmix_stereo=args.downmix_stereo, reviewed=args.reviewed_input,
                roles=args.roles.split(",") if args.roles is not None else None,
                cap=MAX_BOOST_DB if args.boost_cap_db is None else args.boost_cap_db,
                reserve=0.5 if args.reserve_db is None else args.reserve_db)
            print(f"Candidate gain: {report['plan']['candidate_db']:+.2f} dB")
            if report["plan"]["review"]:
                print("Review flags:", ", ".join(report["plan"]["review"]))
            if report["gain_applied"]:
                print("Verified WAV and AAC. Common gain already applied. Playback trim: 0 dB.")
            print("Private report: audio-analysis.json")
            return 0
        result = Preprocessor(converter).prepare(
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
