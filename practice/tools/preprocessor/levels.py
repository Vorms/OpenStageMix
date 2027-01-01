"""Offline meters on continuous 48 kHz mono float files. No playback imports."""
import math
import re
import struct
import subprocess

from generate_block_fixtures import RATE
from generate_m4a_blocks import FRAMES
from .pipeline import DURATIONS

VERSION = "0.0.35"
TARGET_DBTP = -3.0
MAX_BOOST_DB = 12.0
FLOAT_BYTES = 4
ROLES = {"music", "click", "guide"}
RAW = ["-f", "f32le", "-ar", str(RATE), "-ac", "1"]
FULL_SCALE = 20 * math.log10(32767 / 32768)


def run(ffmpeg, args, *, binary=False):
    """Use machine-readable raw audio or the named FFmpeg filter summaries."""
    result = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-nostats",
                             "-loglevel", "error" if binary else "info",
                             "-xerror", "-n", *args], check=True, capture_output=True)
    return result.stdout if binary else result.stderr.decode("utf-8", "replace")


def field(log, meter, label):
    """Fail closed if a filter is missing or FFmpeg's output format changes."""
    match = re.findall(r"^\[astats@" + meter + r"[^\]]*\] " + label + r": (\S+)", log, re.M)
    if not match:
        raise ValueError(f"Missing FFmpeg meter {meter} / {label}")
    value = float(match[-1])
    if value == -math.inf and label.endswith(" dB"):
        return None  # Digital silence, represented without non-standard JSON.
    if not math.isfinite(value):
        raise ValueError(f"Invalid {label} in {meter}")
    return value


def decode_float(ffmpeg, stem, path):
    """Inspect original channel peaks before averaging and resampling in float."""
    filters = ["aformat=sample_fmts=flt",
               "astats@input=measure_perchannel=none:measure_overall=Peak_level+Number_of_NaNs+Number_of_Infs"]
    if stem.channels == 2:
        filters.append("pan=mono|c0=0.5*c0+0.5*c1")
    # Keep one extra second solely to detect/reject an overlong song.
    log = run(ffmpeg, ["-i", str(stem.path), "-t", str(max(DURATIONS) + 1),
                       "-map", "0:a:0", "-af", ",".join(filters), *RAW, str(path)])
    if field(log, "input", "Number of NaNs") or field(log, "input", "Number of Infs"):
        raise ValueError("Non-finite input samples")
    size = path.stat().st_size
    if not size or size % FLOAT_BYTES:
        raise ValueError("Invalid float timeline")
    return size // FLOAT_BYTES, field(log, "input", "Peak level dB")


def sum_tracks(ffmpeg, paths, output):
    """Unity mono sum without normalization, ducking or integer saturation."""
    if len(paths) == 1:
        return paths[0]
    if len({p.stat().st_size for p in paths}) != 1:
        raise ValueError("Unequal reference timelines")
    inputs = [arg for p in paths for arg in (*RAW, "-i", str(p))]
    run(ffmpeg, [*inputs, "-filter_complex",
                 f"amix=inputs={len(paths)}:normalize=0:dropout_transition=0",
                 *RAW, str(output)])
    return output


def seam_steps(path, frames):
    """Signed sample differences across consecutive valid five-second blocks."""
    steps = []
    with path.open("rb") as stream:
        for boundary in range(FRAMES, frames, FRAMES):
            stream.seek((boundary - 1) * FLOAT_BYTES)
            left, right = struct.unpack("<ff", stream.read(8))
            steps.append(right - left)
    return steps


def measure(ffmpeg, path, frames, grid):
    """Meter the whole joined stream, including codec spill into grid silence.

    Only musical duration counts for RMS and integrated loudness. The peak
    guard also examines final grid silence, never the AAC transport padding.
    """
    if path.stat().st_size != grid * FLOAT_BYTES or not 0 < frames <= grid:
        raise ValueError("Unexpected audio grid")
    graph = (
        "[0:a]asplit[whole][music];"
        f"[music]atrim=end_sample={frames},"
        "astats@body=measure_perchannel=Zero_crossings_rate:measure_overall=RMS_level+Number_of_samples,"
        "ebur128=framelog=verbose,anullsink;"
        "[whole]astats@grid=measure_perchannel=none:"
        "measure_overall=Peak_level+Number_of_samples+Number_of_NaNs+Number_of_Infs,"
        "adelay=64S:all=1,apad=pad_len=64,"
        f"aresample={RATE * 4}:filter_size=64:cutoff=1:filter_type=kaiser:osf=flt,"
        "astats@tp=measure_perchannel=none:measure_overall=Peak_level+Number_of_samples"
    )
    log = run(ffmpeg, [*RAW, "-i", str(path), "-filter_complex", graph, "-c:a", "pcm_f32le", "-f", "null", "-"])
    for name, expected in (("grid", grid), ("body", frames), ("tp", (grid + 128) * 4)):
        if field(log, name, "Number of samples") != expected:
            raise ValueError(f"Incomplete {name} measurement")
    if field(log, "grid", "Number of NaNs") or field(log, "grid", "Number of Infs"):
        raise ValueError("Non-finite samples")
    peak = field(log, "grid", "Peak level dB")
    oversampled = field(log, "tp", "Peak level dB")
    if peak is not None and oversampled is None:
        raise ValueError("Missing oversampled peak")
    loudness = re.findall(r"\bI:\s+(-?[\d.]+) LUFS", log)
    if not loudness:
        raise ValueError("Missing EBU R128 summary")
    lufs = float(loudness[-1])
    return {
        "sample_peak_dbfs": peak,
        "true_peak_dbtp": max(peak, oversampled) if peak is not None else None,
        "rms_dbfs": field(log, "body", "RMS level dB"),
        "integrated_lufs": lufs if lufs > -70 and frames >= RATE * 0.4 else None,
        "zero_crossing_rate": field(log, "body", "Zero crossings rate"),
        "silent": peak is None,
        "possible_clipping": peak is not None and peak >= FULL_SCALE,
        "seam_steps": seam_steps(path, grid),
    }


def analyze(ffmpeg, paths, directory, frames, grid, roles):
    """All roles contribute to the reference. Only explicit roles select music."""
    tracks = [measure(ffmpeg, p, frames, grid) for p in paths]
    mix = sum_tracks(ffmpeg, paths, directory / "sum.f32")
    reference = measure(ffmpeg, mix, frames, grid)
    music = [p for p, role in zip(paths, roles) if role == "music"]
    music_lufs = None
    if music:
        selected = sum_tracks(ffmpeg, music, directory / "music.f32")
        music_lufs = measure(ffmpeg, selected, frames, grid)["integrated_lufs"]
    peaks = [item["true_peak_dbtp"] for item in [*tracks, reference]]
    return {"tracks": tracks, "reference": reference, "music_only_lufs": music_lufs,
            "max_true_peak_dbtp": max((v for v in peaks if v is not None), default=None)}


def validate_policy(cap, reserve):
    """Reject invalid limits before reading potentially long sources."""
    if not math.isfinite(cap) or not 0 <= cap <= MAX_BOOST_DB:
        raise ValueError("Boost cap must be between 0 and 12 dB")
    if not math.isfinite(reserve) or not 0 <= reserve <= 24:
        raise ValueError("Codec reserve must be between 0 and 24 dB")


def gain_plan(source, cap, reserve=0.5):
    """Round down to hundredths of a dB. Reserve extra headroom for codec overshoot."""
    validate_policy(cap, reserve)
    peak = source["max_true_peak_dbtp"]
    if peak is None:
        return {"candidate_db": 0.0, "review": ["silent_input"]}
    gain = math.floor(100 * min(cap, TARGET_DBTP - peak - reserve)) / 100
    warnings = []
    reference = source["reference"]
    if reference["silent"]:
        warnings.append("reference_cancels")
    elif reference["true_peak_dbtp"] < peak - 40:
        warnings.append("near_cancellation")
    if any(t["possible_clipping"] or t["input_full_scale"] for t in source["tracks"]):
        warnings.append("possible_source_clipping")
    if gain > 0:
        for i, track in enumerate(source["tracks"], 1):
            if track["silent"]:
                continue
            if track["rms_dbfs"] is None or track["rms_dbfs"] < -60:
                warnings.append(f"very_low_level_{i}")
            if track["zero_crossing_rate"] > 0.35:
                warnings.append(f"possible_noise_{i}")
    return {"candidate_db": gain, "review": warnings}
