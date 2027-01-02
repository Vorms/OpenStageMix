# OpenStageMix Practice — Phase 0

Experimental local multitrack rehearsal module. It is separate from the
existing live monitoring firmware and server. Not production-ready.

## Mixer in 0.0.36

Use localhost or trusted HTTPS. Plain HTTP on a LAN address cannot start
protected playback. Start with a low hardware volume. Each channel starts
at unity in the middle. Its dB button restores unity. The left endpoint
mutes and the right endpoint adds 6 dB. Master ranges from mute to 0 dB.
It starts at -30.1 dB for ordinary files, demos, groups and unverified sets.
A verified prepared set starts at 0 dB. Changing the Master is manual.

Read the two output rows as held peak and RMS in dBFS. In shows requested
peak and GR shows linked gain reduction. If LIMIT lights up, lower the Master
and wait three seconds after the last intervention or clear the indicator.
Protection stays on. Without a score the numeric A/B controls are hidden
except in diagnostic mode with a forced test format and debug=1. The ceiling
covers samples and cannot guarantee acoustic safety or intersample headroom.
See [activation and output](docs/ARCHITECTURE.md#protected-output-0036)
before preparing a private local instance. No instance is activated here.

## Run
Requires Node 24 for unit tests, Python 3 for generation and a modern browser.
From the repository root:

```sh
cd practice
npm test
python tools/generate_test_audio.py --m4a
python tools/generate_hymn.py
npm run serve
```

FFmpeg is required only for the optional M4A fixtures. Open
http://127.0.0.1:8080/ and select all files of ONE fixture set (not both
formats). The public-domain hymn files are in examples/generated.
Play at conservative volume. No audio is sent to the server.

## Browser integration test
```sh
python tools/generate_test_audio.py --rate 44100 --output fixtures/44100 --m4a
python tools/generate_test_audio.py --rate 48000 --output fixtures/48000 --m4a
```
Open http://127.0.0.1:8080/tests/browser.html or use
`python tests/run_browser.py` after installing Playwright and Chromium.

## Status
- Unit tests cover scheduling arguments and mixer controls with fake nodes.
- Browser integration measures actual rendered marker timing for short fixtures.
- Real-time 10-minute playback, memory, CPU, device compatibility and AAC
  encoder delay remain to be measured; no feasibility claim until measured.
- Full-buffer decoding, 64 MiB encoded / 128 MiB decoded guardrails; a single
  compressed file can temporarily allocate more before the guard is checked.
  Longer songs may require streaming/block decoding.
- The initial spike uses dependency-free ES modules; migrate to strict
  TypeScript after establishing a working browser baseline.
- The next phases include scores, time stretching, Nextcloud, offline and AES67.
- Only deterministic generated test data and public-domain example sources
  belong in Git. Keep licensed music and credentials out of the public repo.

See [requirements](docs/REQUIREMENTS.md), [architecture](docs/ARCHITECTURE.md),
[validation](docs/TEST_PLAN.md) and [example attribution](examples/README.md).

For a quick test without generating or downloading files, click **Load demo
(3 tracks)** and then **Play**. The browser fetches `click.m4a`, `melody.m4a`
and `octave.m4a` from `examples/public-domain/` on the same static server.
This is a temporary validation aid for mobile devices where multi-file selection
is difficult. The regular file selector remains available. See attribution in
examples. A successful Android tablet demo was reported by the maintainer on
2026-12-27; wider compatibility and quantitative measurements remain pending.
The corrected audible-tone load test was also reported successful on PC and
Nemone Android tablet; individual profile and performance acceptance remains
pending. See [STATUS.md](STATUS.md) for test evidence and CI limitations.

## Physical-device load tests (consolidation only)

Generate the two WAV fixture sets once from the `practice` directory.
No FFmpeg, music files or additional packages are needed.

```sh
python tools/generate_test_audio.py --mode tone --rate 48000 --seconds 60 --count 16 --output fixtures/device-60s
python tools/generate_test_audio.py --mode tone --rate 48000 --seconds 30 --count 16 --output fixtures/device-30s
```

The files are generated locally and ignored by Git (about 132 MiB total).
With the existing static server running on the PC, refresh the tablet page.
Use **Test: 8 tracks · 60 s**, then **Test: 16 tracks · 30 s**; press Play
after each load. On the low-end tablet, reload the page between cases to
reduce retained memory from the previous run. Listen at low volume, adjust levels, mute/solo, stop and
restart. These are non-musical sequential tones, not songs. Each track emits
one 200 ms tone in its own 250 ms slot of a 4-second cycle, with a 10 ms fade
at each edge. Frequencies are 440 Hz plus 55 Hz per zero-based track; peak
PCM16 amplitude is 16000 (same as the original impulse). The 8-track button
loads tracks 1–8 of the 16-track set, so expect two seconds of tones followed
by two seconds of silence. In the 16-track case all slots sound in sequence.
Regenerate both directories after updating the generator; existing files
are overwritten in place. Refresh the browser; if its first-second stats
still report peak 0.48830 and RMS 0.00223 for track 1, check the files and
reload without cache. Later-slot tracks naturally have zero first-second RMS.
Record the
status line (sample rate, PCM MiB, load/decode seconds), any glitches,
control response, device/browser versions and whether the full duration played.
The time shown is fetch/file acquisition plus decoding and engine creation,
not a network-only or CPU benchmark.

On the PC only, select all 16 WAVs from `fixtures/device-60s` with the regular
file selector. Expect a rejection by the unchanged 64 MiB encoded limit.
Do not download this oversized set to the low-end tablet. For the 5- and
10-minute targets see [the test plan](docs/TEST_PLAN.md); they exceed the
full-buffer design limits and are not playable acceptance tests yet.

## Diagnostic playback log

The temporary **Diagnostic log** panel is local and bounded to 200 entries.
It records UTC timestamps, encoded file counts/sizes, per-track decode
metadata and first-second PCM peak/RMS, AudioContext states, source scheduling,
clock/source counts every five seconds, completion, stop and errors.
Green **Play (active)** means scheduled sources exist with a running context;
amber **Play (waiting)** means resume is pending or the context is not running.
The button returns to normal when sources end, Stop is pressed, another load
starts or playback fails. This is not proof of acoustic output. First-second
PCM stats do not measure the final mix or the speakers.

Retest the three-track demo, then 8x60, then 16x30. Share the diagnostic log
for the synthetic fixtures if audio remains inaudible; avoid sharing private
file names. The displayed load/decode time now includes diagnostic scanning.
Use Codex or browser developer tools on the PC to verify source scheduling,
clock advancement, control states and completion; report physical sound
separately. Existing tests can be run with `npm test` and
`python -m unittest discover -s tests -p 'test_*.py'`; the browser integration
suite remains separate.

### Engine-level diagnostic probe

The same panel now includes `[engine]` messages for gain creation, effective
gain targets, source scheduling (including the clock after all start calls),
per-track start acceptance, end/stop/dispose, and a post-gain mix reading.
The UI enables the optional probe; existing engine callers without a log
callback retain the original audio graph. The probe is a parallel mono
AnalyserNode with a 32768-frame window, sampled every 500 ms during playback.
No probe output is connected to speakers; it cannot double the output signal.
Note that `AudioParam.value` is the value read on the main thread and can
differ temporarily from the programmed target. No gain policy is changed.

For the same 8x60 WAV test, press Play and let it run for five to ten seconds.
Look for `[engine] Mix probe:` lines with peak, RMS, and nonzero sample counts.
A nonzero reading demonstrates signal at this mono post-gain tap, but not
physical speaker output. A zero reading can occur during intentional silence (or between
short impulses in the original fixture); check several windows before drawing a conclusion. The
measurement is not a continuous capture and stereo cancellation in a mono
downmix is possible. If the analyser is unavailable, the log reports it
and playback keeps the original routing. Share the log from the synthetic
test and the listening result; do not share private file names.

## Phase 1 experiment: bounded block playback

The maintainer approved a separate proof of concept after the successful
short playback tests. The existing reference player and its limits remain
unchanged. The original block experiment handles generated 48 kHz mono PCM16 WAV chunks.
The separate approved AAC fixture experiment is described below (no generic
AAC/MP3 import, Nextcloud, Range requests, pause or seek).

From `practice`, generate five minutes of aligned blocks locally:

```sh
python tools/generate_block_fixtures.py --mode smooth --seconds 300
npm test
python -m unittest discover -s tests -p 'test_*.py'
```

The generated `fixtures/blocks` directory contains 60 directories of 16
five-second WAV chunks (about 439.49 MiB total). It is ignored by Git.
The smooth endurance fixture uses 16 continuously overlapping distinct
harmonics (225–1350 Hz), constant amplitude and distributed deterministic
phases, continuous across chunk boundaries. The signal is synthetic, not music.
The historical 37 Hz beating fixture remains the default generator mode for
reproducibility; regenerate it with `--mode beating` in a separate output folder
when comparing the archived loopback report. Do not overwrite archived capture
files. Start listening at low volume. Open **Experimental
long-duration block test** on the original page (or `/blocks.html`). Select
30 seconds first (six blocks), then five minutes (60 blocks). Close other
reference-player tabs on the tablet to avoid retaining their audio buffers.
For ten minutes, generate again with `--mode smooth --seconds 600` before selecting it.

The status shows completed blocks, elapsed audio time, underruns and logical
PCM reservation. Expected peak: 29.30 MiB for two blocks with 16 tracks.
This is not browser process memory: encoded bytes, decoder work, HTTP cache,
audio nodes and garbage-collection overhead are separate. While stopping,
an in-flight decode may finish before the next run can start. If a block is
late or fails, the test stops and reports it; no silent skipping or clock
reset. Record the log, whether the whole run sounded continuous, and CPU/peak
memory separately when available. Keep the page in the foreground.

The browser automation test uses real Chromium, but does not establish sound
at physical speakers. Install Playwright/Chromium as for the existing tests,
then run `python tests/run_block_browser.py` (30 s) or
`python tests/run_block_browser.py --blocks 60` (five minutes). It starts
a local static server automatically, or accepts an existing `--url`.
The original browser test and its known M4A issue remain separate.

## Optional Windows loopback diagnostic (synthetic fixtures only)

No browser/audio-engine code is changed. The maintainer reported frequent
claquements (not every 5 seconds). Use this test to distinguish beating in
the reference waveform from playback artifacts. SoundCard's Windows
loopback capture uses stereo because single-channel WASAPI capture is a
documented limitation. See https://soundcard.readthedocs.io/en/stable/.

On the Windows PC, from `practice`, use a separate local diagnostic virtual
environment. Do not add these packages to the application or CI dependencies.

```powershell
python -m venv .venv-diagnostics
.\.venv-diagnostics\Scripts\python.exe -m pip install numpy scipy soundcard
.\.venv-diagnostics\Scripts\python.exe tools/analyze_block_capture.py
.\.venv-diagnostics\Scripts\python.exe -m unittest discover -s tests -p "diagnostic_capture_checks.py"
```

The first command for analysis reconstructs the exact default-gain sum of
the six generated 5-second blocks, all sixteen tracks, and writes a local
Float32 WAV and JSON to `fixtures/diagnostics/`. Listen to reference.wav
directly in a supported player at low volume, outside Practice. Do the same
with the block playback. If needed use the following capture:

```powershell
.\.venv-diagnostics\Scripts\python.exe tools/capture_loopback.py --confirm-synthetic-only --output fixtures/diagnostics/capture.wav
```

Before recording, close or silence other audio applications and notifications.
Capture records system output, not a physical microphone; it must contain
only the synthetic test. Confirm Chrome is routed to the default output.
Wait for RECORDING, then start the 30-second block test promptly. Keep
default track levels, no mute or solo changes, and do not change endpoint
volume while recording. Save the Practice log locally. The tool records 40s
of stereo PCM float at requested 48 kHz with pre/post-roll. If the target
endpoint is not stereo or the recorder fails, stop and report; do not change
the output routing or select a physical microphone without approval.

```powershell
.\.venv-diagnostics\Scripts\python.exe tools/analyze_block_capture.py --capture fixtures/diagnostics/capture.wav
```

The script compares each captured channel against the exact summed reference,
aligns by correlation, fits constant gain/DC and reports RMS residual, dominant
audio/envelope frequencies, ranked unexpected sample jumps and residuals around
the five-second boundaries. The local files stay under the ignored fixtures
directory. Share only numerical results/logs without private device details;
never commit or upload unrelated audio. A low correlation or nonzero residual
does not prove an engine fault (clock drift, OS audio effects, resampling,
capture defects and endpoint processing may contribute). The output loopback
does not measure physical speaker acoustics.

### Alternate WASAPI capture (PyAudioWPatch)

If SoundCard cannot capture, retain the same physical playback endpoint,
level and 48 kHz stereo test. The independent PortAudio wrapper
PyAudioWPatch can enumerate WASAPI loopback devices; see
https://github.com/s0d3s/PyAudioWPatch. Install only in the existing local
diagnostic virtual environment:

```powershell
.\.venv-diagnostics\Scripts\python.exe -m pip install pyaudiowpatch
.\.venv-diagnostics\Scripts\python.exe -m pyaudiowpatch
.\.venv-diagnostics\Scripts\python.exe tools/capture_loopback_portaudio.py --confirm-synthetic-only --output fixtures/diagnostics/capture-portaudio.wav
.\.venv-diagnostics\Scripts\python.exe tools/analyze_block_capture.py --capture fixtures/diagnostics/capture-portaudio.wav
```

Check the reported loopback matches the original physical endpoint; use
`--device-index N` only with a verified loopback. The script requests
48 kHz, stereo Float32, 40 seconds, and rejects short reads/overflows.
If the requested format cannot be opened, record the exact error rather
than changing format/device silently. If both Python capture methods fail,
try Audacity with Windows WASAPI, the same (loopback) device, stereo 48 kHz,
audible input monitoring off, and export WAV without normalization:
https://manual.audacityteam.org/man/tutorial_recording_computer_playback_on_windows.html.
Audacity may need an active playback stream to start recording. If it
misses any of the reference, retain the capture for listening but repeat
before whole-run correlation. Record only the synthetic fixture, never
unrelated system audio. No audio engine change is authorized by this test.

## Block loader timing diagnostics (consolidation)

The separate block page now reports one `[load]` line per successfully
loaded track and one summary per block. Times are monotonic wall-clock
milliseconds: `headers` covers the fetch call through response headers,
`body` covers reading the response into an ArrayBuffer, `fetch` sums
these two, and `decode` covers the decodeAudioData promise. `total`
includes validation, other overhead and, at block level, prior log rendering.
Payload Mbit/s is bytes times eight divided by measured fetch seconds and
one million; it includes request overhead but is not a Wi-Fi PHY rate.
Browser scheduling, server latency, cache and copying can affect these
measurements. A zero measured fetch interval reports n/a.

On stop, failure or underrun, a pending track reports the active phase and its
elapsed time, even if an asynchronous decode has not settled. Audio-clock
lead is reported by the existing scheduler; a lead below 50 ms is still a
deadline failure. These extra logs can add main-thread overhead. They do not
change request order, the two-block logical PCM cap, gain policy, scheduling
threshold or audio format. The optional instrumentation is off for loader
callers that do not supply a log callback.

Repeat the same 30-second fixture three times on PC and Nemone with the page
in the foreground; retain each log (clear before Play), note fixture type,
device/browser and audible result. The panel keeps the latest 400 lines;
capture the log promptly after each run. Do not regenerate or replace the
music fixture unintentionally. Compare per-block fetch/decode sums and
deadline lead before proposing changes to buffering or transport.

## Practice version

The prototype displays `Practice v0.0.9` below the heading on both the
reference player and the block playback page. The same label is included
in the diagnostic log at the start of a load or playback request, including
after clearing the log. Report that label with the Git commit and fixture.
The version is declared in `src/version.js` and mirrored in
`package.json`; the unit test verifies they match. Increment the patch
number for each subsequent published Practice implementation revision
unless the maintainer approves a different version level. Documentation-only
updates need not change the displayed version. Refresh the browser after
pulling a new revision; a version label is not proof of complete cache
consistency or production readiness.

## Experimental M4A / AAC block comparison (v0.0.3)

Use the same existing 16 WAV tracks and six blocks for the first comparison.
Preserve the existing `fixtures/blocks` directory. From `practice`, with
FFmpeg installed on PATH:

```sh
python tools/generate_m4a_blocks.py --seconds 30
npm test
python -m unittest discover -s tests -p 'test_*.py'
```

The generator reads (never overwrites) the first six existing WAV blocks;
it creates `fixtures/blocks-m4a` and one alignment probe. If the directory
already exists, rename it to a unique backup first; generation refuses to
overwrite it. For a fresh synthetic comparison only, generate WAV blocks
with `python tools/generate_block_fixtures.py --mode smooth --seconds 30`
in a separate safe directory/checkout, then encode the matching set.
All fixture audio stays ignored by Git; no purchased recordings in CI.

Open `blocks.html`, verify v0.0.3 and choose WAV (default) or M4A / AAC
128 kbit/s (experimental), then 30 seconds. Clear the log before Play.
Run the same test on Windows Chrome and Nemone. The format is logged and
locked during playback; duration, gain law, two-block PCM reservation
and 50 ms scheduling margin do not change. Compare complete six-block
runs, per-block bytes, fetch/decode/total times, deadline lead and audible
continuity. At nominal 128 kbit/s per track, 16 AAC tracks use about
2.05 Mbit/s before container overhead, versus 12.29 Mbit/s for WAV.

Each AAC-LC fixture stores 240000 source frames plus 640 explicit zero tail
frames (aligned to 1024-sample AAC frames), with an MP4 timescale of 48000.
The browser must decode exactly 240640 frames, mono, 48000 Hz. The separate
probe contains two windowed bursts with known energy-centroid positions;
both must be within 48 frames (1 ms) before playback is allowed. Only the
explicit 640-frame tail is trimmed. Unexpected decoded format, missing
probe, excessive marker offset or unsupported AAC fails visibly; no
silent truncation or fallback. The probe checks decoder alignment for
these generated files, not all music or seam transparency. The engine
receives exactly 240000 frames; the temporary raw decode and copy add
memory beyond logical PCM reservation. Independent AAC block encoding may
still create audible boundary artifacts. Do not claim gapless acceptance
before real listening and, if needed, an independent waveform capture.

Optional real-browser tests (installed desktop Chrome supports the
browser's AAC codec where bundled Chromium may not):

```sh
python tests/run_block_browser.py
python tests/run_block_browser.py --format m4a --channel chrome
```

The first remains the default WAV CI test. The second requires the M4A
fixtures and a locally installed Chrome; report AAC results separately.

## OpenStagePreprocessor v0.0.35 - optional offline levels

[Offline CLI, measurement method and private metadata](tools/preprocessor/README.md).
Use `--full-song --analyze-only` to measure a song or explicitly opt into
`--full-song --apply-common-gain` to create a new verified WAV/AAC bundle.
Both modes use the existing Python entry point. Without a mode flag, the
original preparation behavior applies. The player stays at v0.0.34. Its
current attenuation is outside the offline acceptance measurement.

## Local music preprocessor (v0.0.4, approved isolated experiment)

Download and extract authorized stems yourself, **outside the public repository**.
Do not import full-mix reference files alongside individual stems, unrelated
songs, or publish the resulting fixture bundle. The preprocessor is offline:
Python 3.12, FFmpeg and ffprobe on PATH; no new Python or browser packages.
Use a directory containing only the intended stems (1–16), or list files
explicitly in desired track order. From `practice` on Windows PowerShell:

```powershell
python tools/preprocess_song.py --input-dir "C:\Music\MySong\Stems" --seconds 30 --downmix-stereo
```

The quoted path is an example; substitute the actual extracted folder. The
folder is scanned nonrecursively in filename order. Alternatively pass quoted
WAV, FLAC, MP3 or M4A paths as positional arguments. Select stems already
exported from the same timeline origin; equal decoded lengths are necessary
but not proof of musical alignment. Stereo is rejected unless the explicit
downmix option is given (L+R divided by two, no loudness normalization).
Tracks are decoded/resampled once to PCM16 mono 48 kHz, then split into exact
5-second blocks. Original inputs are untouched. An import with fewer than
16 tracks uses silent extra slots; more than 16 is rejected. Source lengths
must match exactly after conversion; the program does not guess alignment.

The explicit `--seconds 30` prepares the first 30 seconds or silence-pads
the end if shorter. For a full song, choose 300 or 600 seconds as appropriate
(after the short test is validated); any excess is cropped by the selected
test duration. The manifest records actual source, crop/pad lengths, ordered
track labels, formats and byte counts. The existing page does not read this
manifest yet: it shows Track 1–16 and its three fixed durations. It expects the
exact existing fixture paths. AAC uses the same encoder/probe/640-frame
tail as v0.0.3. `--wav-only` is useful for an initial offline conversion and
skips AAC; do not compare it against old AAC fixtures.

By default the output is the ignored private directory
`fixtures/imported-song/`, with `blocks/`, `blocks-m4a/` and
`manifest.json`. To import another duration, use another new output
directory under `fixtures/` or outside the repository. The tool does not
overwrite an existing bundle; errors remove incomplete staging files.
Keep disk space for the output (16 slots use about 461 MB WAV plus AAC
for five minutes), one full decoded stem and the original archive.
Review the manifest before enabling playback.

### Activate on the existing block test page

Stop playback and the local server. **Keep the previous fixture set** for
regression tests. The following example assumes all backup names are unused
and the new bundle contains both formats. Run from `practice`:

```powershell
$ErrorActionPreference = "Stop"
if ((Test-Path fixtures/blocks-baseline) -or (Test-Path fixtures/blocks-m4a-baseline)) {
    throw "Backup exists; choose unique backup names before continuing."
}
# If either original exists, preserve it under a unique unused name.
if (Test-Path fixtures/blocks) { Rename-Item fixtures/blocks blocks-baseline }
if (Test-Path fixtures/blocks-m4a) { Rename-Item fixtures/blocks-m4a blocks-m4a-baseline }
Copy-Item fixtures/imported-song/blocks fixtures/blocks -Recurse
Copy-Item fixtures/imported-song/blocks-m4a fixtures/blocks-m4a -Recurse
python -m http.server 8080 --bind 0.0.0.0
```

If a backup name exists, stop and choose another name before copying.
For a WAV-only import, skip the AAC copy and select WAV. Keep the server
on a trusted private LAN, not internet-facing: Python's static server has
no authentication and can serve all files under its root. Keep original
music and the archive outside the served tree. Load `blocks.html` on the
PC and then Nemone, select the generated duration (30 seconds first) and
WAV, listen at low volume, then repeat in AAC with the same stems.
Use the private manifest to map numbered controls to instruments. Check
all blocks ended, zero underruns, waveform seams, synchronization and
independent controls. Do not publish private manifests, recordings or logs
with source names. Restore the previous fixture directories after testing.
No ZIP extraction, source separation, tempo detection, score handling,
automatic alignment, stereo playback, catalog discovery or Nextcloud
integration in this increment. The browser player is unchanged except
for the required version label.

## v0.0.5 — local diagnostic reports (block player only)

Start the new Python server **instead of** the old static server. Stop the
old process first; do not regenerate or overwrite the active audio fixtures.
From `practice` on the Windows PC:

```powershell
python tools/diagnostic_server.py --bind 0.0.0.0 --port 8080
```

Default binding without the flag is loopback only. Use the LAN address
reported by the PC, open `/blocks.html`, and verify v0.0.5. Use only a
trusted private LAN: this test server has no authentication or TLS and
must never be exposed to the internet. The existing reference player and
static files remain accessible; the report button exists only on the
block page. The original static server cannot accept reports.

1. Choose the same 30-second fixture and WAV or AAC. Leave **Measure decoded
   and mixed PCM** enabled; press Play and listen at conservative volume.
2. Test an individual audible track using Solo, level zero and maximum;
   restore defaults before comparing runs. Record whether clicks occur
   constantly, only while loading, or at five-second boundaries.
3. When playback has ended or stopped and pending decoding has settled,
   press **Send logs to server**. The confirmation shows a unique
   report ID; a failure retains the report for retry. No automatic upload.
4. Repeat in the other format, and if necessary with PCM measurement
   switched off to isolate instrumentation overhead. Starting a new run
   replaces the archived report; send before starting the next.
   Clear display affects only the visible panel, not the retained report.

Reports are JSON in `$HOME/OpenStageMix-Practice-logs` (Windows user
home), **outside the repository and the HTTP document root**. Use
`--log-dir` to choose another private directory outside the repository.
A report contains UTC timestamps, version, format, selected duration,
browser user-agent/platform, context parameters/state, final player
snapshot, completed level/mute/solo actions, and diagnostic text. No raw
PCM, file paths or audio is sent by this feature. Keep reports private;
inspect and redact before sharing any findings. The visible log keeps
400 lines; an independent archive retains up to 4096 lines or 240000
characters, whichever limit is reached first, and reports dropped lines.
The POST endpoint enforces 1 MiB per request and 100 saved reports per
directory; archive older reports locally when full. The server-generated
ID is returned after saving; no report retrieval endpoint. Same-origin
checks are not authentication.

Decoded PCM stats are full-block linear peak, RMS, nonzero/invalid
sample counts per track. Mix probe is the existing 32768-frame mono
post-gain analyser, polled about once per second while playing; it does
not connect to the destination. Gain log shows control targets and
observed AudioParam values; slider movement affects the existing gain
control immediately, and the completed change is logged. Context
latencies are in seconds (or unavailable). These observations are not
OS/hardware underrun counters or acoustic measurements. Scan/logging
and the analyser add overhead; compare with measurement disabled.
The audio engine, gains, loader, scheduling and reservation are unchanged.

For an optional browser test and explicit report upload, with the diagnostic
server running (use synthetic data for automated testing):

```powershell
python tests/run_block_browser.py --url http://127.0.0.1:8080/blocks.html --channel chrome --send-report
```

Add `--format m4a` for the AAC test. Separately verify that the active
files under fixtures/blocks and blocks-m4a match the private imported
bundle, using SHA-256 per file on the PC. Identical encoded sizes are
not proof of identical content. No private audio or reports in Git.

## v0.0.6 — source-provided track labels

New imports produce schema version 2 of the private manifest. For each
non-silent slot, `name` is the exact source file stem (without its final
extension) and `source_filename` is the original basename including
extension, case and accents. The slot number is assigned by the original
explicit input order or documented directory order; no instrument
classification, guessing, translation or renaming. Padded silent slots
have `source_filename: null`. The root manifest and copies inside the
generated `blocks/` and (when present) `blocks-m4a/` directories are
identical. Activating a directory as described above copies its matching
manifest along with its audio. The client uses only the selected format's
manifest, validates its grid and exact 16 numbered slots, and displays
the supplied name. The filename is available as the label's tooltip.
Silent slots remain visible and identified. No names are included in
diagnostic reports; controls still log numbered slots.

**Existing v0.0.4 / v0.0.5 imports do not need re-encoding.** The client
also accepts schema 1 using the exact original `name` field; the absent
filename is not reconstructed. Before copying the old root
`manifest.json` into an active format directory, stop playback and the
server, confirm every active audio/probe file has the same relative path
and SHA-256 as the corresponding file in the selected private import
bundle (including the same file set). Only if they match, copy that
bundle's manifest unchanged into the corresponding active directory.
Do not overwrite a different existing manifest; retain it and investigate.
Never attach a manifest from a different fixture. To obtain original
extensions for a legacy bundle, prepare a new bundle from the original
files, not by guessing. Remove a private manifest when restoring
synthetic fixtures, or restore the complete original directory.

Refresh `blocks.html` after changing fixtures. Track metadata is fetched
before Play and upon format selection, with a three-second timeout,
no-store and a 64 KiB response bound. A missing/invalid/unavailable
manifest falls back visibly to numbered tracks, retaining playback.
No metadata request is initiated by the audio playback scheduler. The
metadata is private local content, not for Git or public servers. The
reference player, audio loaders, gains, timing and PCM reservation are
unchanged.

## v0.0.7 — full prepared song, pause and simplified mixer

Prepare a complete, locally authorized set of aligned stems from the Practice
directory (FFmpeg and ffprobe on PATH):

```powershell
python tools/preprocess_song.py --input-dir "C:\Music\AlignedStems" --full-song --downmix-stereo --wav-only --output fixtures/imported-full
```

Omit `--wav-only` if AAC is also needed for separate validation. Use a new
output directory; the importer never overwrites an existing bundle. Activate
the format directory together with its manifest using the existing private
fixture activation procedure above. The new duration mode preserves the full
decoded source, rounds to the next five-second block (minimum two blocks,
maximum 120), and rejects sources longer than ten minutes. Partial final
blocks contain trailing silence only. The prior explicit 30/300/600-second
test mode is unchanged. No music is committed.

Open `blocks.html` on the trusted local diagnostic server. When a valid
manifest exists, the prepared song/excerpt duration is selected automatically.
Play, Pause, Resume and Stop are distinct actions: Pause freezes the shared
AudioContext clock; Resume continues the scheduled sources with the same
levels, mute and solo. Stop ends the run; Play starts a new run at zero.
Use a foreground browser; background/mobile OS interruption is not guaranteed.
The log is collapsed by default, but diagnostic collection and the explicit
Send logs to server button remain available after completion or Stop. Expand
Diagnostics only when needed. The two-block decoded PCM limit is unchanged.

## v0.0.8 — autonomous Practice client

Use the local diagnostic server (not the static-only Python server).
Activate the matching WAV and AAC folders from the **same** prepared bundle,
with unchanged identical manifests in both directories. A WAV-only or
AAC-only prepared manifest is also supported. Do not combine formats from
different imports. Open `blocks.html` and press Play. No format or duration
selection is required; the complete prepared duration is used.

The first real decoded WAV block is timed. At <=2.5 s WAV is retained;
otherwise the compatible AAC loader (including its alignment probe) is
tried. If AAC fails, WAV is retried. Unavailable/unmatched formats are not
silently substituted. The first accepted block is reused, not downloaded
again. The chosen format stays fixed for the run. Initial PCM reservation
is 2 blocks at <=2.5 s, 3 at <=4 s, otherwise 4, capped at the song length.
Maximum logical PCM reservation is 58.60 MiB for 16 mono 48 kHz tracks.
These thresholds are experimental, not a guarantee against sustained
throughput deficits. Automatic PCM analysis is off by default; enable it
in Diagnostics only for comparisons. Existing scheduling, gains and
pause/resume are unchanged apart from the initial buffer ceiling.

Reports are automatic: a start summary, a checkpoint approximately every
120 seconds when buffer/network conditions permit, and a final report on
end/Stop/error. The start/checkpoint logs are short; the final report has
the bounded retained archive. A failed upload retries after 15 seconds or
on a network-online event. Up to four reports are retained in origin-local
storage; older reports may be evicted, and browser storage/page termination
can prevent delivery. A page-close report is queued for the next visit,
not guaranteed to transmit at unload. The server records its observed IP
address and receipt, and uses client/run/report pseudonyms. These are not
authenticated user identities. Reports must remain private; inform musicians
about automatic collection, and do not expose this unauthenticated HTTP
prototype to the Internet. The private server quota remains 100 reports;
archive them locally. No audio or track names are uploaded.

For engineering regression only, `blocks.html?test=wav` or
`blocks.html?test=m4a` forces the format and original two-block buffer,
and enables the explicit duration selector for synthetic fixtures. These
URLs are not linked in the musician interface. Start/checkpoint uploads
are bounded and scheduled just after a full buffer, with a two-second
timeout; the final report and retry delivery can run idle. No adaptive
change of format or capacity during a song, no scores or user accounts yet.

## Compact local log analysis

From the `practice` directory, use the analyzer before asking Codex or
ChatGPT to interpret a test:

```powershell
python tools/analyze_logs.py --latest 3
```

The default report directory is `~/OpenStageMix-Practice-logs`, matching
the diagnostic server. For a customized local directory:

```powershell
python tools/analyze_logs.py --log-dir "C:\Private\PracticeReports" --latest 2 --details 2
```

`--json` emits a compact structured object for downstream comparisons.
`--details 0` suppresses all anomaly rows. Default: three distinct runs
and up to three anomaly rows each, scan at most the 500 newest JSON files
by modification time, maximum eight MiB per file. The analyzer prefers a
final report over start/checkpoints for the same client/run; older reports
without IDs are treated as separate runs. No raw logs, paths, identifiers,
addresses or user-agent string are included in the output. No external
dependencies, network access or writes. Exit code 1 = no valid reports;
2 = directory missing or CLI argument error.

The analyzer prints version, format selection evidence, completion,
duration, initial capacity, peak logical PCM, underruns, dropped lines,
pause/resume observations, startup measurements, and per-block/per-track
sample counts and nearest-rank P50/P95/P99 in milliseconds. Statistics
include only retained successfully accepted blocks (renewal samples are
separated if initial capacity is known); partial or failed blocks appear
as bounded anomaly evidence, including phase, completed tracks and lead.
No final report means incomplete, not failed; missing evidence is unknown.
Actual WAV/AAC selection is not inferred from an unconfirmed startup
candidate. The summarized observations cannot diagnose physical audio
glitches or distinguish server latency from Wi-Fi on their own.

Agents are required by `AGENTS.md` to use this analyzer first. The browser
client and server version remain v0.0.8; this is an offline tooling change.

## v0.0.9 — controlled HTTP concurrency experiment

Normal `blocks.html` retains the automatic format and initial buffer
policy of v0.0.8, and the sequential reference (parallel=1). No technical
controls are added to the musician interface. A separate preparation
progress indicator is visible while metadata loads and while the first
block is timed; it is indeterminate until the initial target is known.
After selection, it reflects decoded tracks against the actual prebuffer
target, then switches to the playback position. It is not a time estimate.

For engineering trials on the same full private AAC bundle, use:

| Trial | URL suffix | Buffer | HTTP concurrency |
| --- | --- | --- | --- |
| Reference | `blocks.html?test=m4a&buffer=2&parallel=1` | 2 | 1 |
| A | `blocks.html?test=m4a&buffer=3&parallel=1` | 3 | 1 |
| B | `blocks.html?test=m4a&buffer=4&parallel=1` | 4 | 1 |
| C | `blocks.html?test=m4a&buffer=3&parallel=2` | 3 | 2 |
| D | `blocks.html?test=m4a&buffer=3&parallel=4` | 3 | 4 |
| E | `blocks.html?test=m4a&buffer=3&parallel=8` | 3 | 8 |

Select the full prepared song (default with a valid manifest); leave PCM
diagnostics off. Settings only apply with a valid explicit `test=wav` or
`test=m4a` parameter. Missing/invalid/duplicate buffer and parallel
values fall back to 2 and 1 respectively in engineering mode. The normal
URL ignores these overrides. Format and capacity remain fixed for a run.

For N>1 the loader fetches at most N tracks per batch, waits for the batch
to settle, and decodes strictly one at a time in source track order before
starting the next batch. It does not overlap different blocks or decode
batches concurrently. On failure it aborts siblings and awaits their
settlement before returning the error. The AAC alignment probe remains
serial and unchanged. PCM reservation is still capped at four blocks
(58.59 MiB for 16 tracks); encoded response payload for N=8 is bounded
by eight times the existing track size ceiling (2 MiB for AAC, about
3.66 MiB for WAV). Browser/network/temporary copies are not included.
Parallel streaming reads reject oversized payloads before decoding.
No transport bundling, historical preference or automatic underrun
recovery in this experiment.

Logs and automatic report metadata include concurrency and actual buffer.
The block summary's `fetch` remains summed per-track HTTP service time;
`http_wall` measures elapsed batch download time including validation.
These diverge for concurrent requests; compare the latter alongside
engine time, scheduling lead and underruns. `peak_encoded_bytes` is logical
payload held in a completed batch, not browser heap. Existing analyzer
prints the new metrics and still accepts older reports.

```powershell
python tools/analyze_logs.py --latest 6
```

For separate automated browser tests, existing runner supports
`--buffer 3 --parallel 4 --format m4a` with a compatible installed Chromium
and available AAC fixtures. Run real 10-minute tests on PC and Nemone,
keeping song, format, PCM probe setting, and initial buffer constant when
comparing concurrency. Repeat trials under similar conditions; no
performance benefit or zero-underrun guarantee is asserted from mock tests.


## v0.0.10 — navigation increment (pending physical validation)

The position slider is available during playback, pause and seek rebuilding.
Move to a position and release to seek; the preparation bar shows a rebuild.
The current format, track gains, mute and solo remain unchanged. A paused
player stays paused until Resume. Stop cancels reconstruction. Play after
Stop or end starts a fresh run at zero. Seeking currently rebuilds all
requested blocks; it does not cache already scheduled decoded samples.
A partial first block starts at the same sample offset for every track.
The seek position is aligned to the common 48 kHz sample grid. No automatic
retry, underrun recovery or continuous adaptive policy in this increment.

A seek run is not an endurance run: report elapsed is actual song position,
not wall time or listening duration; completed counts distinct fully played
blocks, excluding skipped/partial blocks. Seek count is kept in the snapshot,
and the offline analyzer flags navigation runs. Retained timing summaries
can omit repeated attempts at the same block index. The full-run numeric
telemetry improvement remains planned.

For PC/Nemone tests refresh and confirm Practice v0.0.10. Use the same
private prepared bundle, preferably the fixed AAC engineering test with
buffer=3 and parallel=4 or 8. Test forward/backward, a position inside a
block, near the end, rapid successive moves, Pause then seek then Resume,
and Stop during preparation. Keep mixer settings and verify that all
tracks return together and no stale audio is heard. Then perform a separate
uninterrupted 600-second run. No private source names or audio in reports.

## v0.0.11 — network resilience increment

This is the second approved implementation lot (patch version advanced
per AGENTS.md; score display remains a later phase). Normal and engineering
playback both enable bounded HTTP retry and automatic segment recovery.
Format, initial capacity and concurrency policies are otherwise unchanged.

Each native Fetch attempt has a 3-second deadline covering headers and body
together; retry at most once after 200 ms for timeout, network failure or
HTTP 408/500/502/503/504. Permanent HTTP errors (including 404), encoded
size/codec/grid validation and user cancellation are not retried. Parallel
siblings remain bounded and settle before release. Successful track timings
describe the final attempt, HTTP batch wall time includes retries/backoff.
Start-up format selection still has its existing 15-second overall attempt
limit, and cannot recover before the first valid format has been established.

If playback cannot continue after a transient retrieval failure or missed
audio-clock deadline, stop all sources together and rebuild at the last
playable position, never advance past an unscheduled block. Pause intent,
gains and codec are retained; an old load must settle first. At most two
automatic rebuild attempts per session, with 0.5 s then 5 s backoff.
Rebuilding pauses audible output, and resumes automatically if not paused.
A persistent outage ends in an explicit error; this is not gapless
playback through network loss. Stop and seek supersede a recovery. The UI
shows Reconnecting/progress; pause/resume during recovery preserves intent.

Logs and private reports include HTTP retry requests, recovery attempts
and successful rebuilds, underruns and last incident. Reaching the end
after a recovery is not an uninterrupted endurance result. Counts survive
text truncation; full numeric timing metrics remain a separate planned lot.

For PC automated validation run the existing block browser runner; it
injects two HTTP 503 failures then permits the same track to load, verifies
retry and recovery before testing permanent 404. On the tablet first
repeat uninterrupted AAC full playback and seek/pause/stop. Then under
supervision temporarily interrupt the connection or use controlled fault
injection on the PC; reconnect promptly and observe status, audio position
and synchronization. A long outage can exhaust the bounded recovery
attempts. Do not interpret a buffer absorbing a brief outage as proof of
recovery. Analyze reports locally before sharing compact findings.

## v0.0.12 — recovery budget rearming

The v0.0.11 real Wi-Fi trial recovered from its first interruption after
two attempts, then stopped at a second independent interruption because
the old limit applied to the entire session. The revised RecoveryBudget
allows two consecutive attempts per incident and restores that budget after
three seconds of stable scheduled audio playback. The audio clock, not the
song position or wall clock, measures stability; pause and rebuild time do
not count, a seek starts a fresh stability interval, and an HTTP retry
interrupts the interval. A second attempt still waits five seconds.

At most six automatic recovery attempts are allowed in any rolling 60-second
monotonic wall-clock window within a run. Old attempts expire independently
of the incident budget. Stop/seek cancellation does not refund an attempt.
Cumulative recovery attempts, successful rebuilds and rearm count remain in
private reports, together with incident attempts and remaining capacity.
The analyzer accepts cumulative counts greater than two and does not classify
recovered runs as uninterrupted.

For the next tablet validation use the same prepared AAC bundle. Cause a
short interruption, restore Wi-Fi and wait at least three seconds of actual
playing audio (preferably five seconds for manual testing), then interrupt
again. Confirm recovery requested/ready and budget rearmed in the compact
report. Repeat with 3 blocks/8 requests; a short interruption may simply be
absorbed by the buffer. A persistently failing acquisition must still stop.
This revision does not alter buffer sizing, format policy, HTTP parallelism
or the audio engine clock/grid.

## v0.0.13 — drain the scheduled audio and wait for reachability

Real v0.0.12 tests on the low-performance Nemone/unstable Mexico Wi-Fi
both stopped at 20.223 s after about 6.14 s of unsuccessful recovery.
With 3 blocks/8 requests, roughly 9.8 s was already scheduled but stopped
prematurely. The physical tests did not validate rearming on the tablet.

After a transient renewal failure (or a missed grid deadline), the browser
client opens one bounded 30-second wall-clock incident window, starting at
detection after the existing per-request retry. The same window covers
server probes, reload, and any subsequent rebuild for that incident; it
does not restart after a successful probe. Native Fetch must settle on
abort. One uncached same-origin HEAD /blocks.html probe at a time, at most
every 2 seconds (1-second probe timeout), verifies actual server reachability.
No server endpoint or music fixture changes. Initial format selection still
uses its existing startup policy. Permanent invalid files or HTTP 404
remain terminal. The initial parallel batch may have attempted retries
before loss is recognized; no parallel audio acquisition while probes fail.

Preserve already scheduled audio until its natural end. Retry only the
missing block once the server replies. If loaded with enough lead, schedule
on the original grid without resetting position or consuming recovery
attempts. Otherwise allow the scheduled tail to finish, clamp progress at
the exact missing block boundary, then rebuild. Do not skip audio or
reallocate until an aborted decode settles. If the network is down longer
than the bounded window, stop explicitly; pause time cannot extend the
wall-clock window. Stop/seek cancels the incident; familiar numeric recovery
budget and stable three-second rearm remain for actual reconstruction.
Mix and user pause state are preserved. No guarantee of uninterrupted audio
through outages longer than the scheduled reserve.

Reports expose network incident count, probe count, seamless refills,
buffer drains and cumulative incident wall milliseconds (includes refill
and rebuild time, not a measured physical Wi-Fi outage duration). Existing
recovery and retry counts remain separate. UI shows remaining scheduled
audio during reconnecting and a waiting indicator when the buffer drains.

PC: browser runner now injects two independent 18-second server outages
affecting both audio and HEAD probes; verify exact boundary, two recoveries,
rearm, and permanent-404 behavior. Tablet: repeat AAC 2/1 and 3/8; cause
a short interruption, then a longer interruption that drains the buffer,
and restore Wi-Fi within the window. Repeat after audible stable playback.
Check Stop during wait and expiry for persistent outage. No actual Chromium
fault injection or physical sound acceptance has been performed here.

### v0.0.14 — Physical Wi-Fi diagnosis and manual reconnect

The Nemone low-performance Android tablet on variable Wi-Fi recovered the
first v0.0.13 outage after 20.08 s of probes plus 4.43 s of reconstruction,
resuming at 55 s. A second incident drained at 75 s; all 15 probes failed
within 30 s. Actual Wi-Fi reconnection time remains unknown.

The incident deadline is now 60 s (including any rebuild); one uncached
probe at a time, at least 2 s between starts, with a 3 s individual timeout.
HEAD and GET alternate on the tiny same-origin connectivity.txt resource.
GET checks the expected three-byte response. The diagnostic server records
private request receipts correlated by random run identifier and probe
number. Restart diagnostic_server.py after updating. A basic static server
can serve the file but will not record receipts. The browser records initial
online state, online/offline events, each probe's status, outcome, duration
and time. Browser online does not establish server reachability.
After a terminal network timeout or exhausted recovery budget the user can
select **Reconnect and resume**: same track controls, position and codec;
a fresh incident, retaining cumulative counters and rolling attempt cap.
No new automatic loop, no change to memory/format/concurrency policy.
A permanent HTTP 404 remains terminal.

Run `python tools/analyze_logs.py --latest 3` for safe correlation counts
and last six probe/event records. Receipt journals rotate at 1 MiB, retaining
the previous file, outside the repository. An absent receipt is not proof
that the request never arrived (static server, storage failure or rotation).
A receipt proves handler arrival, not successful response delivery. Never
share the raw receipt journals or commit them.

### v0.0.15 — Preload before Play and separate recovery deadlines

The physical AAC 3/8 trial found the server 58.16 s after an incident;
the first block decoded in 1.413 s, but the shared 60 s deadline aborted
the second block. The user confirmed manual reconnect succeeded (its exact
position was not independently confirmed by the report available then).
Discovery now has a 60 s window, followed by one reconstruction window of
15 s from the FIRST successful probe, bounded by 75 s total. A second
probe or reconstruction failure does not renew that window. The existing
incident/rolling attempt limits and manual reconnect remain. Browser
foreground timing is assumed; background/sleep timing is not validated.

Once prepared-song metadata is available, blocks.html automatically
selects format and decodes the bounded initial target without resuming the
AudioContext or scheduling sources. Preparing is orange; green Play
means the selected two-to-four blocks are ready. A user Play gesture
resumes the context and schedules the retained samples; blue indicates
playback. No autoplay. Stop releases the prepared samples; after stop,
end or error, Prepare again rebuilds the startup reserve and waits for
Play. Engineering duration/PCM diagnostic changes when ready discard the
unplayed reserve and prepare again. Failed startup is visible and can be
retried explicitly. No new playlist, format preference or dynamic
resize policy. Normal audio remains mono-track mixing to the existing
output. Optional diagnostic reports now include preparation duration and
separate discovery/reconstruction timeout counts.

Windows Codex: run browser tests for WAV and AAC separately, including
`python tests/run_block_browser.py --format m4a --buffer 3 --parallel 8 --late-return`
(using generated fixtures or the existing private local server via --url).
The optional test injects 57 s outages and delayed first-track responses,
then a persistent outage followed by manual reconnect. It takes several
minutes. Verify Ready before Play and no audible autoplay on actual devices.

Next approved feature, after v0.0.15 physical validation: per-track
Left / Centre / Right assignment with independent level, mute and solo.
Centre preserves the existing dual-mono output level; left/right direct
the selected track to one speaker/headphone channel. Avoid expanding PCM
channels or changing the sample grid. Validate channel isolation, centre
level, mono-device behaviour, gain interaction, and persistence across
pause, seek and recovery before release. No routing changes in v0.0.15.

### v0.0.16 — Assign each track to Left / Centre / Right

The v0.0.15 physical tests on the low-performance Nemone tablet and
variable Mexico Wi-Fi reported three successful automatic recoveries in
AAC: 2/2 with two blocks and sequential acquisition, 1/1 with three blocks
and eight concurrent requests. Initial preparation was 2.644/3.118 s;
logical PCM was 29.30/43.95 MiB. The 3/8 setting is the preferred
engineering reference, not a new default. Short seamless outages, the
55–60 s late discovery boundary and a ten-minute uninterrupted v0.0.15
run remain to validate. The user reported a possible initial audio
silence; the cause has not been verified.

Each track now has a Left / Centre / Right selector in blocks.html.
Centre (default) reproduces the old mono-to-stereo level: the post-level,
mute and solo signal is sent at unity to both channels. Left and Right
send it exclusively to the respective channel. Existing volume and
normalization stay unchanged. Changes during playback are smoothed with
a 5 ms time constant; allow a short settling interval before assessing
channel silence. A declared mono output or unavailable merger retains
the previous direct path and disables routing controls. Physical stereo
requires a stereo-capable output/headphones; browser routing does not
override OS mono audio or physical wiring.

Routing persists across block refill, pause, seek and automatic/manual
reconstruction within one prepared run. A new preparation starts at
Centre (as with existing level/mute/solo reset). No settings persistence
across reload or new song yet. No new multichannel file format, server
traffic, PCM reservation or buffer policy; the small extra audio graph
may add CPU work and is not yet measured on the target tablet.
Diagnostics log route assignments by numbered track only; existing
optional mono mix probe is pre-routing, not proof of channel isolation.

Browser runner includes an OfflineAudioContext graph check against the
old direct centre path, exclusive channel output, mute/solo, mono
fallback, and two adjacent blocks. Run on PC in WAV and AAC. Physical
test with stereo headphones: solo one audible track, switch Left,
Centre, Right, check volume and mute, then pause/seek/reconnect and
verify assignment stays the same. Repeat with diagnostics off.

### v0.0.17 — Adaptive PCM buffer

Automatic playback now adjusts its target between two and four five-second
blocks (29.30–58.59 MiB logical decoded PCM for 16 mono tracks at 48 kHz).
The initial selection uses the existing first decoded block measurement.
During uninterrupted playback, a block taking >=3000 ms to prepare or
having <1500 ms remaining scheduling lead raises the target by one, up to
four. A new network incident also raises it once. To shrink by one, require
at least 12 consecutive fast preparations (<=2000 ms, lead >=3000 ms)
spanning at least 60 advancing audio-clock seconds. A retry, pause, seek or
network incident clears stability. This is an experimental heuristic,
not a guarantee: sustained preparation slower than five seconds will
eventually consume even the largest reserve.

Growth allows the existing serial block pump to refill, no new competing
decoder. Shrink stops new reservations until scheduled sources naturally
end; the effective reservation ceiling can temporarily exceed the lower
target, never four blocks. No eviction, rescheduling or clock reset.
Recovery uses the current target within the existing deadlines. Format,
parallelism, stereo graph, recovery budgets and source schedule remain
unchanged. Fixed engineering configurations 2/3/4 remain fixed.

Engineering comparison: `blocks.html?test=m4a&buffer=auto&parallel=8`
versus the same URL with buffer=3. The normal automatic player uses
existing format/parallelism policy (parallel=1). The compact analyzer
reports initial/final target, growth/shrink counts and bounded decisions;
renewal metrics exclude the initial prebuffer, not the final capacity.

Run the existing fixed WAV/AAC browser suites, including the independent
offline stereo test; for an explicitly mono device the real-time UI
routing checks are skipped. Run additionally
`python tests/run_adaptive_browser.py --url "<local blocks.html?test=m4a&buffer=auto&parallel=8>"`
to exercise a network interruption on prepared local fixtures.
On Nemone, compare automatic with fixed 3/8, repeated long playback and
network incidents. Record actual changes, margins, memory and sound.

### v0.0.18 — Consolidation and musician interface

The block player no longer displays the diagnostic panel by default, including
ordinary engineering comparison URLs. Automatic start, checkpoint and final
reports, their retained logs, and retransmission of pending reports remain
enabled independently of the panel. Optional PCM probes are off in this mode.
For local engineering investigation only, append `&debug=1` to an explicit
`test=m4a` or `test=wav` URL; the collapsed Diagnostics panel is then available.
This flag controls presentation, not authentication or access to server logs.
The older local-file Phase 0 page is a separate engineering proof of concept
and retains its local diagnostic log.

No change to the adaptive policy, format selection, routing, or recovery
deadlines. Repeat the physical 600-second adaptive and fixed 3/8 comparisons,
including a 4->3->2 shrink and a short outage fully absorbed by the buffer.
A full 120-block mock-clock regression verifies bounded reservations, source
alignment and request order; it cannot establish real-device sound quality.

### v0.0.19 — Independent demonstration score

The block mixer now has a **Show score** button. It displays the two-page
public-domain Old 100th demonstration with manual page navigation, 100–200%
zoom and an optional link to the source PDF. On larger displays it sits
beside the track mixer; on narrow screens it sits above the track controls.
No page requests occur until it is opened. Only the selected page is attached
to the DOM; zoom changes CSS width, not audio scheduling or image resolution.
A missing page displays a local error and Retry; it never stops playback.

Pages are pre-rendered from the PDF on the development/server side at 144 DPI
so Android need not support inline PDF rendering or download a PDF runtime.
See [score source and regeneration](examples/score/README.md).
The demonstration is intentionally **not synchronized or associated with
the current audio selection**. No new runtime libraries, server changes or
audio engine changes. Import of arbitrary PDFs and score timing maps is a
later phase. Use the engineering AAC adaptive 2–4 / parallel 8 URL for
physical comparisons with v0.0.18.

### v0.0.20 — Synchronized score demonstration (Old 100th)

From practice, prepare the public-domain demo once (FFmpeg and ffprobe on PATH):

```powershell
python tools/prepare_score_demo.py
```

This creates only `fixtures/score-demo/`, a generated local bundle, with
48 seconds of music (melody, octave, click; 13 silent slots) padded to a
50-second grid. It refuses an existing output. It does not replace
`fixtures/blocks` or `fixtures/blocks-m4a`. Generated audio stays out of Git.
Use `blocks.html?demo=old-100th&test=m4a&buffer=auto&parallel=8` (or test=wav).
No fetching the selected private song in this mode; missing/unexpected demo
manifest fails closed. Without the demo flag, the original player and
unassociated score display remain unchanged.

Open **Show score**. In demo mode **Follow playback** starts checked.
The current note is highlighted and page 2 is selected automatically at
24 seconds. The engraving is unbarred, hence note-level mapping instead
of invented measures. Uncheck Follow playback for manual navigation;
recheck to return to the current playback position. At 48 seconds the
highlight disappears during the final two seconds of silence. Pause,
seek, and reconnect use the existing audio position; no second clock.
Page requests remain on demand; a failed image is locally retryable.

Run `python tools/generate_score_map.py` after changing demo notes or
the engraving layout (keep geometry in sync). The map has 32 contiguous
half-open sample intervals. Score actions have bounded retained events
and cumulative counts, included in normal reports and the compact analyzer.
This is a controlled demonstration, not automatic score/audio alignment.

Chromium validation (with the local diagnostic server running):
```powershell
python tests/run_score_browser.py --url http://localhost:8080/blocks.html --format m4a
python tests/run_score_browser.py --url http://localhost:8080/blocks.html --format wav
```

### v0.0.21 — Score-first musician views

Since v0.0.34, only the validated demo opens directly on Partition.
Ordinary playback opens on Mixeur.
Mixeur reveals the existing track controls without recreating them or
altering the underlying transport. The common Play/Pause/Stop, reconnect,
progress, status and version are above both tabs. The header stays visible
while scrolling except on very short landscape viewports. Tabs support
keyboard arrows/Home/End and selected-state accessibility.

The score observes the latest engine position even when its panel is
hidden. Reopening it follows the current page if follow is enabled;
zoom/manual settings and mixer controls remain unchanged. No page
requests for hidden intermediate cues. The Full screen button attempts
native fullscreen on a user gesture; if unsupported/refused, the
application expands to available browser width instead. Both views
and shared transport remain available. Fullscreen does not affect audio.

Use the same v0.0.20 isolated demo fixture bundle; no regeneration is
necessary if already prepared and valid. Browser checks include
switching tabs and preserving a mute/routing setting, returning to the
score after a page boundary and testing fullscreen/expanded presentation.

### v0.0.22 — Compact zoom, local preference and note navigation

The score zoom steps are 50/75/90/100/125/150/200%. Zooming out makes
more of the current page visible vertically; smaller pages are centered.
Both original score pages retain their existing notes and layout. The
last selected percentage is stored independently on each browser/origin
using the allowlisted `openstagemix.practice.score.zoom` key. Invalid
values or unavailable storage fall back to 100% on reload; zoom still
works for the session. No account, server write, or external storage.

When the score matches the isolated demo and the engine is playing or
paused, tap a note to seek to its exact starting frame. The point is
normalized using the rendered image bounds, so scrolling and zooming
do not change the mapping. Blank space, loading/stale images, unmatched
scores, stopped/ready state and recovery/rebuild are not seekable.
Uncheck Follow playback to browse to another page and tap a note there;
the follow setting remains as chosen. Resume is explicit after a paused
seek. The existing progress-slider seek pipeline is shared, with no
change to the audio engine. Accepted note seeks are reported with the
target musical time in the bounded score activity summary.

The demo has unbarred note intervals rather than invented measures;
generic PDF/audio alignment remains future work. Existing prepared
audio files and score rasters are unchanged.

### v0.0.23 — Responsive notation and known tempo

The score uses the measured width of the available browser viewport at
every zoom. The musical symbols and minimum note spacing scale with zoom;
the staff stays full width. For example, with a 720 CSS-pixel width and
300 CSS-pixel usable height, 100% shows 8 notes per staff and 2 systems,
75% shows 11 notes per staff and 3 systems, and 50% fits all 32 notes
in two systems. Counts vary with the available dimensions and orientation.
Follow, exact note seeking and browser-local zoom remain available.
The known 120 BPM tempo of the isolated demo is shown in red in the
shared header; unrelated audio has no tempo display. No tempo is guessed.
This is structured notation reflow for the existing public-domain demo,
not a general PDF parser or tempo detector.

### v0.0.24 · isolated tempo and pitch preview

The standard player retains the direct path. On loopback or trusted HTTPS,
append `&dsp=1` to an existing blocks.html query to try the shared header
controls before Play. Stop before changing settings. Reset selects 100%
and zero semitones. All tracks, including percussion and click, are shifted.
The preview is pending listening and device acceptance. See the
[experiment and regression instructions](docs/TEMPO_PITCH_PREVIEW.md).

### v0.0.25 · compact score view

Open blocks.html as before. For optional rehearsal controls use a trusted
secure origin and add `dsp=1` to the query. Expand **Tempo / pitch** before
Play to set the speed or key and close it to recover score space. The
values stay visible on both tabs. Stop before changing them. A greyed-out
Prepare again button waits for outstanding work such as the final report.
The existing automatic codec policy remains available without a test
override. A forced AAC test can fail if the browser cannot decode AAC.

See [review and proposed integration boundaries](docs/CONSOLIDATION_025.md)
and [validation evidence](docs/VALIDATION_025.md).

## Experimental 0.0.26 - local validation only

See [Windows evidence and safe replay](docs/VALIDATION_026.md) and
[DSP audit and private HTTPS proposal](docs/AUDIT_026.md).
The origin proof is isolated from the HTTP service. No Wi-Fi upgrade.

## Practice 0.0.31 - select directly on the score

Before Play, after Stop or while paused, tap a note to mark A (green).
Play starts there, or at the beginning with no marks. Tap a later note
to mark B (red). B is the first excluded note. Tap another later note
to move B. Tap B again to keep only A, or tap A to clear both. A note
before A replaces A and clears B. Stop retains the marks.

During playback, tapping seeks. Seeking outside the loop clears it.
Songs without a linked score retain the numeric controls.
See [boundary measurements](docs/VALIDATION_027.md) for the existing restart gap.

## 0.0.32 - Automatic preparation after Stop

On a linked score, Stop during playback or pause prepares the song again automatically. Wait for Play. A and B remain selected.

## 0.0.33 - Collective start prototype

[Collective start prototype](docs/COLLECTIVE_START.md) is opt-in and limited to one synthetic 30-second session on loopback. Regular playback has no group connection.

## 0.0.34 - Conditional score display

Open `blocks.html` for the mixer, transport and numeric A/B controls.
Existing songs require no regeneration. The Partition tab appears only
with `blocks.html?demo=old-100th` and matching isolated demo metadata.
A failed score load leaves the mixer and valid audio available. An
invalid demo identity never redirects playback to an ordinary song.
See docs/TEST_PLAN.md for local Chrome checks.

## Individual library (0.0.37)

Run `python tools/library_server.py PUBLISHED --logs REPORTS` from practice.
Open http://127.0.0.1:18037/ on this PC. Choose a title and use Library
to return. Keep both directories private and outside Git. Stop with Ctrl+C.
The existing standalone demo server remains separate.

Each direct child of PUBLISHED contains a complete prepared bundle/ directory
and a sibling song.json such as

```json
{"version":1,"id":"ec578368-f16a-4c1c-bb7d-153d615bb99e","title":"Example","published":true}
```

Use a permanent unique canonical UUID. Artist and revision are optional
strings named artist and revision. For verified playback add analysis_sha256
from the trusted publisher's SHA-256 of the exact verified audio-analysis.json
bytes. Never accept the digest from an untrusted import. Without a pin,
expect the conservative Legacy label and -30.1 dB. A bad pin excludes the song.

## Static HTTP(S) library and existing HTTPS proxy (0.0.38, prototype)

From practice/, use Python 3.12+ standard library. No Node, FFmpeg or browser
automation dependency at runtime. Select either the existing local server or
`python tools/http_library.py --base https://storage.example.test/published/ --address 192.0.2.1 --cache CACHE --logs REPORTS`.
These are documentation placeholders. Use dedicated private absolute directories
outside the checkout, separate from each other and from inputs and preparation.
The storage operator explicitly approves the URL and numeric destination IP.
Dial only that address with the URL hostname for Host, SNI and certificate
verification. No ambient proxy, URL credentials, redirects or browser URL input.
For synthetic PC fixtures only, `--test-http` permits literal loopback HTTP
with matching address. Serve static responses with Content-Length and no
compression. Never expose unpublished material on a public storage origin.

Publish index.json last, after fully writing immutable entries. Example shape
(replace placeholders with lowercase digests and a canonical UUID):

```json
{"version":1,"songs":[{"id":"<uuid>","revision":"r1","path":"items/r1",
"song_sha256":"<64 hex>","bundle_sha256":"<64 hex>"}]}
```

Each path uses slash-separated ASCII letters, digits, underscores, dots and
hyphens, without leading dots. It contains the 0.0.37 song.json (published,
matching id and mandatory revision string) and bundle/. Hash exact song.json
bytes. For the bundle, hash the concatenation, in sorted relative filename
order, of each UTF-8 grid name, a zero byte and its raw SHA-256. Include root
and format manifests, probe and all blocks. Exclude audio-analysis.json;
its separate song.analysis_sha256 pin and internal bundle digest must match
before activation. Unpinned entries retain fallback behavior. No score
association is defined by the local contract. The publisher is trusted;
hashes cannot prevent replay of an old valid index.

Startup reads only the index (256 KiB, 256 entries) and song metadata (4 KiB
each, 60 s total). Invalid discovery aborts startup. Restart to refresh or
revoke. Selection stages one revision at a time (300 s, 5 s socket timeout,
15 s response deadline, 1 MiB per block, 120 blocks per track). Use a single
process per exclusive cache. Verify before same-volume rename and again on
first cache use after restart. Cache identity covers source URL, entry path,
song bytes including UUID/revision and bundle digest. Busy selection returns
503; retry later. Failed revisions stay unavailable until restart. No automatic
eviction or stale fallback. Reserve a volume quota including filesystem
overhead; `--cache-gib` bounds cached file bytes including staging (default 5,
maximum 10). Stop before manual cleanup of obsolete or corrupt cache entries.

Both servers default to loopback. Proxy mode requires `--origin` (canonical
HTTPS DNS origin without path), `--proxy` (exact peer IPv4) and, for separate
containers, `--bind` (specific private interface IPv4). Preserve canonical Host,
pass browser Origin unchanged and strip Forwarded and X-Forwarded-* entirely.
Use a dedicated origin at / for all routes including modules and diagnostics.
No public backend port. Existing proxy handles TLS, authorization and VPN-only
access for IPv4 and IPv6. Confirm content rights separately. Before any pilot,
review restricted bridge connectivity, explicit storage egress, private log
and cache quotas, unprivileged runtime and proxy timeouts for cold selection.
No deployment configuration is included. A synthetic pilot could start with
1 vCPU and 512 MiB, subject to measurement and separate approval.

## Optional Nextcloud source (Practice 0.0.39)

Use the static library command above with `--nextcloud`. Set `--base` to
the approved HTTPS installation root (including any simple installation
prefix), excluding the DAV path, user and credentials. Keep the pinned
`--address`. Inject these variables through a protected runtime environment
available only to the service. Never put their values in URLs, command
arguments, diagnostics, tracked files or browser configuration.

- `PRACTICE_DAV_USER` is the service login and DAV user segment.
- `PRACTICE_DAV_FOLDER` is the published folder relative to that user's root.
  Use raw names separated by / with no leading or trailing slash. Spaces and
  Unicode are encoded once. Escapes, dot segments and URL delimiters are rejected.
- `PRACTICE_DAV_PASSWORD` is a dedicated revocable app password.

The server uses [Nextcloud WebDAV GET](https://docs.nextcloud.com/server/latest/developer_manual/client_apis/WebDAV/basic.html)
under `remote.php/dav/files/{user}/{folder}/` with Basic authentication over
verified TLS only. The same static response requirements and strict relative
index paths apply. Missing credentials or failed discovery stop startup.
Anonymous HTTP(S) and local configurations remain independent.

Restrict the dedicated account to read-only published content using folder
permissions. An app password grants no read-only guarantee. Keep editor-only
deposits, independent preprocessing workspace, approved immutable publication
(index last) and disposable private cache separate. Never mount Nextcloud
internal storage. Authenticate musicians separately before any private pilot.

Each new player page request checks the current authenticated index row and
exact pinned song metadata, including cached and previously opened selections.
Cold transfers recheck before publication. A denial, source outage or changed
publication blocks that selection with 503 until restart. Refresh the catalogue
by restarting. Existing media routes can still serve previously activated
sessions until shutdown. Revocation cannot retract delivered bytes or erase
the cache. Stop the service to invalidate active routes and apply the separate
private cache retention policy. Do not assume instant revocation.

For isolated tests run `python -B -m unittest discover -s tests -p test_nextcloud.py`
from practice/. Only this fixture needs the OpenSSL CLI to issue a temporary
loopback certificate. No OS trust or actual Nextcloud account is required.

## Optional stored transport archive (Practice 0.0.40)

From practice/ with Python 3.12+, run
`python -B tools/package_library.py ENTRY NEW_CATALOGUE` offline. ENTRY is
one stable published-format directory with song.json (including UUID,
published flag and revision) and a complete prepared bundle/. NEW_CATALOGUE
must be a new private directory with an existing parent outside ENTRY.
Reserve room for both the snapshot and archive. This utility does not
preprocess, change gain, upload, merge indexes or edit the original.

The resulting single-song index.json contains the existing fields and an
optional archive object like
`{"path":"<uuid>/bundle.zip","bytes":23376833,"sha256":"<64 lowercase hex>"}`.
The path is relative to the catalogue root. song.json remains outside the
ZIP. Only use the generated ZIP, never repack with a desktop archive tool.
Keep revisions immutable. For an approved publication use a distinct
catalogue or deliberately integrate the row into the existing index,
transferring the index last. Do not overwrite another catalogue. Previous
clients still need the unpacked layout. Entries without archive retain
individual downloads on the new server.

For private Windows PC use, set PRACTICE_DAV_USER and PRACTICE_DAV_FOLDER
in the runtime environment and invoke
`./tools/start_practice.ps1 -Base $approvedBase -Address $approvedIP`
from an interactive PowerShell console with Python 3.12+ via py -3.
The launcher prompts without echo. No saved password or site configuration.
The Windows cache defaults to %LOCALAPPDATA%/OpenStagePractice/Cache and
the launcher uses a separate Reports directory. Use one process per cache.
Close older temporary validation launchers before testing. This launcher
does not perform automatic playback or retry failed credentials.

Cold page requests return HTTP 202 with progress and a two-second refresh.
Keep the tab open. Leaving the tab does not cancel a shared preparation.
Ctrl+C stops the server and requests cooperative cancellation at chunk,
file and phase boundaries. In-flight I/O and verification may take time to
finish. A failed selection returns 503. Resolve the cause and restart.
No automatic retry, alternate transport or silent eviction. The default
cold budget is 300 s, adjustable via --timeout (1–900 s) or -TimeoutSeconds.
Socket timeout is at most 5 s. Individual metadata and legacy responses
retain the 15 s cap. The ZIP streams within the cold budget. Budget for
existing cache + ZIP + all extracted bytes, plus a separate filesystem quota.
Stop before cleaning obsolete revisions or abandoned staging after a crash.

## Individual HTTPS entry point (0.0.41)

Use only behind existing private access control (VPN and authenticated gateway).
The storage account cannot authenticate musicians. Use a dedicated origin, valid
trusted TLS certificate and internal DNS. Example arguments from practice/
for a trusted proxy on the same host, with placeholders to replace locally

```sh
python tools/http_library.py --origin https://practice.example.org --bind 127.0.0.1 --proxy 127.0.0.1 --port 18037 --nextcloud --base https://storage.example.org/ --address <storage-ip> --prompt-password --cache <private-cache> --logs <private-logs>
```

Supply PRACTICE_DAV_USER and PRACTICE_DAV_FOLDER only to the service.
Use a read-only application password via interactive prompt. The storage base
ends before remote.php. Its pinned address must serve a trusted certificate
for that hostname. Keep one process per cache. Restart to refresh the catalogue.
On startup failure the operator checks the sanitized terminal error. During
selection the player shows progress, then an explicit Retry on failure.

Forward the entire root unchanged with the exact canonical Host, preserving
browser Origin. Strip Forwarded and all X-Forwarded-* fields. Disable proxy
response caching. For a separate gateway bind the private backend address,
set --proxy to its exact private peer IP and firewall direct access.
Never publish the backend directly. Keep scripts, worklets, diagnostics and
audio on the same secure origin. Individual mode needs no WebSocket.
Future collective mode will need a separately reviewed authenticated WSS
upgrade and Origin checks. Validate the browser secure context and AudioWorklet
before playback. Existing sessions may continue after storage revocation.

## Compact productions

When PAN is disabled, the output stays centred. Editing other controls keeps the saved stereo PAN for later stereo use. Reset mix clears it too.

Use tools/preprocess_song.py with the existing ordered input list, a fresh
--output directory and --full-song --apply-common-gain --compact. Preserve
the usual input review. Keep each track UUID with its logical source when
reordering or rebuilding. Pass --track-ids with comma-separated canonical
UUIDs in input order. Omitting it generates fresh IDs and resets matching.
Publish using the existing package tool. Use a compatible reader for schema 3.
For sibling productions supply both parent_song_id (shared song UUID) and
production_name in song.json. Give each production its own id and revision.
The catalogue shows a flat list. Keep private materials outside this repository.
