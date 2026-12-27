"""Alternate Windows WASAPI loopback capture, using PyAudioWPatch/PortAudio.

Only capture generated test audio. No microphone or endpoint changes.
Optional diagnostic dependencies: pyaudiowpatch, numpy, scipy.
"""
import argparse
from pathlib import Path
import sys

RATE = 48000
CHANNELS = 2
SAMPLE_BYTES = 4
CHUNK_FRAMES = 1024


def validate_device(info):
    """Reject non-loopback and non-stereo-capable endpoints."""
    if not info.get("isLoopbackDevice") or info.get("maxInputChannels", 0) < CHANNELS:
        raise ValueError("Select a WASAPI loopback endpoint with at least two channels.")


def read_capture(stream, frames, chunk_frames=CHUNK_FRAMES):
    """Read exactly the requested number of stereo Float32 frames.
    Overflow and short reads are errors, not silent data loss.
    """
    if frames <= 0 or chunk_frames <= 0:
        raise ValueError("Frame counts must be positive.")
    data = bytearray()
    remaining = frames
    while remaining:
        count = min(remaining, chunk_frames)
        chunk = stream.read(count, exception_on_overflow=True)
        if len(chunk) != count * CHANNELS * SAMPLE_BYTES:
            raise RuntimeError("Short loopback read; capture is incomplete.")
        data.extend(chunk)
        remaining -= count
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("fixtures/diagnostics/capture-portaudio.wav"))
    parser.add_argument("--seconds", type=int, default=40)
    parser.add_argument("--device-index", type=int, help="Optional explicitly identified loopback device index")
    parser.add_argument("--confirm-synthetic-only", action="store_true")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This diagnostic requires Windows.")
    if not args.confirm_synthetic_only or not 35 <= args.seconds <= 120:
        parser.error("Close other audio apps, confirm synthetic-only capture, and use 35–120 seconds.")
    if args.output.exists():
        parser.error("Choose a new output file; existing capture will not be overwritten.")

    import pyaudiowpatch as pa
    import numpy as np
    from scipy.io import wavfile

    audio = pa.PyAudio()
    stream = None
    try:
        device = (audio.get_default_wasapi_loopback() if args.device_index is None
                  else audio.get_device_info_by_index(args.device_index))
        validate_device(device)
        # Do not silently change the requested test format or output device.
        print(f"Loopback: {device['name']}; index={device['index']}; "
              f"default rate={device['defaultSampleRate']}; requested {RATE} Hz stereo Float32.",
              flush=True)
        stream = audio.open(format=pa.paFloat32, channels=CHANNELS, rate=RATE,
                            input=True, input_device_index=device["index"],
                            frames_per_buffer=CHUNK_FRAMES)
        print(f"RECORDING {args.seconds} s: start the 30-second test now. No other audio.", flush=True)
        raw = read_capture(stream, RATE * args.seconds)
    finally:
        try:
            if stream is not None:
                stream.close()
        finally:
            audio.terminate()
    samples = np.frombuffer(raw, dtype="<f4").reshape(-1, CHANNELS)
    if not np.isfinite(samples).all():
        raise RuntimeError("Capture contains non-finite samples.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(args.output, RATE, samples)
    print(f"Saved {samples.shape[0]} frames to {args.output}; kept locally.")


if __name__ == "__main__":
    main()
