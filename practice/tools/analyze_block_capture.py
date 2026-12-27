"""Build a synthetic reference mix and compare an optional Windows loopback WAV.

Requires optional NumPy/SciPy, not used by the browser or its server.
Only the generated block fixture and a capture of that fixture are supported.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile

RATE = 48000
BLOCK_FRAMES = 5 * RATE
TRACKS = 16
DEFAULT_GAIN = 0.5 / TRACKS


def as_float(data):
    if data.dtype.kind == "f":
        return data.astype(np.float64)
    if data.dtype == np.uint8:
        return (data.astype(np.float64) - 128) / 128
    if data.dtype.kind == "i":
        return data.astype(np.float64) / (2 ** (8 * data.dtype.itemsize - 1))
    raise ValueError(f"Unsupported WAV dtype: {data.dtype}")


def reference_mix(root, blocks=6, solo=None):
    """Match default level law (0.5/16 per track, including a solo track)."""
    mix = np.empty(blocks * BLOCK_FRAMES, dtype=np.float64)
    for index in range(blocks):
        output = np.zeros(BLOCK_FRAMES, dtype=np.float64)
        for track in range(1, TRACKS + 1):
            if solo is not None and track != solo:
                continue
            path = root / f"block-{index:03}" / f"track-{track:02}.wav"
            rate, pcm = wavfile.read(path)
            if rate != RATE or pcm.shape != (BLOCK_FRAMES,) or pcm.dtype != np.int16:
                raise ValueError(f"Unexpected fixture format: {path}")
            output += as_float(pcm) * DEFAULT_GAIN
        mix[index*BLOCK_FRAMES:(index+1)*BLOCK_FRAMES] = output
    return mix


def rms(x):
    return float(np.sqrt(np.mean(x*x)))


def spectrum_peaks(x, rate, count=5):
    """Dominant non-DC tones in a Hann-windowed spectrum (Hz)."""
    spectrum = np.abs(np.fft.rfft((x-np.mean(x)) * signal.windows.hann(len(x))))
    peaks, _ = signal.find_peaks(spectrum)
    if not len(peaks):
        return []
    return [round(float(k*rate/len(x)), 2) for k in peaks[np.argsort(spectrum[peaks])[-count:][::-1]]]


def signal_summary(x):
    peak = float(np.max(np.abs(x)))
    level = rms(x)
    # Envelope spectrum helps reveal rhythmic amplitude beating.
    envelope = np.abs(signal.hilbert(x))
    return {"peak": peak, "rms": level, "crest_factor": peak/level if level else None,
            "max_adjacent_sample_step": float(np.max(np.abs(np.diff(x)))),
            "audio_frequency_peaks_hz": spectrum_peaks(x,RATE),
            "envelope_frequency_peaks_hz": spectrum_peaks(envelope,RATE)}


def align_and_compare(reference, capture):
    """Find a whole-run integer-sample alignment and fit constant gain/DC.
    Results are diagnostic, not a calibrated hardware latency measurement.
    """
    if len(capture) < len(reference):
        raise ValueError("Capture shorter than reference; record preroll and postroll.")
    if not np.isfinite(capture).all():
        raise ValueError("Capture contains non-finite samples.")
    ref = reference - np.mean(reference)
    energy = float(np.dot(ref,ref))
    if energy <= 0:
        raise ValueError("Reference is silent.")
    correlation = signal.correlate(capture,ref,mode="valid",method="fft")
    # Normalize by local capture energy; silence cannot be a valid match.
    n = len(ref)
    sums = np.r_[0.,np.cumsum(capture)]
    sqs = np.r_[0.,np.cumsum(capture*capture)]
    local_energy = np.maximum(0.,sqs[n:]-sqs[:-n]-(sums[n:]-sums[:-n])**2/n)
    valid = local_energy > max(1e-12, np.max(local_energy)*1e-6)
    scores = np.zeros_like(correlation)
    scores[valid] = np.abs(correlation[valid])/np.sqrt(energy*local_energy[valid])
    index = int(np.argmax(scores))
    observed = capture[index:index+n]
    dc = float(np.mean(observed))
    gain = float(np.dot(ref,observed-dc)/energy)
    residual = observed-(gain*ref+dc)
    fitted = gain*ref
    residual_rms = rms(residual)
    # This is only a ranked set of unexpected residual jumps, not proof of clicks.
    jumps = np.abs(np.diff(residual))
    candidates,_ = signal.find_peaks(jumps,distance=max(1,RATE//100))
    top = candidates[np.argsort(jumps[candidates])[-10:][::-1]]
    events = [{"time_s":round(float((k+1)/RATE),4),"residual_step":float(jumps[k])} for k in top]
    boundaries = []
    for b in range(BLOCK_FRAMES,n,BLOCK_FRAMES):
        span = residual[max(0,b-480):min(n,b+480)]
        boundaries.append({"time_s":b/RATE,"residual_rms_20ms":rms(span)})
    return {"alignment_offset_s":index/RATE,"correlation_abs":float(np.clip(scores[index],0,1)),
            "fitted_gain":gain,"dc_offset":dc,"residual_rms":residual_rms,
            "residual_relative_rms":residual_rms/rms(fitted) if rms(fitted)>0 else None,
            "capture_aligned":signal_summary(observed),"top_residual_jumps":events,
            "block_boundary_residual":boundaries,
            "interpretation_warning":"Low correlation, clock drift, endpoint DSP, sample-rate conversion or capture errors can cause residuals; jump candidates are not proven glitches."}


def analyze_capture(reference, path):
    rate, data = wavfile.read(path)
    capture = as_float(data)
    if capture.ndim == 1:
        capture = capture[:,None]
    if capture.ndim != 2:
        raise ValueError("Expected mono or multichannel WAV.")
    if rate != RATE:
        divisor = math.gcd(rate,RATE)
        capture = signal.resample_poly(capture,RATE//divisor,rate//divisor,axis=0)
    return {"source_rate":rate,"channels":capture.shape[1],"resampled":rate!=RATE,
            "channel_results":[align_and_compare(reference,capture[:,i]) for i in range(capture.shape[1])]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path("fixtures/blocks"))
    parser.add_argument("--output-dir",type=Path,default=Path("fixtures/diagnostics"))
    parser.add_argument("--capture",type=Path)
    parser.add_argument("--solo",type=int,choices=range(1,17))
    args=parser.parse_args()
    reference=reference_mix(args.root,solo=args.solo)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    wavfile.write(args.output_dir/"reference.wav",RATE,reference.astype(np.float32))
    report={"reference_seconds":len(reference)/RATE,"solo_track":args.solo,
            "reference":signal_summary(reference)}
    if args.capture:
        report["capture"]=analyze_capture(reference,args.capture)
    encoded=json.dumps(report,indent=2,allow_nan=False)
    (args.output_dir/"analysis.json").write_text(encoded+"\n",encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
