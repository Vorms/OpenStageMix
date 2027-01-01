# OpenStagePreprocessor v0.0.35

This opt-in offline experiment runs in the existing Python preprocessor.
Use Python 3.10+ with FFmpeg and ffprobe on PATH. The level modes require
the astats, ebur128, amix and swresample filters and the existing AAC encoder.
No third-party Python packages are required. Run from practice.

## Prepare a new private directory

Use only authorized local inputs. Keep sources, working files, reports and
bundles out of version control, shared folders and public web roots. Each
destination must be new. Example commands use synthetic filenames.

```sh
python tools/preprocess_song.py --version
python tools/preprocess_song.py tone.wav pulse.wav --roles music,click --full-song --analyze-only --output ../../private-analysis
python tools/preprocess_song.py tone.wav pulse.wav --roles music,click --full-song --apply-common-gain --output ../../private-bundle
```

Choose private output paths outside the repository before use.
The existing repository guard only allows local test outputs under
practice/fixtures. Explicit paths preserve track order. With --input-dir,
roles follow the existing case-insensitive filename order. Stereo needs
--downmix-stereo. Specify all roles or omit --roles. Valid roles are music,
click and guide. No names are interpreted. Both modes require --full-song.
The existing --seconds, --wav-only and legacy full-song behavior remain
available without a level mode.

Analysis writes only audio-analysis.json. Read plan.review before preparing.
The same analysis runs again from the sources during preparation. A silent
timeline is never boosted or rendered. Cancellation (including a reference
peak more than 40 dB below the loudest stem), possible source clipping and
suspect boosts require manual review. Use --reviewed-input only after checking
the flagged material. For positive gain, flags include active track RMS below
-60 dBFS or a zero crossing rate above 0.35 per sample. These are screening
heuristics. They can flag intentional high-frequency material or miss noise.
Full-scale detection uses the 32767/32768 threshold on the original channel
peak and the aligned mono signal. A full-scale sample alone cannot prove
distortion. Attenuation cannot recover clipped recordings.

## Measurement and gain contract

- Decode each full track once to mono float32 at 48 kHz. Average stereo
  channels equally before rate conversion. Reject differing decoded lengths.
  The existing 1-16 source, 600 s and 5 s grid limits apply.
- Sum every stem at unity without normalization, including guide and click.
  Mono is the signal delivered to each side by unchanged centre routing.
  LUFS describes one mono signal. Integrated FFmpeg EBU R128 loudness is
  diagnostic only, with an additional music-only sum for explicit music
  roles. Values below the meter gate or shorter than 400 ms are null.
- Measure RMS over the source frame count. Meter sample and intersample
  peaks over the continuous timeline including joined seams and any final
  grid silence. Each stream has 64 zero samples added at either end for
  interpolation. Use the larger of the native peak and the 192 kHz float
  peak from 4x swresample Kaiser interpolation (filter_size 64, cutoff 1).
  This estimates dBTP. It is not a certified meter or a bound on every
  reconstruction filter. Digital silence uses null dB values.
- Let P be the largest estimated dBTP among the complete sum and each stem.
  Apply floor(100 * min(cap, -3 - P - reserve)) / 100 dB. The cap defaults
  to +12 dB and --boost-cap-db accepts 0 through 12. The extra codec reserve
  defaults to 0.5 dB and --reserve-db accepts 0 through 24. Rounding is
  always downward. One scalar 10^(gain_dB/20) applies across every stem and
  block. No dynamics processing, normalization per stem or loudness target.
- Apply gain before the one PCM16 quantization, then use that same PCM for
  WAV and independent AAC-LC blocks. Decode the generated probe and require
  both energy centroids within 48 frames. Decode each AAC file independently
  with FFmpeg, require 240640 frames and retain only the first 240000.
  Check unused slots for silence, reusing only byte-identical AAC checks.
- Reassemble the complete streams, compare WAV samples exactly with the
  adjusted PCM, and check RMS and sample peak against the expected scalar
  within one PCM step per summed track. Measure each decoded track and
  reference sum again. Reject a lost active track or any estimated peak
  above -3 dBTP in either format. On overshoot, retry from original sources
  with a larger reserve and a new destination. There is no automatic retry.
- Signed seam steps record the first sample minus the last sample of the
  previous block. The comparison reports maximum AAC versus WAV step error,
  silence changes and RMS differences. These diagnostics distinguish real
  boundary transients from codec changes without imposing a universal
  audibility threshold. A passed check does not guarantee inaudible seams.
- Use disk-backed timelines and sequential FFmpeg passes. Python buffers
  individual blocks and small per-track summaries, never all decoded tracks
  in memory. Allow roughly 10 GB of free temporary space for the largest
  job with 16 stems and additional music-only sums. Temporary storage is
  adjacent to the destination. Failures discard staged results.

## Private sidecar schema 1

The optional root audio-analysis.json accompanies the unchanged schema 2
manifests. It records preprocessor and FFmpeg versions, source frames,
routing, roles, reference gains, meters, plan and review flags. Prepared
bundles add output stats keyed by wav and m4a, grid length, verification,
applied scalar and gain, and a bundle fingerprint. Recompute bundle_sha256
by sorting the relative POSIX filenames, excluding this root sidecar, then
hashing the concatenation of each UTF-8 name, one zero byte and the raw
SHA-256 digest of that file. This binds the report to the manifests, probe
and delivered media. Compare only before adding unrelated files.

**The common gain is baked into both formats.** For verified bundles with
gain_applied true, recommended_playback_gain_db is zero. A future consumer
must never multiply by applied_scalar again. Analysis-only reports have no
applied gain or playback recommendation. Legacy bundles need no migration.
The existing v0.0.34 player remains unchanged. Its old mixer attenuation
still applies. This offline ceiling covers the reference and individual
tracks only. Arbitrary solos, subsets, routing, DSP, decoder differences
and manual faders can still overload output.

## Synthetic regression checks

Run `python -m unittest discover -s tests -p "test_offline_levels.py" -v`
with UTF-8 mode enabled. The tests exercise positive and negative gains,
caps, 16 correlated inputs, cancellation, silence, stereo consent, invalid
lengths, overload review, intersample and seam peaks, codec overshoot,
alignment, relative levels, deterministic metadata and no overwrite.
Codec tests require FFmpeg and ffprobe. An injected overshoot exercises
the refusal path independently of encoder differences.
