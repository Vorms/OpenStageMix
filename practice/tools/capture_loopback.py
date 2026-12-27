"""Optional Windows-only WASAPI diagnostic for synthetic Practice tests.

Records system output, NOT the microphone. Close all other audio apps first.
Requires the optional SoundCard, NumPy and SciPy packages in a local venv.
"""
import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("fixtures/diagnostics/capture.wav"))
    parser.add_argument("--seconds", type=int, default=40)
    parser.add_argument("--confirm-synthetic-only", action="store_true",
                        help="Confirm only the generated test signals will play.")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This capture tool requires the Windows PC.")
    if not args.confirm_synthetic_only:
        parser.error("Close other audio apps and pass --confirm-synthetic-only.")
    if not 35 <= args.seconds <= 120:
        parser.error("Capture duration must be 35–120 seconds.")
    if args.output.exists():
        parser.error("Output already exists; choose another filename.")
    import soundcard as sc
    import numpy as np
    from scipy.io import wavfile

    speaker = sc.default_speaker()
    loopback = sc.get_microphone(id=speaker.id, include_loopback=True)
    if not loopback.isloopback:
        raise RuntimeError("Refusing to record: selected device is not a loopback.")
    rate = 48000
    print(f"Loopback output: {speaker.name}; recording {args.seconds} s at {rate} Hz.", flush=True)
    # Capture stereo rather than a single WASAPI channel (known SoundCard limitation).
    with loopback.recorder(samplerate=rate, channels=[0, 1]) as recorder:
        print("RECORDING: start the 30-second block test now. Keep all other audio silent.", flush=True)
        data = recorder.record(numframes=rate * args.seconds)
    if data.shape != (rate * args.seconds, 2) or not np.isfinite(data).all():
        raise RuntimeError(f"Unexpected captured data shape or values: {data.shape}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(args.output, rate, data.astype(np.float32))
    print(f"Saved local stereo Float32 WAV: {args.output}; no upload performed.")


if __name__ == "__main__":
    main()
