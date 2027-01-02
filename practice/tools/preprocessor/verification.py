"""Read back the staged bundle before it can be published."""
import hashlib
import math
import struct
import wave

from generate_block_fixtures import TRACKS
from generate_m4a_blocks import ENCODED_FRAMES, FRAMES, MARKERS, PAD_FRAMES, validate_wav
from .levels import FLOAT_BYTES, RATE, RAW, TARGET_DBTP, analyze, run

PCM_BYTES = FRAMES * 2
ZERO_PCM = bytes(PCM_BYTES)


def decode_aac(ffmpeg, path):
    """Decode each independent file. Never resample or count its codec tail."""
    data = run(ffmpeg, ["-i", str(path), "-map", "0:a:0", "-f", "f32le", "-"],
               binary=True)
    if len(data) != ENCODED_FRAMES * FLOAT_BYTES:
        raise ValueError("Wrong AAC decoded grid including transport padding")
    return data[:FRAMES * FLOAT_BYTES]


def verify_probe(ffmpeg, path):
    """Use the player's two marker windows and 1 ms rejection threshold."""
    data = decode_aac(ffmpeg, path)
    offsets = []
    for center in MARKERS:
        samples = struct.unpack_from("<8192f", data, (center - 4096) * FLOAT_BYTES)
        energy = sum(x*x for x in samples)
        if energy < 1 or not math.isfinite(energy):
            raise ValueError("Missing AAC alignment marker")
        offset = sum(i*x*x for i, x in enumerate(samples, -4096)) / energy
        if abs(offset) >= 48:
            raise ValueError("AAC probe alignment exceeds tolerance")
        offsets.append(round(offset, 6))
    return offsets


def read_pair(ffmpeg, stage, number, blocks, expected, work):
    """Join only valid codec frames. Check every PCM sample and grid zero."""
    pcm = work / "readback.pcm"
    wav = work / "wav" / f"{number}.f32"
    aac = work / "m4a" / f"{number}.f32"
    with expected.open("rb") as source, pcm.open("xb") as raw, aac.open("xb") as decoded:
        for index in range(blocks):
            relative = f"block-{index:03}/track-{number:02}"
            path = stage / "blocks" / (relative + ".wav")
            validate_wav(path)
            with wave.open(str(path), "rb") as block:
                data = block.readframes(FRAMES)
            if data != source.read(PCM_BYTES).ljust(PCM_BYTES, b"\0"):
                raise ValueError("WAV sample or boundary mismatch")
            raw.write(data)
            decoded.write(decode_aac(ffmpeg, stage / "blocks-m4a" / (relative + ".m4a")))
        if source.read(1):
            raise ValueError("Output shortened the source")
    run(ffmpeg, ["-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", str(pcm),
                 *RAW, str(wav)])
    pcm.unlink()
    return wav, aac


def check_spares(ffmpeg, stage, count, blocks):
    """Only reuse a silence check for byte-identical encoded padding files."""
    known = None
    for number in range(count + 1, TRACKS + 1):
        for index in range(blocks):
            relative = f"block-{index:03}/track-{number:02}"
            path = stage / "blocks" / (relative + ".wav")
            validate_wav(path)
            with wave.open(str(path), "rb") as block:
                if block.readframes(FRAMES) != ZERO_PCM:
                    raise ValueError("Unexpected signal in unused WAV slot")
            encoded = stage / "blocks-m4a" / (relative + ".m4a")
            data = encoded.read_bytes()
            if data != known:
                decoded = decode_aac(ffmpeg, encoded)
                if any(x != 0 for x, in struct.iter_unpack("<f", decoded)):
                    raise ValueError("Unexpected signal in unused AAC slot")
                known = data


def compare_levels(wav, aac):
    """A real transient can cross a seam. Report differences without smoothing."""
    a, b = wav["rms_dbfs"], aac["rms_dbfs"]
    delta = None if a is None or b is None else round(b - a, 6)
    return {
        "aac_minus_wav_rms_db": delta,
        "silence_changed": wav["silent"] != aac["silent"],
        "max_seam_step_error_linear": max(
            (abs(x-y) for x, y in zip(wav["seam_steps"], aac["seam_steps"], strict=True)),
            default=0.0),
    }


def verify(ffmpeg, stage, work, expected, frames, blocks, roles, *, compact=False):
    """Include every played sample in the ceiling check, even final grid silence."""
    offsets = verify_probe(ffmpeg, stage / "blocks-m4a" / "probe.m4a")
    for fmt in ("wav", "m4a"):
        (work / fmt).mkdir()
    pairs = [read_pair(ffmpeg, stage, i, blocks, path, work)
             for i, path in enumerate(expected, 1)]
    if not compact:
        check_spares(ffmpeg, stage, len(pairs), blocks)
    results = {}
    for fmt, paths in zip(("wav", "m4a"), zip(*pairs)):
        results[fmt] = analyze(ffmpeg, list(paths), work / fmt, frames, blocks * FRAMES, roles)
    wav, aac = results["wav"], results["m4a"]
    results["comparison"] = {
        "probe_offsets_frames": offsets,
        "excluded_aac_tail_per_block": PAD_FRAMES,
        "wav_pcm_exact": True,
        "unused_slots_zero": True,
        "tracks": [compare_levels(a, b) for a, b in zip(wav["tracks"], aac["tracks"])],
        "reference": compare_levels(wav["reference"], aac["reference"]),
    }
    return results


def require_consistent_gain(source, results, scalar):
    """One PCM16 step per summed stem covers quantization and float rounding."""
    def amplitude(db):
        return 0.0 if db is None else 10 ** (db / 20)

    def compare(before, after, count):
        for key in ("sample_peak_dbfs", "rms_dbfs"):
            expected = amplitude(before[key]) * scalar
            actual = amplitude(after[key])
            if abs(expected - actual) > count / 32768:
                raise ValueError(f"WAV {key} inconsistent with common gain")

    wav = results["wav"]
    for i, track in enumerate(source["tracks"]):
        compare(track, wav["tracks"][i], 1)
        if not track["silent"] and any(results[f]["tracks"][i]["silent"]
                                       for f in ("wav", "m4a")):
            raise ValueError(f"Input {i + 1} vanished after quantization or encoding")
    compare(source["reference"], wav["reference"], len(source["tracks"]))


def require_headroom(results):
    for fmt in ("wav", "m4a"):
        peak = results[fmt]["max_true_peak_dbtp"]
        if peak is not None and peak > TARGET_DBTP:
            raise ValueError(f"{fmt} measured {peak:.6f} dBTP above {TARGET_DBTP} dBTP "
                             "ceiling; no bundle published. Increase --reserve-db and retry.")


def fingerprint(root):
    """Hash the staged manifest and media before adding the optional sidecar."""
    digest = hashlib.sha256()
    for path in sorted((p for p in root.rglob("*") if p.is_file() and p != root / "audio-analysis.json"),
                       key=lambda p: p.relative_to(root).as_posix()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        with path.open("rb") as stream:
            content = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                content.update(chunk)
            digest.update(content.digest())
    return digest.hexdigest()
