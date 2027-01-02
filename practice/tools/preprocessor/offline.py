"""Opt-in level analysis and verified common-gain preparation."""
import json
from uuid import UUID, uuid4
import subprocess
from pathlib import Path
import tempfile

from generate_block_fixtures import TRACKS
from .levels import (FULL_SCALE, MAX_BOOST_DB, RATE, RAW, ROLES, TARGET_DBTP,
                     VERSION, analyze, decode_float, gain_plan, run, validate_policy)
from .pipeline import (FixtureWriter, Preprocessor, full_song_seconds, new_output,
                       validate_inputs, write_manifest)
from .verification import fingerprint, require_consistent_gain, require_headroom, verify


def inspect_sources(converter, stems, work, roles):
    """Decode exactly once, preserving pre-downmix overload indicators."""
    paths, input_peaks = [], []
    frames = None
    for i, stem in enumerate(stems, 1):
        path = work / f"source-{i}.f32"
        count, peak = decode_float(converter.ffmpeg, stem, path)
        full_song_seconds(count)
        if frames is not None and frames != count:
            raise ValueError(f"Unaligned decoded lengths at input {i}")
        frames = count
        paths.append(path)
        input_peaks.append(peak)
    source = analyze(converter.ffmpeg, paths, work, frames, frames, roles)
    for track, peak in zip(source["tracks"], input_peaks):
        track["input_sample_peak_dbfs"] = peak
        track["input_full_scale"] = peak is not None and peak >= FULL_SCALE
    return paths, frames, source


def render(ffmpeg, paths, stems, work, stage, frames, gain, ids=None):
    """Apply one scalar on continuous float streams, quantize once for both formats."""
    seconds = full_song_seconds(frames)
    writer = FixtureWriter(stage, seconds, ffmpeg, True)
    writer.prepare()
    expected = []
    for number, src in enumerate(paths, 1):
        pcm = work / f"adjusted-{number}.pcm"
        run(ffmpeg, [*RAW, "-i", str(src), "-af", f"volume={gain:.17g}:precision=double",
                     "-c:a", "pcm_s16le", "-f", "s16le", str(pcm)])
        if pcm.stat().st_size != frames * 2:
            raise ValueError("Gain processing changed the sample count")
        expected.append(pcm)
        with pcm.open("rb") as stream:
            writer.write_track(number, stream)
    if ids is None:
        for number in range(len(paths) + 1, TRACKS + 1):
            writer.write_track(number)
    manifest = Preprocessor._manifest(stems, frames, seconds, writer)
    if ids:
        manifest.update(schema_version=3, tracks=manifest['tracks'][:len(ids)])
        for track, identity in zip(manifest['tracks'], ids):
            track['id'] = identity
    write_manifest(stage, manifest)
    return expected, writer.block_count


def prepare_levels(converter, paths, output, *, apply=False, downmix_stereo=False,
                   roles=None, cap=MAX_BOOST_DB, reserve=0.5, reviewed=False,
                   compact=False, track_ids=None):
    """Publish either a report alone or a complete verified bundle at a new path."""
    validate_policy(cap, reserve)
    paths = validate_inputs(paths, None)
    if compact:
        if track_ids is None:
            track_ids = [str(uuid4()) for _ in paths]
        if (not apply or len(set(track_ids)) != len(paths) or len(track_ids) != len(paths)
                or any(str(UUID(value)) != value for value in track_ids)):
            raise ValueError('Compact preparation needs verified gain and unique ordered UUIDs')
    elif track_ids is not None:
        raise ValueError('Track IDs require compact preparation')
    output = new_output(output)
    if roles is not None and (len(roles) != len(paths) or not set(roles) <= ROLES):
        raise ValueError("Supply one role per input in order: music, click or guide")
    roles = list(roles) if roles is not None else ["unknown"] * len(paths)
    stems = [converter.inspect(p) for p in paths]
    if not downmix_stereo and any(s.channels == 2 for s in stems):
        raise ValueError("Stereo stems require explicit --downmix-stereo consent")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".practice-levels-", dir=output.parent) as tmp:
        work = Path(tmp)
        stage = work / "bundle"
        stage.mkdir()
        floats, frames, source = inspect_sources(converter, stems, work, roles)
        plan = gain_plan(source, cap, reserve)
        version = subprocess.run([converter.ffmpeg, "-version"], check=True,
                                 capture_output=True, text=True).stdout.split()[2]
        report = {
            "ffmpeg_version": version,
            "schema_version": 1, "preprocessor_version": VERSION,
            "mode": "common_gain" if apply else "analysis_only",
            "source_frames": frames, "sample_rate": RATE, "roles": roles,
            "reference_gains_db": [0] * len(stems),
            "routing": "mono, stereo averaged before resampling; unity sum including click and guide",
            "meter": "4x swresample Kaiser 64 taps, cutoff 1, zero edges; R128 mono LUFS",
            "limitations": ["True peak is estimated", "Source damage cannot be repaired",
                            "Other decoders, gains, routes and DSP may overload"],
            "loudness_scope": "Full mono sum; music only when explicitly tagged",
            "total_slots": TRACKS,
            "target_dbtp": TARGET_DBTP, "boost_cap_db": cap, "reserve_db": reserve,
            "source": source, "plan": plan, "gain_applied": False,
            "applied_common_gain_db": None, "recommended_playback_gain_db": None,
        }
        if compact:
            report.update(schema_version=2, preprocessor_version='0.0.41',
                          total_slots=len(paths), track_ids=track_ids)
        if apply:
            if source["max_true_peak_dbtp"] is None:
                raise ValueError("Silent input: no gain preparation; use --analyze-only")
            if plan["review"] and not reviewed:
                raise ValueError("Review required: " + ", ".join(plan["review"]) +
                                 ". Inspect --analyze-only before using --reviewed-input.")
            db = plan["candidate_db"]
            scalar = 10 ** (db / 20)
            expected, blocks = render(converter.ffmpeg, floats, stems, work, stage, frames, scalar, track_ids)
            results = verify(converter.ffmpeg, stage, work, expected, frames, blocks, roles, compact=compact)
            require_headroom(results)
            require_consistent_gain(source, results, scalar)
            report.update(gain_applied=True, applied_common_gain_db=db,
                          applied_scalar=scalar, recommended_playback_gain_db=0,
                          input_review_confirmed=reviewed, verified=True,
                          grid_frames=full_song_seconds(frames) * RATE,
                          bundle_sha256=fingerprint(stage), outputs=results)
        text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        (stage / "audio-analysis.json").write_text(text, encoding="utf-8", newline="\n")
        if output.exists() or output.is_symlink():
            raise ValueError("Output appeared during processing; refusing replacement")
        stage.rename(output)
    return report
