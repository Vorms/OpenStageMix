# OpenStageMix Practice — Phase 0

Experimental local multitrack rehearsal module. It is separate from the
existing live monitoring firmware and server. Not production-ready.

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

The prototype displays `Practice v0.0.3` below the heading on both the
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
