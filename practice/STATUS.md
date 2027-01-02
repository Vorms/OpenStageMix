# Practice — validation and handoff

## 0.0.41 draft #32 mono restore review (base 1354e51)

Windows, Node 24.14.1. Before the fix, node --test tests/preferences.test.js
passed 37 to disabled PAN instead of zero. After the fix npm test passed
164/164 including mono edits, stereo recall and reset.
Python 3.12.12, Playwright 1.66.1, muted Chrome 159.0.8154.113 on loopback.
Using synthetic prepare_compact_smoke.py entries and make_server, open each
blocks.html?test=m4a and count audio requests and decodeAudioData calls to
ready. For 1/3/16 tracks both counts were 3/7/33, all M4A. The initial
2*N assertion omitted probe.m4a. Confirmed that probe first, then 2*N.
No physical listening or live hosting validation.

## 2026-12-31 - Practice 0.0.37 / #22

Frozen de90cf0, library e716d44, UI cd634bd55039656f5ab457d4d817d0ed5538e984.
Windows, Python 3.12, Node 24 and Chrome 159 on loopback. Synthetic only.

- python -B -m unittest discover -s tests -p test_library.py passed three.
  Windows skipped symlink creation. Check the Linux unit job for coverage.
- node --test tests/loop-panel.test.js tests/block-app-diagnostics.test.js
  tests/sample-guard.test.js tests/version.test.js passed nine.
- python -B tests/run_library_browser.py SYNTHETIC passed with the existing
  verified WAV/AAC tone, a legacy copy and an invalid entry. Two selections,
  distinct labels, verified to legacy to verified, protected output, active
  meters, no stale score or numeric controls, LIMIT cleared after about 3 s.
  The automatic selection check does not force both codecs separately.
- Use existing #21 evidence for unchanged audio paths. No endurance rerun.
  The earlier end-of-score highlight issue remains outside scope.

Tablet pending. No trusted LAN HTTPS route confirmed. USB device and reverse
queries did not respond. No network changes. On an authorized synthetic
origin in Chrome verify isSecureContext and AudioWorkletNode, then open
blocks.html?test=wav&debug=1 and blocks.html?test=m4a&debug=1 separately.
Record USB or Wi-Fi, device, browser, Master, meters, limiter, continuity,
underruns and responsiveness. Keep private listening separate. No acoustic
sync claim. Await maintainer review before integration.


## 2026-12-31 - Practice 0.0.36, #20, draft for review

Implementation 9802cf3c957059536322f26c624c952fbe45ebaa on frozen b54a216.
Windows, Chrome 159.0.8154.113 headless, Node 24, Python 3.12, FFmpeg 9.1.
Generated signals and public demo only. Local loopback diagnostic server with
a test-only request queue of 64. No preprocessor or transport changes.

- npm test passed 159. Python unittest discovery passed 68.
- run_master_browser.py with the synthetic bundle in TEST_PLAN passed.
  Both codecs started at unity. Bad pin selected -30.1 dB. Boost triggered
  the latch, reset and Master mute worked. Missing worklet blocked playback.
  Mono and stereo at 44100 and 48000 preserved marker indices and limited
  from the first overloaded frame. One second rendered in 5.6 to 12.6 ms.
  Chrome trace for dry WAV, 992 handler calls, wall time median 6 us,
  p99 71 us, max 309 us. The separate kernel benchmark p99 was 4.69 us
  per quantum averaged in batches of 64. These observations exclude device
  latency and do not establish a sustained CPU guarantee.
- run_browser.py passed both codecs, 16 markers, maximum error 0.023 ms
  at 44100 and zero at 48000. run_block_browser.py passed both formats,
  six blocks each with zero underruns, peak reserved PCM 29.30 MiB,
  two 18 s outages and missing files. Nine offline routing cases passed.
- run_bypass_browser.py, run_dsp_browser.py and run_loop_browser.py passed.
  A/B onset relative to scheduled A was 0 ms dry and 53.35 ms with DSP.
  Loop restart gaps remain measurable. No gapless playback claim.
- run_group_browser.py --smoke and --loaded passed. Loaded WAV and M4A
  with 2, 5 and 8 clients, dry and DSP, yielded 60 observations. Maximum
  software spread 14.467 ms against 50 ms, maximum 3 s drift 5.633 ms.
  Output timestamp estimates reached 51.241 ms. Acoustic alignment,
  tablet listening over trusted HTTPS and sustained device load remain open.
- run_conditional_score_browser.py passed both formats. run_score_first_browser.py
  passed nine viewports and five independent contexts.
- run_dsp_recovery.py passed both formats at 10 s. run_adaptive_browser.py
  passed M4A with target 2 to 3 on installed Chrome.
- Open baseline failure in run_score_browser.py line 68 for WAV and M4A.
  Highlight still visible after natural end. Later assertions did not run.
  Track separately. No score fix or relaxed threshold in this change.

Next step is maintainer review before any integration or deployment.


## 2026-12-27 — consolidation checkpoint

Prototype reference: `a385c04850b77a13f5196b38979259d642595fbb`
(branch feature/practice-proof-of-concept; draft PR #5, issue #4).

| Check | Evidence / status |
|---|---|
| Windows PC manual functional test | Maintainer reports prototype works; exact browser/format and performance not reported. |
| Windows local Codex preflight | Reports branch and SHA recovered, AGENTS.md and README read, Node 24 tests 6/6, server started and HTTP verified from PC; no source edits. |
| CI unit tests | 6/6 passed. |
| CI offline browser WAV, 16 tracks | 44.1 kHz: 0.023 ms maximum peak timing error; 48 kHz: 0.000 ms, short fixtures. |
| CI AAC/M4A | Decode failed in CI Chromium at both sample rates; cause not conclusively isolated. |
| Android tablet | Maintainer reports successful functional demonstration on 2026-12-27 after the test-only loading correction. Device/browser details and quantitative measurements pending. |
| Long-duration playback, CPU, memory, iPad | Not validated. |

Source of Windows/Android observations: maintainer and local Codex handoff
reported in conversation. CI evidence: [run 52068381210](https://github.com/Vorms/OpenStageMix/actions/runs/52068381210).
No private network details recorded.

## Android phone — approved test-only correction

The maintainer reports downloading the three demonstration files to Android
but being unable to select multiple files at once. The approved change adds
one button to fetch those fixed files from the same static HTTP server. It does
not access Android Downloads or change the existing audio engine or file picker.
Acceptance: three tracks appear in order without selection; playback and
independent controls work; missing files report an error. See the subsequent
physical-device report below.

Local verification (Node 24.24.0): `npm test` passed 9/9, including three
new loader tests (fixed names/order, missing file, network failure);
`node --check src/app.js` passed. Browser UI test could not run because the
Chromium executable was missing in the test environment. Existing CI M4A
limitations above remain unresolved.

## 2026-12-27 — Android tablet functional test

Tested implementation reference: `b797dcbe4cc403b50ab6f368af4ff5e7bf19469c` (demo-loading correction).
The maintainer reports that the test was completely successful on the Android
tablet (Nemone brand, described by the maintainer as low-performance), following the instructions to use the bundled three-track M4A demo.
This is a user-reported short functional success on one physical device, not
an independent measurement. Exact checked-out SHA, tablet model, Android and
browser versions, individual control-by-control observations, CPU, memory,
timing and long-duration behavior were not supplied. Phone playback is not
separately confirmed.

CI for the demo-loading commit: [run 52145163993](https://github.com/Vorms/OpenStageMix/actions/runs/52145163993).
The unit job passed; the browser integration job failed in
`python tests/run_browser.py`. The earlier M4A decoding issue in CI remains
unresolved; the tablet success does not establish universal AAC compatibility.

## Next action (validation only)

1. Preserve the validated audio engine; use the approved demo-loading aid.
2. Record the successful tablet model, OS/browser version and URL scheme
   (without private address), and separately confirm phone playback if needed.
3. Confirm independent level/mute/solo, and record long-playback resource use
   and any interruptions in later validation sessions.
4. Reproduce issues and propose a correction if necessary; do not implement
   until the maintainer approves. Do not start TypeScript migration, tempo,
   scores, Nextcloud, buffering or new features during consolidation.
5. Keep the draft PR open; phase 0 is not fully validated.

## 2026-12-27 — progressive device-load validation preparation

Maintainer approved further tests only. The approved UI aids load 8 mono
WAV tracks for 60 seconds and 16 mono WAV tracks for 30 seconds from locally
generated fixtures. At a 48 kHz context both allocate about 87.89 MiB PCM.
16 tracks for 60 seconds exceed both limits in WAV; test rejection on PC.
Five and ten minutes exceed the current full-buffer design and remain
calculated limits, not measured playback results. See README and test plan.
The playback engine and guardrails are unchanged. Device test results pending.

Local preflight: Node 24.24.0, Python 3.12.16. `npm test` passed 12/12
(including three new profile-loader tests); `node --check src/app.js`
passed. Both generator commands in README succeeded: 16 WAV files per
directory, mono PCM16/48 kHz, exact 30/60-second frame counts verified.
A local Node HTTP server test using the actual loader retrieved 8x60 and
16x30 profiles and verified counts, sizes and headers (43.95 MiB per
profile). No browser executable was available in this environment, so real
browser decoding/playback, CPU and peak memory are not validated.

## 2026-12-27 — inaudible 8-track device test

Implementation reference: `fababad6b64b61adb1ba2f84a2f3fe1cbdabf657`.
The maintainer reports 8x60 WAV load/decode in 6.8 s on the Nemone tablet
and 0.6 s on the Windows PC, but no audible output on either device.
The actual status line, context state, source lifetime, browser versions and
PCM measurements were not provided. The timing is the prototype's displayed
load/decode time, not isolated network time. A one-sample impulse at reduced
mixer gain may be hard to hear; the cause remains unverified.

Approved correction: diagnostics only (bounded log, observed source/context
activity indicator), without changing fixtures, engine, or gain policy.
Retest on PC using the same data before any further corrections.

Local verification: Node 24.24.0; `npm test` 17/17 passed, including
the bounded log, PCM stats, monitor lifecycle and mock-DOM/audio UI
integration tests (including cancellation of a pending resume).
`node --check src/app.js` passed. No actual audio output or browser
playback was verified in this environment. User/Codex PC validation pending.

## 2026-12-27 — 8-track PC diagnostic log and engine instrumentation

Reference: `1b6ba080e95391591cb2b2b8646264168d16d255`. The maintainer provided a PC log:
eight 60-second mono WAV tracks at 48 kHz, 2,880,000 frames each, decoded
successfully (87.9 MiB PCM, 43.95 MiB encoded, 0.5 s load/decode). Each
first-second PCM peak was 0.48830 and RMS 0.00223. AudioContext was running;
eight sources were scheduled at context time 0.711 s; the clock advanced
normally and all sources ended at about 61.112 s. Still no audible output.
The initial AudioParam.value was reported as 1.00000; effective target for
eight tracks at default 0.5 level is 0.06250, but an immediate main-thread
value read does not establish the rendered gain.

The existing fixture is a single-frame impulse per track per second, which
matches the reported peak and low RMS; inaudibility from sparse signal and
gain normalization is plausible but not yet proven. Maintainer approved
engine-level logs. New optional diagnostics log routing, gain targets,
source start/end and a parallel mono post-gain probe. The direct output
routing, scheduling, gain law, limits, and fixture data are not changed.
No real-device output measurement has yet been received.

Local verification (Node 24.24.0): `npm test` passed 20/20, including
three new engine diagnostic tests covering routing, shared scheduling, probe
statistics, disposal, and failure fallback. Syntax checks for app.js,
engine.js and engine-diagnostics.js passed. The browser executable is not
available locally; real analyser and acoustic output validation remain
pending on the PC.

## 2026-12-27 — audible fixture correction

The maintainer reports the 3-track M4A demonstration remains audible and
the 8-track impulse test is inaudible; direct playback of track-01.wav
outside Practice produces small clicks. Approved change: add an optional
audible test tone generator; preserve default impulse data exactly for
synchronization measurements. Tone fixtures retain the same file paths,
size, duration, sample rate, track count and peak source amplitude, but
use 200 ms tones with 10 ms fades in exclusive 250 ms slots. The 8-track
subset of a 16-track set has two expected silent seconds per four-second
cycle. No changes to playback code, gain policy, diagnostics or limits.
Device listening test remains pending.

Local verification: Node 24.24.0 (20/20 JS tests), Python 3.12.16
(4/4 generator tests via `python -m unittest discover -s tests -p 'test_*.py'`).
Both 16-track tone sets were generated and inspected: each 30-second WAV
has exactly 1,440,000 frames and each 60-second WAV exactly 2,880,000;
all are mono PCM16 at 48 kHz. Total sizes 43.95 and 87.89 MiB respectively.
Track 1 first-second measured peak 0.48828, RMS 0.14916 in both sets
(compared with original impulse RMS 0.00223). This is file analysis,
not a real-time audio or acoustic measurement. No browser/physical
listening test performed here. CI now also runs generator unit tests.

## 2026-12-27 — audible tone playback reports

Implementation reference: `9ceba59fd7b24d38897cea81dc47524c1fa3f58b` (tone generator correction).
The maintainer reports that the corrected test works on the Windows PC
and on the low-performance Nemone Android tablet. This confirms reported
audible functional playback following the fixture-only change and supports
the sparse-impulse audibility hypothesis. Exact checked-out SHA, profile
(8x60 and/or 16x30), control-by-control checks, full-run completion, updated
timings, probe output, CPU and peak process memory were not specified;
do not mark both profiles or all performance criteria as separately passed.

CI [run 52159979155](https://github.com/Vorms/OpenStageMix/actions/runs/52159979155)
for the tone change: unit job succeeded; browser integration job failed at
`python tests/run_browser.py`. Keep the distinction between reported
physical playback and automated browser test status.

### Proposed next gate (requires maintainer approval for implementation)

1. Confirm 8x60 and 16x30 separately on PC/tablet, independent controls,
   natural end and expected 16x60 WAV limit rejection on PC. Record timing,
   CPU and peak process memory where available. Preserve the current baseline.
2. The existing sequential tones exercise 16 scheduled sources but do not
   represent 16 simultaneously non-silent signals. Consider a separate
   overlapping synthetic fixture within the existing memory limits.
3. Plan a separate bounded-memory playback proof of concept for a 5-minute,
   16-track piece; do not simply increase the current guardrails. At 48 kHz
   mono Float32 this would be 878.9 MiB fully decoded. A proposed 5-second
   block is 14.65 MiB for all 16 tracks (29.30 MiB for two blocks; additional
   encoded data, decoder and browser overhead must be measured). Validate
   shared-clock continuity, prebuffering, underrun reporting and recovery.
   This is a proposal, not an approved implementation or measured result.

## 2026-12-27 — approved bounded-buffer experiment

The maintainer confirmed continuation after the successful tablet tests.
The response followed a question about both 8x60 and 16x30, but does not
provide individual timing, CPU or logs. Treat short playback as reported
functional success; retain the prior incomplete measurement qualifications.
Approval covers the separate block playback proof of concept. No changes to
reference player audio code, mixer policy or guardrails.

Initial scope: 16 tracks, 48 kHz mono PCM16, five-second blocks prepared
locally; two-block logical reservation, common scheduling clock, explicit
underrun/error and Stop cleanup. Real browser testing is separate from
the existing AAC/marker CI job. See README, architecture, requirements
and test plan for design and acceptance. Next: actual short and five-minute
playback on PC then Nemone; 10 minutes only after 5 minutes pass.

Local verification: Node 24.24.0, 26/26 JS tests; Python 3.12.16, 6/6
generator tests. Mock 60-block timeline (960 sources) verifies maximum
two reserved blocks, shared timestamps, completion, late-load failure,
cancellation and controls. Generated and inspected all 960 five-second
WAVs (439.49 MiB on disk), each mono PCM16 48 kHz with exactly 240000 frames.
Python tests verify waveform continuity across split boundaries.
Syntax checks passed for block UI and browser runner. Chromium is not
installed in this local environment; the new dedicated browser test and
physical-device playback have not been verified yet. Do not describe the
mock run as an actual five-minute audible test.

## 2026-12-27 — frequent audible transients in block test

Maintainer reports frequent "paf paf" sounds, much more often than the
five-second boundaries. Exact device, control settings, underrun count and
engine log not provided. Approved: Windows loopback capture and comparison
with theoretical mix, without changing audio playback code.

Local reference reconstruction from generated six-block/16-track fixture at
default 0.5/16 gain yields peak 0.06094074, RMS 0.00762733, crest factor 7.99,
maximum adjacent sample step 0.00484657. Envelope spectrum dominant
frequencies 37, 74, 111, 148, 185 Hz; the evenly spaced tone frequencies create
rapid constructive/destructive interference, a plausible cause of the subjective
sound independent of block transitions. This is theoretical file analysis,
not a recorded PC result. A synthetic gain/delay comparison and injected
sample jump at 2.0021 s were detected in local validation. Real WASAPI capture
must run on the user's PC; no physical capture performed in this environment.

Local preflight: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0; three optional
diagnostic tests passed, including short-capture rejection. Both diagnostic
scripts passed Python syntax checks. Windows capture script has not been
exercised against actual hardware. No application or engine source changed.

## 2026-12-27 — local Codex diagnostic handoff

The maintainer supplied a local Codex report: six blocks complete without
detected underruns; theoretical signal has strong 37 Hz beating; origin of
audible claquements remains undetermined because a loopback capture was not
obtained. No engine source modified; local Git checkout reported clean.
Exact SoundCard failure, endpoint and capture error were not supplied.
Next approved diagnostic: try an independent WASAPI capture implementation
(PyAudioWPatch/PortAudio, optional local venv), retain the same endpoint and
48 kHz stereo settings, then compare captured data against the existing
reference. Audacity is a GUI fallback. No Practice playback source changes.

Local regression: Node 24.24.0 JS tests 26/26; Python 3.12.16 standard tests
9/9 including three new fake-stream/device tests; syntax check passed for the
alternate capture script. No actual Windows endpoint capture was performed.

## 2026-12-27 — Practice and independent WASAPI playback comparison

Windows, commit 1457b58. Chrome 159.0.8154.108 completed 6/6 blocks with
zero reported underruns. For the control, a standalone PyAudioWPatch player
read the original Float32 reference WAV, duplicated mono to stereo and wrote
the full signal once with silent margins. No output underflow was reported.
The default output and Windows volume (96%) stayed fixed during this control.
The earlier capture lacks an endpoint ID and volume record, so historical
identity cannot be verified. Excluded exploratory VLC and Windows player
runs with short tails and a discontinuous callback playback run.

Both 40 s stereo 48 kHz Float32 captures used the diagnostic venv and
`python tools/capture_loopback_portaudio.py --confirm-synthetic-only --output <wav>`
followed by `python tools/analyze_block_capture.py --capture <wav> --output-dir <run>`.
Separate local WAV and JSON files are retained outside the repository.
Offsets were 0.352896 s (Practice) and 2.393896 s (direct). Left channel,
30 s aligned windows, original linear levels, residual after gain and DC fit:

| Signal | Peak | RMS | Correlation to reference | Gain | Residual RMS | Top frequencies (Hz) |
|---|---:|---:|---:|---:|---:|---|
| Reference | 0.060941 | 0.007627 | 1 | 1 | 0 | 478, 885, 737, 774, 700 |
| Practice | 0.131820 | 0.020388 | 0.780890 | 2.087331 | 0.012736 | 404, 367, 441, 478, 330 |
| Direct | 0.129797 | 0.020448 | 0.780519 | 2.092486 | 0.012783 | 404, 367, 441, 478, 330 |

Direct versus Practice, L/R correlations 0.997156/0.997156, fitted gains
1.000094/1.000090 and RMS residuals 0.00154109/0.00154112. No extra sample lag.
The largest pairwise residual steps occurred near playback edges. At 5, 10,
15, 20 and 25 s the left pairwise residual RMS in centered 20 ms windows
was 0.00002524, 0.00002271, 0.00002835, 0.00003975 and 0.00003618.
Both reference comparisons show recurring steps near 6.8934 s and every
7 s thereafter, matching the signal cycle. All three envelopes peak at
37 Hz. No distinctive five-second seam artifact was evident. Shared output
processing is plausible. Loopback cannot identify the exact processing stage
or establish audible clicks at the speakers. Next check would be a controlled
endpoint processing comparison with maintainer approval.

## 2026-12-27 — smooth endurance fixture, engine frozen

After the comparative WASAPI report (0.997156 correlation, no distinctive
five-second seam residual), the maintainer approved continuing endurance
validation without changing the playback engine. The original beating
generator mode remains default/reproducible for the archived captures;
the new explicit smooth mode produces 16 constant-amplitude harmonic
signals (225–1350 Hz), deterministic distributed phases, same per-track
4000 PCM16 peak limit, exact same five-second block layout and continuous
waveform. This is a diagnostic signal, not a musical piece.

Local verification, Node 24.24.0: 26/26 JS tests; Python 3.12.16: 11/11
tests, including new smooth waveform continuity and crest-factor tests.
Generated and inspected all 960 five-second smooth WAVs for 300 seconds,
mono PCM16/48 kHz, 240000 frames each. Seven-second theoretical
default-gain summed waveform: beating peak 0.06094074, RMS 0.00750439,
crest 8.12068; smooth peak 0.02003670, RMS 0.01078968, crest 1.85702.
The 37 Hz envelope component is negligible in the ideal smooth reference.
This is file analysis only, not a physical listening or real-time result.
Next: listen to new reference, run 30 seconds then 300 seconds on PC and
Nemone, record underruns and peak logical PCM reservation; capture any
unexpected issues. No changes to engine, mixer or loader.

## 2026-12-27 — intermittent Nemone block deadline failures

Source: two maintainer-supplied 30-second device logs, 16 tracks, six planned
blocks. Base implementation reference: `13779bb30793e15cb9fbfd0fcba1f4b882355d7b`
(branch head at preparation; actual tablet checkout and fixture type/OS/browser
version not independently verified). First run reported five blocks completed,
one underrun (block 6 not ready); completed load times 1.76, 1.71, 1.74,
2.61, 1.66 s. Second run: 6.39, 4.91, 4.42, 3.57, 4.97 s; block 5 missed
the scheduling deadline. The reported times combine HTTP acquisition and
decoding. Peak logical PCM reservation 29.30 MiB. Five completed loads average
1.896 versus 4.852 s; actual bottleneck not established. Audible quality and
full-run acceptance remain pending. No private mail content or addresses
are published.

Maintainer approved timing diagnostics, not a transport or buffering change.
The block loader optionally measures response-header wait, body-read,
decode promise duration, block totals and application payload rates. A pending
phase is reported immediately on abort; a load exception preserves the original
failure. Deadline error messages report audio-clock lead. Sequential requests,
48 kHz mono PCM16 grid, gain law, two-block cap and 50 ms threshold are unchanged.
Log overhead and main-thread scheduling may influence measured durations;
the figures are not isolated CPU or radio measurements.

Local verification (Node 24.24.0, Python 3.12.16): baseline JS 26/26 and
Python 11/11; after instrumentation `npm test` 32/32, Python
`python -m unittest discover -s tests -p 'test_*.py'` 11/11. Node syntax
checks passed on the new/modified modules. Mock-clock unit tests verify
timing, payload rates, abort and error reporting, unchanged deadline policy
and logger failure isolation. A localhost HTTP test with generated smooth
WAVs retrieved all 16 files (7,680,704 bytes), validated headers and used
a mock decoder; this is not a physical-device throughput measurement.
Generated 30-second fixtures locally; the dedicated Playwright browser
test was attempted but the Chromium executable is missing in this environment.
No actual browser decode or physical audio validated here.

Next: pull the diagnostic commit locally and run the same 30-second fixture
three times each on Windows and Nemone, retaining the diagnostic logs.
Compare fetch/body and decode proportions, deadline lead and the in-flight
phase on failure; review before any buffer or network-policy change.

## 2026-12-27 — successful PC and Nemone retest; Practice version

The maintainer reports that the latest test was conclusive on both Windows
PC and Nemone Android tablet and the final log indicated all blocks ended.
This is a user-reported natural completion following the diagnostic
revision `9a950114c5ef8de8e62835ea73419c7c8a5d4be5`; the requested test
was 30 seconds, but complete logs, exact checkout, fixture type, underrun
counter, device/browser versions, repetitions, CPU and process memory
were not supplied. Do not infer five- or ten-minute endurance acceptance
or a resolved cause of the earlier intermittent underruns.

CI for the diagnostic revision:
[run 52181635505](https://github.com/Vorms/OpenStageMix/actions/runs/52181635505).
Unit and dedicated block-browser jobs succeeded; the separate reference
browser job failed at run_browser.py. Universal AAC/M4A compatibility
remains unvalidated.

The maintainer approved displaying the application version. The next
prototype revision is v0.0.2 (patch increment from package metadata v0.0.1).
Both player pages display the same label and log it on new load/play
requests. A version consistency test and UI/log assertions enforce this
convention; the dedicated browser runner checks the block page too.
No changes to audio engine, loader, format, scheduling, fixtures, gain or
memory limits.

Local verification: Node 24.24.0, Python 3.12.16; before changes 32/32 JS
tests, after changes 33/33 JS and 11/11 Python tests. UI module syntax and
browser-runner compilation checks passed. Generated six smooth fixture
blocks and attempted the dedicated browser runner, but Playwright Chromium
is not installed here. Remote CI and confirmation of the visible version
on both physical devices remain pending. Maintain the validated baseline.

## 2026-12-27 — variable throughput on tablet; approved AAC experiment

Maintainer reports v0.0.2 functional Windows regression passed (three
30-second runs, Chromium including missing-file test, version and log
behavior); listening still pending. Two further Nemone logs in the same
conditions both failed at block 3: first completed 8/16 tracks (abort on
track 9 body, 5162.5 ms block elapsed), second 11/16 (abort on track 12
body, 5041.1 ms). Five reported track timings per run average fetch
521.8/360.0 ms and decode 20.6/18.6 ms, effective payload rate
7.36/10.67 Mbit/s respectively, below the 12.29 Mbit/s WAV requirement.
These are partial logs and application-level HTTP acquisition timings,
not direct radio or decoder CPU measurements. Exact Wi-Fi details and
fixture mode not confirmed. No private mail, audio or addresses published.

Maintainer approved comparing AAC-LC 128 kbit/s with the same WAV blocks;
Practice v0.0.3 adds an experimental selector with WAV default and a
per-run decoded alignment probe. The generated files append 640 explicit
zeros for AAC frame alignment; only that tail is removed after checking the
probe and exact decoded length. The mixer, schedule and logical PCM
reservation are unchanged, and WAV's original file/decoded validation
remains. Generic music imports, seamless AAC joins, and performance claims
are outside this evidence.

Local validation: Node 24.24.0, `npm test` 38/38; Python 3.12.16,
`python -m unittest discover -s tests -p 'test_*.py'` 14/14.
Generated six smooth WAV blocks then 96 M4A files with
`python tools/generate_m4a_blocks.py --seconds 30`. All 96 FFmpeg-decoded
buffers contained 240640 frames; ffprobe verified mono AAC at 48 kHz/time
base 1/48000 and 240640-sample duration. M4A total 7,757,520 bytes for
30 s (2.069 Mbit/s, excluding probe) versus WAV 46,084,224 bytes
(12.29 Mbit/s), a 5.94x size reduction for these fixtures. The JS probe
validator run on FFmpeg-decoded probe samples measured +0.349 and -0.189
frames; this is not a Web Audio browser result. Syntax checks passed.
Attempted the M4A browser test but Playwright Chromium is unavailable here.
Dedicated real-browser/physical comparisons of v0.0.3 remain pending.

Next: generate M4A from the existing WAV set on the Windows PC without
replacing the WAV data, run installed Chrome AAC test, and repeat on Nemone
under comparable conditions. Confirm probe, full playback, audible seams,
and timings before any wider change or longer test.

## 2026-12-27 — approved offline music preprocessor (v0.0.4)

Maintainer approved the preprocessor on the same proof-of-concept branch,
separate from the audio engine. Baseline: v0.0.3,
`8717d621263ec6559da29154f78866268abef327`. The approved scope is
local import of 1–16 already-aligned stems, common 48 kHz mono PCM16 grid,
explicit stereo averaging/selected duration, five-second WAV and optional
AAC blocks, silent slots to keep the current 16-track UI, and a private
JSON manifest. No changes to either player engine, loader, schedule,
guardrails, gain or UI controls; version metadata incremented together
as required. No Nextcloud integration, tempo or score processing, catalog,
archive download/extraction or source separation. The UI still displays
numbered tracks; operator uses the manifest and activates the private
bundle at the existing fixture paths, without overwriting baseline data.
Exact equal decoded lengths are required; no automatic alignment.

Local validation (Node 24.24.0, Python 3.12.16, FFmpeg/ffprobe 7.1.6):
baseline JS 38/38 and Python 14/14 passed; final `npm test` 38/38 and
`python -m unittest discover -s tests -p 'test_*.py'` 21/21, including
real FFmpeg conversion of WAV, FLAC, MP3 and M4A, resampling, stereo
downmix, exact WAV join with crop/pad, error cleanup and AAC files.
`python -m compileall -q tools/preprocess_song.py tools/preprocessor tests/test_preprocessor.py`
and `node --check src/version.js` succeeded. CLI smoke using two locally
generated one-second non-musical WAV inputs, `--seconds 30`, generated
96 WAV files, 96 AAC files and one probe, with 14 silent track slots;
WAV 46,084,224 bytes and AAC 297,819 bytes including the probe
(not representative music bandwidth due to extensive silence). Every one
of the 97 AAC files checked by ffprobe and FFmpeg had mono 48 kHz,
time base 1/48000, duration 240640 frames and exact decoded frame count.
No browser executable available (Playwright Chromium missing; system
Chromium launcher has no executable); browser playback not tested.
No real music was retrieved, imported, committed or measured.

Next: preserve v0.0.3 baseline fixtures and complete prior AAC device
tests. Download/extract the authorized multitracks on the Windows PC,
select aligned stems only, run the README CLI for 30 seconds, review
the manifest, activate both formats locally, test WAV then AAC on PC and
Nemone. Record logs and subjective continuity/controls without private
source names. A full song is a separate acceptance gate. Do not merge
the draft PR before device validation.

## 2026-12-28 — PC audio correct; Nemone clicks; approved diagnostics v0.0.5

Baseline `9ccda4ceef6c5577fab68d53e77c7318c6fb5afb` (v0.0.4).
Maintainer reports PC audio correct but level changes difficult to discern,
Nemone produces only clicks with both WAV and AAC. AAC tablet log: six
blocks completed, zero scheduler underruns, peak reservation 29.30 MiB,
probe offsets -0.11/+0.08 frames, mean fetch 802.35 ms, decode 587.03 ms,
total acquisition diagnostic 1485.13 ms across six blocks. All six encoded
block sizes and individual track sizes repeat exactly; verify SHA-256 of
served data versus imported bundle rather than infer equality from size.
Audio origin/actual fixture identity not confirmed. No private email,
files or network addresses committed. Zero scheduler underruns does not
prove glitch-free hardware audio.

Maintainer approved local report submission and optional audio observations.
Block UI v0.0.5 uses existing engine analyser, adds full PCM statistics,
context and completed control/gain logs, and bounded per-run report archive.
No edits to the playback engines, loaders, preprocessor or fixture data;
diagnostics add observation overhead and are switchable. Python server
stores explicit submissions outside web root/repo and returns receipts.
Trusted LAN only; not an authenticated deployment.

Local verification: Node 24.24.0 and Python 3.12.16. Baseline npm test
38/38 and Python unittest 21/21. Final npm test 45/45 and
`python -m unittest discover -s tests -p 'test_*.py'` 24/24.
Includes mock UI upload gating/retry, diagnostic levels/gains/tap lifecycle,
and actual localhost HTTP integration with validation, storage and quota.
Node syntax and Python compilation checks succeeded. Playwright Chromium
executable missing here; no browser output or physical listening verified.
Next: start the diagnostic server on PC, repeat both formats on Nemone,
send report after each run, compare against PC and repeat with diagnostic
measurement disabled if needed. Confirm file hashes locally first.

## 2026-12-28 — WAV listening success and approved track names (v0.0.6)

Maintainer reports the v0.0.5 WAV test worked perfectly on Nemone and
both WAV/AAC reports were sent to the PC server. Actual report contents
and AAC listening result are not available in this environment; no
resolution of the earlier clicks is claimed. Preserve the reports.
Baseline `259603c0df4d16882d455eb084dfd3225da31edc`.
Maintainer approved exact source-provided names, no inferred instruments.
New schema 2 manifest preserves basename/stem/slot, copies it with each
generated format, marks silent slots with null source, and leaves the
audio data as before. Block UI reads the selected format metadata before
Play, validates and displays exact labels; schema 1 imports supported
without invented filenames. Fallback to numbered controls for missing
or invalid metadata; silent slots remain visible. No source names in
report text. No changes to engine, loader, diagnostic server or gain law.
Legacy attachment requires verifying file sets and SHA-256 before copying
the unchanged root manifest; no re-encoding necessary for display.

Local validation: Node 24.24.0, Python 3.12.16. Baseline 45/45 JS and
24/24 Python; final 48/48 JS and 24/24 Python including FFmpeg integration,
exact filename/case/accents and identical per-format manifests. Mock UI
verifies literal label and report privacy; syntax checks passed.
Real browser/device label validation and analysis of the two local
reports remain pending. Keep draft PR open; no further development
without approval.

## 2026-12-28 — approved full-song playback and pause (v0.0.7)

Baseline: 9b82e21ba73469523151405ec36c2be967985094 (v0.0.6);
maintainer reports correct track labels and successful tablet operation.
Scope: simplified mixer, full prepared song, pause/resume. No changes to
audio scheduling, WAV/AAC loaders, gain law or two-block memory ceiling.
Full-song preparation rejects >600 seconds, preserves decoded source frames
and uses existing grid metadata; excerpt remains explicitly identified.
AudioContext suspension preserves the timeline and all mix settings.
Diagnostic display defaults closed; explicit private report upload retained.
The report server accepts arbitrary valid five-second grid durations.

Local evidence (Node 24.24.0, Python 3.12.16, FFmpeg 7.1.6):
baseline npm test 48/48 and Python unittest 24/24; final npm test 51/51,
python -m unittest discover -s tests -p 'test_*.py' 27/27. Includes arbitrary
duration validation, full-source PCM and tail verification, pause across
block boundary, failed transition, and hidden log/archive integration.
JS and Python syntax checks passed. Browser test updated to check pause
and frozen progress; local Playwright launch blocked (Chromium wrapper
exists but executable /usr/lib/chromium/chromium missing). CI browser
and physical PC/Nemone playback are pending, WAV and M4A not interchangeable.
No private audio or reports in the revision. Keep v0.0.6 fixtures for
regression and use WAV first on the tablet.

## 2026-12-28 — approved autonomous startup and reports (v0.0.8)

Baseline 0b7e0b0cd13682d317a46aa10eb64d4f2c1b5768 (v0.0.7).
Maintainer reports WAV PC full-song success, Nemone WAV underruns (4.28 s
average preparation; 407 ms instrumentation), and promising AAC listening.
No complete AAC report is available in this session; validation remains open.

Approved v0.0.8: automatic format at first real block, fixed initial
capacity 2–4, no format/duration selector in normal musician UI, PCM probes
off by default, automatic local reports with bounded queue, server-observed
IP and pseudonyms. Only matching per-format manifest copies may be paired;
engineering-only test URLs preserve original two-block baseline. No
mid-song adaptation, authentication, score display or administrator UI.
Automatic uploads are best effort, not a delivery guarantee; private LAN only.

Local evidence: Node 24.24.0, Python 3.12.16, FFmpeg 7.1.6.
Baseline npm test 51/51; Python unittest 27/27. Final npm test 60/60;
python -m unittest discover -s tests -p 'test_*.py' 28/28.
JS/Python syntax checks pass; unit tests cover format selection and
fallback, mismatch, timing thresholds, adaptive capacity across a run,
automatic reports/retry, server IP/idempotence and prior pause regressions.
Local Playwright Chromium launch fails because /usr/lib/chromium/chromium
is absent (wrapper exists). CI browser results and PC/Nemone physical
playback remain pending. Keep the previous fixture bundle and do not merge
this draft until reviewed. Next gate: prove score display separately.
No user audio, addresses or actual diagnostic reports are committed.

## 2026-12-28 — approved local log analyzer (tooling-only)

Baseline 2a378e96cb9833ca02ce6ad1c18a1c12d02f9d66, client v0.0.8.
Maintainer's local Codex report identifies two AAC runs with two-block
capacity: underrun at block 35 (10/16 tracks acquired) and block 6
(2/16 acquired). HTTP acquisition varied sharply while the observed
individual decodes remained near 30–40 ms. A three-block test preloaded
successfully but has no final report (PC battery interruption). No
causal distinction between Wi-Fi, browser and HTTP server is established.
No raw report files are available in this agent's environment.

Added read-only tools/analyze_logs.py; AGENTS.md mandates analyzer-first
Codex workflow, latest distinct sessions and compact anomaly evidence
rather than raw log reading. No client/engine/loader/server changes,
no version increment for browser v0.0.8. No private log contents in Git.
Baseline 60/60 JS and 28/28 Python; six new analyzer tests pass, total
34/34 Python (Node 24.24.0, Python 3.12.16; standard library only).
Local CLI tests use synthetic reports, not the real tablet reports.
No browser test required for this offline-only utility; playback
validation remains pending.

Next recommended experiment: compare controlled HTTP acquisition
concurrency 1/2/4/8 with bounded decoded PCM, then evaluate transport
bundle and separate encoded/decoded buffers. No engine change yet.

## 2026-12-28 — approved controlled HTTP experiment (v0.0.9)

Baseline 098d61b848a6d557fbe6be379b3c89a1401ba480 (client v0.0.8 plus
offline analyzer). Local Codex analysis: 21 reports, 15 distinct sessions.
Two AAC/two-block failures at blocks 6 and 35; 544 observed track fetches
in longer run, median 44.6 ms, P95 112.5 ms, P99 241.5 ms, max 2251 ms;
decode median 34.2 ms and max 39.9 ms. Three-block startup incomplete
following PC battery interruption, not an audio failure. No actual
private report files in this environment.

Approved experiment: test-only URL overrides 2/3/4 PCM blocks and
1/2/4/8 HTTP concurrency; default normal client still automatic format/
initial capacity, serial reference. Batch fetches settle before single
sequential decoder; no mid-song resizing, bundling or recovery. Progress
visible during metadata and startup; actual prebuffer progress after target
known, then playback progress. Report/analyzer distinguish per-track summed
HTTP service and wall-clock time, and record logical encoded batch payload.

Local Node 24.24.0, Python 3.12.16. Baseline 60/60 JS, 34/34 Python.
Final npm test 69/69, python -m unittest discover -s tests -p 'test_*.py'
35/35; focused analyzer 7/7 after final minor output changes. Syntax
checks pass. Mock tests cover all concurrency settings, order, one decoder,
bounded payload, sibling abort, cancellation, progress and AAC grid.
Existing local Chromium binary absent; browser runner updated with
--buffer/--parallel, but real browser and PC/Nemone listening still pending.
CI results pending. No actual improvement claimed from mock tests.
Keep draft PR open and use analyzer-first workflow; no private reports
or audio committed. Next gate: controlled ten-minute physical trials.

## 2026-12-28/29 — physical v0.0.9 matrix complete; v0.0.10 approved

All six AAC configurations completed at least one full 600-second run on
low-performance Nemone Android/ARM (Chrome 159) and unstable Mexico Wi-Fi.
D1 failed at 114.78 s after a 9.69 s HTTP body stall; D2 succeeded. E had
1102 ms mean engine renewal and 8.014 s minimum observed lead; B had
11.659 s minimum lead; reference only 1.291 s. These observations are
not reliability guarantees; raw logs remain private, no browser heap,
CPU or acoustic instrumentation data. Full results, limitations, and
approved three-increment development plan: [v0.0.9 physical validation
and v0.0.10 plan](docs/V009_VALIDATION_V010_PLAN.md).
Documentation-only checkpoint; no client changes, version stays 0.0.9.


## 2026-12-28/29 — v0.0.10 first increment: navigation

Approved first development lot: interactive playback position, sample-grid
seek and bounded reconstruction, preserved mixer and pause state, latest
seek wins, Stop cancels. Existing automatic format and initial capacity,
HTTP parallel settings, PCM cap and loader checks remain unchanged. No
cache reuse in this increment. Distinct fully completed blocks and seek
count prevent interpreting navigation as uninterrupted playback; elapsed is
position rather than maximum position. Analyzer flags navigation and remains
backward compatible. Future resilience, adaptive policy and durable numeric
telemetry are not implemented yet.

Verification from pinned v0.0.9 source (Node 24.24.0, Python 3.12.16):
baseline 69/69 JS, 35/35 Python; updated 73/73 JS and 36/36 Python.
JavaScript syntax and Python compilation checks passed. Playwright
Chromium launch blocked by missing chromium_headless_shell executable;
updated browser test not executed here. Physical PC/Nemone tests pending.
No private audio, logs, IDs or host addresses committed. Draft PR remains
unmerged. Next: local Codex verifies the browser runner and maintainer
validates navigation plus uninterrupted full-song regression, then proceed
with the network resilience lot.

## 2026-12-29 — navigation validated by maintainer; resilience lot v0.0.11

Maintainer reports v0.0.10 navigation works perfectly on Windows PC and
Nemone Android tablet. No raw navigation reports or detailed quantitative
physical measurements available here; subjective success recorded without
claiming every edge case/continuous endurance separately verified.

Second approved lot: bounded native Fetch headers/body timeout (3 s),
one transient HTTP retry (200 ms backoff), two automatic segment recovery
attempts per session (0.5 s then 5 s); sample-grid safe restart position
capped at the next unscheduled block. Reuse seek pipeline; retain pause and
mix, fixed startup format/capacity/parallel policy, memory bounds. Permanent
HTTP/codec/grid failures are terminal. Stop/seek supersede recovery. Reports
count retries and successful recovery independent of truncated text.
Version advanced in both version.js and package.json per AGENTS.md, so
v0.0.11 is resilience, not score display yet.

Local pinned source: Node 24.24.0, Python 3.12.16. Updated npm test 81/81,
python -m unittest discover -s tests -p 'test_*.py' 37/37. JavaScript syntax
and Python compilation passed. Playwright launch blocked by missing
chromium_headless_shell executable; expanded real-browser runner not
executed here. PC Codex browser/fault injection and maintainer physical
validation pending. No private audio, IDs, addresses, or diagnostic
reports committed. Do not merge draft PR. Next: local validation and
then adaptive policy/whole-run timing statistics lot.

## 2026-12-29 — physical v0.0.11 recovery evidence and v0.0.12 rearm

Maintainer-supplied local Codex analyzer: actual Nemone AAC with buffer 2,
parallel 1, 29.30 MiB PCM. First real interruption at block 33 consumed
both automatic attempts; resumed at 155.227 s in about 9 s. After a seek
to 468.4 s, independent second interruption (block 96, track 10, 9/16
loaded) ended with HTTP headers network failure because both attempts
were already consumed. Three HTTP retries, two recovery attempts, one
success, zero underruns. No raw logs available here; first recovery
confirmed by report, second failure is consistent with global-budget
design. This was not 3 blocks / 8 parallel.

Maintainer approved targeted correction before adaptive policy: two
attempts per incident, rearm after three seconds of effective scheduled
audio clock, maximum six attempts in any rolling 60-second monotonic
window. Seek/rebuild does not itself grant attempts; HTTP retry restarts
stability, pause time cannot count. Cumulative counters preserved, backoff
per incident, no changes to PCM size, codec, parallelism or scheduling.
Updated analyzer and browser fault injection. Version 0.0.12.

Local tests Node 24.24.0, Python 3.12.16: 86/86 JS, 38/38 Python; JS
syntax and Python compile pass. Browser executable unavailable here
(previous Playwright launch failed); browser scenario not executed.
Physical repeat and PC browser validation pending. No private music or
logs committed. Adaptive buffer/concurrency and complete timing telemetry
remain a separate development lot. Draft PR remains unmerged.

## 2026-12-29 — v0.0.12 physical failure; v0.0.13 network wait

Local PC Codex reported 86/86 JS, 38/38 Python (Windows permissions error
on first attempt), 4/4 browser synchronization, two fault recoveries in
WAV/AAC, one rearm, 404 isolated verification succeeded after a blocked
AAC attempt. On Nemone the two real Wi-Fi trials failed at 20.223 s,
recoveries 0/2, zero underruns, abandonment 6.138/6.148 s after detection.
2/1 had 3 HTTP retries; 3/8 had 24. The latter still had about 9.8 s of
scheduled audio when the old recovery discarded it. Duration of actual
network loss not measured; maintainer reports Wi-Fi disabled only a few
seconds. Physical rearm unvalidated; do not conflate with PC simulation.

Approved v0.0.13: preserve scheduled audio; one lightweight same-origin
HEAD probe at a time every 2 s; 30 s wall-window across probe/reload/rebuild;
retry exact missing block on grid if timely, otherwise drain and rebuild
at exact scheduled boundary. Stop/seek cancels; permanent failures remain
terminal; two reconstruction attempts, 3 s rearm and rolling six/min cap
unchanged. Snapshot/audio clock clamp and network telemetry; no format,
capacity or concurrency policy changes. Local Node 24.24.0, Python
3.12.16, 92/92 JS, 39/39 Python; syntax/compile passes. Chromium unavailable
here (previous Playwright launch missing browser executable); updated
two 18-second outage browser runner unexecuted. Physical PC/tablet tests
pending. No private audio/logs committed. Draft PR remains unmerged.

## 2026-12-29 — v0.0.14 connectivity instrumentation

Physical v0.0.13 AAC test A (2/1) on low-performance Nemone and variable
Wi-Fi: first incident retained 4.755 s, drained at 55 s, probe success
at 20.08 s, rebuild 4.43 s, stable rearm. Second retained 4.774 s,
drained at 75 s, 15 unsuccessful checks, 30 s expiry with both
reconstruction attempts still available. Actual Wi-Fi/IP restoration
unknown. Approved: 60 s incident window, 3 s probe timeout; alternating
HEAD/GET with bounded client telemetry and private server receipts;
manual reconnect preserves position/mix and rolling limit. No scheduler,
format or buffer policy change. Node 24.24.0: 96/96 JS; Python 3.12.16:
41/41 tests. Chromium executable unavailable here; browser runner updated
but not executed. Windows/Chromium and physical tablet validation pending.
No private music or logs committed; draft PR remains unmerged.

## 2026-12-29 — v0.0.15 preloading and recovery deadline

v0.0.14 Test A on low-performance Nemone over variable Mexico Wi-Fi:
4/4 automatic physical recoveries; offline 12.44–46.65 s; after browser
online <=650 ms to find server. Test B AAC 3/8: first recovery worked;
second browser offline 57.52 s, probe reachable 58.161 s after engine
incident, block 9 loaded in 1.413 s, global 60 s deadline aborted block
10 during decode. User reported manual reconnect succeeded, exact
position not yet independently confirmed by available report.

Approved v0.0.15: 60 s discovery + one 15 s reconstruction window,
absolute 75 s; preload selected format and bounded target before Play,
green ready indicator, no autoplay and no changes to format or dynamic
capacity policy. Preserve paused audio and report timeout classes.
User also approved per-track left/right routing; scheduled separately
after validating this transport/recovery change (centre unchanged).
Local Node 24.24.0: 101/101 JS; Python 3.12.16: 42/42 tests;
syntax/compile checks pass. Playwright Chromium executable unavailable
here; updated browser runner and physical PC/Nemone tests pending.
No private music/logs committed; draft PR remains unmerged.

## 2026-12-29 — v0.0.15 physical results; v0.0.16 track routing

Nemone, variable Mexico Wi-Fi, AAC v0.0.15:
Test A 2/1: preparation 2.644 s, 29.30 MiB logical PCM, automatic
recoveries 2/2, offline 10.87/37.44 s, rearm 2, no underrun, manual stop.
Test B 3/8: preparation 3.118 s, 43.95 MiB logical PCM, network offline
14.274 s, server detected 320 ms after browser online, reconstruction
3.007 s, stopped at 80 s and resumed exactly there, recovery/rearm 1/1,
zero underrun, manual stop. Reported mean renewal 1.624 vs 1.080 s;
limited observations under variable conditions, not causal comparison.
3/8 is engineering reference; default policy unchanged. Seamless short
outage, late 55–60 s discovery, ten-minute uninterrupted v0.0.15
acceptance pending. User reported potential initial silence, not proven.

Approved v0.0.16: Left/Centre/Right per mono track after existing volume,
mute, solo; unity centre; persistent output graph through same-run
transport transitions; disabled controls on detected mono output.
No modification of network deadlines, loading, PCM or scheduling.
Node 24.24.0: 103/103 JS; Python 3.12.16: 43/43 tests. JS/Python
syntax checks pass. Offline Web Audio and physical speaker channel
verification prepared but not run here (Chromium binary missing).
No private recordings/logs committed. Draft PR remains unmerged.

## 2026-12-29 — v0.0.16 physical reports; v0.0.17 adaptive policy

Nemone, variable Mexico Wi-Fi: v0.0.16 AAC A 2/1, prebuffer 3.378 s,
29.30 MiB, 5 min 35 s observed, recoveries 2/2 (9.01/46.52 s browser
offline), no underrun, manual stop. Four track route assignments retained
after recovery and pause. B 3/8, prebuffer 4.001 s, 43.95 MiB, 2 min 07 s
observed position, incident 54.64 s, recovery 1/1, no underrun/expiry,
manual stop; all routes centred. User reports PC has only mono output,
no headphones. Physical channel isolation not validated. Offline
stereo test remains independent; no claim that hardware is stereo.

Approved v0.0.17: adaptive 2–4 blocks, one-step growth on slow load/low
lead or network incident, conservative reduction after >=12 good
observations and >=60 audio seconds. No scheduled source eviction;
fixed engineering parameters preserved. Dynamic engineering URL
buffer=auto&parallel=8, normal mode retains parallel=1.
Node 24.24.0: 107/107 JS; Python 3.12.16: 44/44 tests. Syntax checks pass.
Chromium executable unavailable here; browser tests and physical
validation pending. No private recordings/logs committed; draft PR
remains unmerged.

## 2026-12-29 — v0.0.17 physical evidence; v0.0.18 consolidation

Source revision adb687c: low-performance Nemone tablet, variable Mexico Wi-Fi,
AAC, 16 tracks, 48 kHz, adaptive 2–4, parallel=8, PCM probes disabled.
Two manual-stop sessions reached 294.234 and 213.951 s. Preload 2.578 and
2.775 s; mean renewal 1.256 and 1.028 s. Observed adaptation 2->3->2
and 2->3->4; maximum logical PCM 43.95/58.59 MiB. Three of three network
incidents recovered and rearmed automatically, no reported underruns or
expiry; all three exhausted audio reserve before recovery, so uninterrupted
sound is not established. Second session offline 44.675/42.493 s; resume
positions 175/210 s match exhaustion; reserve increased 4.777->9.785 s.
Route assignments retained; physical channel isolation not yet verified.
Actual browser memory remains unmeasured. Physical 4->3 shrink, complete
adaptive 600 s run, fixed 3/8 comparison, late and seamless recovery pending.

Approved v0.0.18: hide diagnostics on the musician block page, keep automatic
report collection, queue/retry and explicit engineering debug=1 access.
Legacy Phase 0 local-file diagnostic page unchanged. No audio policy or
musical-file changes. Extend adaptive mock-clock regression to 120 blocks
and check final release; UI report delivery/retry tested with panel hidden
and shown. Node 24.24.0: 109/109 tests; Python 3.12.16: 44/44 tests;
JS/Python syntax checks passed. Chromium binary unavailable in this local
execution environment; Windows Chromium and physical validation pending.
No private recordings/logs/host data committed. Draft PR stays unmerged.

## 2026-12-29 — v0.0.18 physical consolidation results

Source revision 6d3f767d; maintainer-supplied compact analyzer report.
Low-performance physical Nemone, variable Mexico Wi-Fi, AAC, 16 tracks,
5 s blocks, parallel=8. Three complete 600 s / 120-block runs, no
reported underruns (360/360 blocks). A adaptive: 2 blocks throughout,
1.989 s preload, 29.30 MiB logical PCM, min lead 2.785 s. B fixed 3:
2.862 s preload, 43.95 MiB, min lead 8.027 s. Mean renewal times 1.126
and 1.124 s; mean HTTP 535 and 534 ms on retained observations.
C adaptive: 2->3->4->3->2, 58.59 MiB peak, 2.067 s preload, 1.010 s
mean renewal. One physical browser offline interval of 264.16 s,
initial 60 s discovery expired, manual reconnect succeeded, complete
playback thereafter. Two engine incidents refer to that same outage,
not two independent physical losses. No claim of continuous sound
through the outage. All 12 automatic reports (start, two checkpoints,
final per run) received with panel hidden. 81 renewal observations per
run retained; logs dropped 810/809/905 detailed entries respectively.
Total browser memory and physical stereo isolation unmeasured; short
seamless loss still to verify physically.

Adaptive 2–4 / parallel 8 AAC is the validated engineering candidate,
not a universal guarantee. Maintainer-approved transition to score
display; freeze the audio engine and its policy, use existing
engineering overrides for comparable trials. Existing default format
and parallelism policy not changed.

## 2026-12-29 — v0.0.19 independent score display

Maintainer approved transition to score phase. Added independent opt-in
score viewer, two-page CC0 Old 100th demonstration PDF (1551 edition as
identified in examples/README.md) and 144 DPI raster pages, manual page
navigation, bounded zoom and page retry. No score/audio association or
timing map; no changes to engine, buffer, loaders, transport, report
schema, server or private musical files. Source engraving reproducible
with optional offline ReportLab/Poppler/Noto Music; player requires no
new runtime dependency. Inspected both rasterized PDF pages visually.

Node 24.24.0: 113/113 JS; Python 3.12.16: 44/44 tests; JS/Python syntax
checks passed. Chromium executable unavailable here. Browser runner now
checks score navigation while playing; Windows and physical Nemone
validation pending. Draft PR remains unmerged.

## 2026-12-29 — v0.0.19 physical score display evidence

Revision 7eccf86: low-performance Nemone over variable Wi-Fi in Mexico;
AAC adaptive 2/8, 600/600 s, 120/120 blocks, zero underruns/network
incidents. 1.744 s preload, 29.30 MiB logical PCM throughout.
HTTP mean/P95 418/537 ms; renewal mean/P95/max 996/1070/1850 ms.
No observed audio regression relative to v0.0.18; network differences
preclude causal claims. 81 retained renewal observations, 807 dropped
text entries. User reports seeing the score; individual score actions
and physical visual/audio timing were not instrumented in v0.0.19.
Total browser memory and CPU still unmeasured.

## v0.0.20 — synchronized public-domain demonstration

Approved: isolated Old 100th demo, note-level timing (the score is
unbarred), two-page highlighting, automatic page turn and manually
disable follow. Score map generated from existing note durations at
48 kHz and engraving coordinates. Observe the engine's existing elapsed
snapshot only, via its existing UI refresh cadence (250 ms); no separate
clock, no engine/loaders/recovery/policy changes. Separate local fixture
directory, validates duration/labels before associating; no fallback to
private fixture paths. Bounded structured score interaction evidence in
existing reports; analyzer allowlists fields and retains cumulative counts.

Local fixture preparation succeeded: 48 s source, 50 s grid, three
source tracks and 13 silent slots, ten blocks, 160 WAV and 160 M4A
files plus AAC probe. Both manifests validated; all WAV grids checked.
Generated audio files are NOT published. Node 24.24.0: 117/117 tests.
Python 3.12.16: 46/46 tests. Syntax checks passed. Playwright Chromium
binary unavailable here; actual browser follow/alignment and physical
audio validation pending. No private musical files touched.

## v0.0.21 — Score-first tabbed interface

Maintainer reports v0.0.20 works very well (qualitative feedback; no
detailed device timing report supplied). Approved score-first tabs:
Partition default, Mixeur separate, shared transport/progress/status
header above both. No rebuild of controls or audio graph on tab changes.
Score calculates current cue while hidden, requests the selected page on
return to score, retains zoom and manual/follow settings. Initial score
page now loads on opening the player; one small raster HTTP resource
may overlap startup. Score display remains explicitly unassociated
with regular imported audio. Native fullscreen requested only on user
gesture; fallback expanded layout on browsers that refuse it. Sticky
header except very short (<381 px) landscape viewport to avoid hiding
the entire content. Scope: UI only, no audio scheduler or recovery changes.

Node 24.24.0: 121/121 tests. Python 3.12.16: 46/46 tests.
Both bundled Playwright Chromium and system Chromium executable absent
(system launcher present but underlying binary missing); browser and
physical tablet validation pending. No private content published.

## v0.0.22 — Zoom preference and note-level navigation

Maintainer reports v0.0.21 works very well (qualitative). Added compact
zoom 50/75/90% with existing 100–200% range and persistent browser-local
preference. Existing engraving unchanged; zoom out fits more of the
current page, not a denser engraving or simultaneous two-page view.
Mapped note touch uses image-relative coordinates and the existing
transport seek handler; only matching demo, while playing/paused and
not recovering/rebuilding. No new audio flows or clock. No autoplay
before Play. Score event allowlist includes requested seek target.
No private file or audio-engine changes.

Node 24.24.0: 124/124 tests. Python 3.12.16: 46/46 tests. Syntax checks
passed. Chromium executable unavailable locally; browser and physical
tests pending.

## v0.0.23 — Responsive notation and tempo

Maintainer requested full-width staffs, with more notes per staff when
zooming out and more visible rows where space permits. Measured width and
height now determine layout; the 720×300 example fits 16 notes at 100%,
all 32 at 75% and 50%. The demo's known 120 BPM is shown in red; unknown
tempo is not guessed. No engine changes. Original PDF and audio retained.
Unit checks cover responsive geometry, touch seeks, cue following,
storage, resize, and conditional tempo. Local SVG rendering checked
visually with Inkscape. Chromium and physical Nemone validation pending
on Windows (no Chromium binary in this environment).

Node v24.24.0: 128/128 tests. Python 3.12.16: 47/47 tests. Browser runner syntax checks passed.

## 2026-12-30 · v0.0.24 rehearsal preview (local, no promotion)

Baseline practice-baseline-v0.0.23 = fba274e606896b05505579cfc6362d6fbaaeb5fb.
Direct graph guard 97fb1bb, isolated kernel a8644d2, clock/bus 4025e6b,
opt-in UI 3d15296, Windows sampling 4e7e9de. Commands and scope in
[tempo experiment](docs/TEMPO_PITCH_PREVIEW.md). Existing media unchanged.

Windows Node 24.24.0, Python 3.11.9, Chromium 159.0.8154.113.
135/135 JS and 47/47 Python. A temporary archive rooted directly
under TEMP tripped the preprocessor output guard. Re-running with a
separate TMPDIR passed. A Windows HTTP rejection test intermittently
returned 10053 instead of the expected status, then passed on full
rerun. No relaxation of checks. Browser WAV and AAC 16-track markers
max 0.023 ms at 44100 and 0 ms at 48000, nine stereo cases per format.
Score runners passed including 75% zoom restoration and note seeks.
Both formats passed 18 s and late 57 s outages twice, manual reconnect
and missing file. Adaptive AAC recovery grew 2 to 3. Active 125%/+3
recovered at 10 s after 18 s interruption and rearmed in both formats.
Pause, seek to 43 s, drain and reset passed at 50%/+6 and 125%/-6.
Offline Chromium 16-source synthetic stereo, 440 Hz input, six settings
across a five-second boundary: 439.5–440 Hz at 50/125%, 311 Hz at
-6 and 622–622.5 Hz at +6, zero L/R mismatch, minimum 10 ms RMS
above 0.34, nominal delay 2560 frames (first nonzero sample 2561).
No acoustic latency claim. Node 60 s synthetic 1/2/16 stereo buses:
62/94/781 ms CPU and 68/136/1088 KiB typed arrays, single trial.

Windows real-time 600 source seconds, 16 tracks, auto buffer, parallel 8.
CPU is one logical core percent summed over browser processes, RSS is
sampled aggregate MiB including shared pages. First Windows series ran
concurrently with other tests. Second neutral series used a single
test browser, with the PC also serving Android. Timings include polling.

| Windows configuration | AAC wall s / CPU / RSS | WAV wall s / CPU / RSS |
|---|---|---|
| .23 first | 601.22 / 9.40 / 680 | 601.14 / 8.66 / 834 |
| .24 neutral first | 601.23 / 10.24 / 638 | 602.00 / 7.99 / 837 |
| .24 125% +3 first | 481.08 / 12.32 / 670 | 481.91 / 9.61 / 825 |
| .23 sequential | 602.38 / 9.00 / 674 | 602.12 / 8.95 / 830 |
| .24 neutral sequential | 602.69 / 9.47 / 676 | 602.98 / 8.95 / 835 |

Android 12 Mpad14 Chrome 159.0.8154.112, physical device via USB
reverse forwarding to loopback diagnostic servers. Playwright over CDP,
visible dedicated tab with screen wake lock, low volume. Same query and
duration as Windows. Sampled adb shell ps -A -o PID,NAME,RSS,TIME about
every 5 s, summing positive CPU time deltas of continuing Chrome PIDs
and all Chrome RSS. Other tabs and shared pages included. Data is coarse,
not private process memory or an isolated audio thread measurement.

| Android configuration | AAC wall s / CPU / RSS | WAV wall s / CPU / RSS |
|---|---|---|
| .23 | 605.59 / 72.82 / 2101 | 604.02 / 71.52 / 2255 |
| .24 neutral | 603.20 / 73.44 / 2152 | 602.44 / 72.87 / 2287 |
| .24 125% +3 | 480.70 / 86.33 / 2178 | 482.47 / 86.02 / 2274 |

analyze_logs.py --latest 20 --details 0 for each isolated report directory:
all 16 endurance runs final/ended, actual codec as requested, 120/120
blocks, zero underruns, 29.3 MiB peak reserved PCM. Unrelated short
checks, stopped preparations and partial checkpoints excluded. On physical
Android the same six offline synthetic renders matched Windows. A separate
75%/+2 demo displayed 90 BPM, and six sampled highlights matched the
musical position. A CDP touch on the device while paused sought to 2 s.

No claim of identical CPU, absolute output alignment or verified musical
quality. Active CPU includes increased decode throughput. Full tablet
runs used USB and screen wake lock. Remaining gates: real Wi-Fi with
trusted HTTPS, low-volume critical listening, recorded speaker/output
timing and percussion handling. Keep the LAN reference on v0.0.23.

## 2026-12-30 · v0.0.25 validation handoff

Executable fc6f27e70efdcc4337e123ce92fe6a38b5ffe4ce on the local
feature/practice-score-first-025 branch. See the [comparative report](docs/VALIDATION_025.md)
and [architecture review](docs/CONSOLIDATION_025.md). Unit suites 137 JS,
47 Python and three optional analytical tests passed. Windows and Android
USB each completed five full 16-track runs including all four post-fix
configurations. No underruns on these runs. One independent USB loss
required manual reconnect at 205 s. No change to scheduling or DSP.
Neutral reset and touch checks passed on the tablet. The presentation
fix disables Prepare again immediately when a report upload starts.
Next: measure long UI tasks, validate secure Wi-Fi including uploads,
test a physical phone, listen and capture output timing before promotion.

## 2026-12-30 - 0.0.26 local validation (#9)

Windows 11 10.0.26300, i7-12700H, Node 24.24.0, Python 3.11.9,
Chrome 159.0.8154.113, Playwright 1.66.1. Local test revision
8458f98e21fe51dc25035c34088e123da28c8f42, browser/profiler 8cbed29.
137 JS, 50 Python and 3 capture checks passed. Four matched muted
samples found only pre-Start long tasks, no reported underruns.
See [validation](docs/VALIDATION_026.md) for the regression matrix,
baseline retry and limits. The [origin experiment](docs/AUDIT_026.md)
is isolated. Trusted TLS and physical device checks remain pending.
No change to the .23 Wi-Fi reference or .25 playback behavior.

## 2026-12-30 - Practice 0.0.27 local A/B preview (#10)

Tested source 4c0211736a2482bad15c54e86982e7125cf7bcb6, branch
feature/practice-loop-027. Reference b978980 preserved and backed up.
Windows 11 10.0.26300, Node 24.24.0, Python 3.11.9, Chrome
159.0.8154.113. 142 JS, 50 Python, 3 capture checks. The final muted
regression matrix and A/B measurements are in [validation](docs/VALIDATION_027.md).
A/B rebuilds have a real gap (390-625 ms over 16 final boundaries).
Physical listening and touch review pending. Infrastructure unchanged.

## 0.0.28 - local quick loop trial

3c7a945ca274b569b7570506751d82ac54742e4e, Windows 11, Node 24.24.0,
Chrome 159. npm test passed 142 checks. Muted run_loop_browser.py,
run_score_first_browser.py and run_browser.py passed using the 0.0.27
local test procedure. Additional touch emulation at 960x600 confirmed
four taps, green toggle, ready state, retained marks and Clear. The tablet
loaded the demo over USB. Physical user assessment pending.

## 0.0.29 - visible selection

8fd22d4915ea5d9ba0695cf274ae2bfbbfdd5d6a on Windows 11, Node 24,
Chrome 159. On .28 a tap at 4 s recorded A without visible confirmation
and selection shifted the sheet 26 px at 960x600. On .29 touch emulation
showed A at 4 s, B at 5 s, zero shift, unchanged playback cursor, zoom
and Clear passed. npm test passed 142 checks. Muted run_loop_browser.py,
run_score_first_browser.py and run_browser.py passed. Physical review pending.

## 0.0.30 - Start at A

5595dda47f9a28cb1fe9398a39bffedcfd829179 on Windows 11, Node 24,
Python 3.11 and Chrome 159. Passed 143 JS and 50 + 3 Python checks.
Muted run_loop_browser.py, run_score_first_browser.py and run_browser.py
passed, including touch emulation and first offsets on 16 tracks.
analyze_logs.py scanned 28 reports across 19 runs, zero invalid reports.
These short checks include intentional stops. Android verification pending.

## 0.0.31 - Direct score gestures

590fb00a19f9a5ecfe2288936c2aeff0ecef4bc7, Windows 11, Chrome 159,
Node 24 and Python 3.11. Passed 143 JS and 53 Python checks.
Muted loop, score-first and browser suites passed with stopped selection
and preparation covered. Full score WAV/AAC checks passed during development
before the stopped-state addition. analyze_logs.py scanned 29 reports from
18 runs, none invalid. Physical Android and listening review pending.

## 0.0.32 - Automatic preparation after Stop

a6b7a1a Windows 11, Chrome 159. Passed 143 JS, 53 Python, muted loop, score-first and browser suites. analyze_logs.py found 34 valid reports. Mpad14 verified ready at 15 s with B at 29 s. The user confirmed successful operation on the physical tablet after the wireless debugging connection was restored. The selected 14 to 29 s loop was retained and Play was enabled. The local test setup still depends on an active ADB tunnel. Next, validate a deployment independent of Android debugging.

## 0.0.33 ? Collective start review in #14 / draft #15

Code tested at 18cc3a3b0c280a16a4dbf41f9df2b8905cd0a17a on Windows 11.
Parent baseline for the branch is the CI fix ee7c03e. The reference 26dee78
is unchanged. No merge or deployment.

Node 24.24.0 passed 149 checks. Python 3.11.9 passed 54 discovery and 3
diagnostic checks. [PR CI](https://github.com/Vorms/OpenStageMix/actions/runs/53028498758)
passed all three jobs including Chrome 158 mixed WAV/AAC offline timing
(0.023 ms at 44100 Hz and 0.000 ms at 48000 Hz). Static baseline server
diagnostic POST returned 501, so it did not validate report delivery.

[Full local evidence](docs/COLLECTIVE_START.md) and [issue report](https://github.com/Vorms/OpenStageMix/issues/14#issuecomment-8264115957).
Chrome 159 muted, synthetic loopback, 11/12 isolated, 12/12 loaded, 10/10
negative scenarios. Peak crossing spread among completed trials was
12.967 ms. An isolated 8-client AAC neutral trial aborted before launch
on clock instability. Acceptance remains open. Capture slope and phase
at rejection for review before any further adjustment. No speaker,
physical multi-device or Wi-Fi validation.

### #14 readiness follow-up

[Investigation](https://github.com/Vorms/OpenStageMix/issues/14#issuecomment-8264539490)
on 0ffa665b83d9dd677a4362dcc11a38d88900d364 passed 10/10 isolated and
10/10 loaded AAC neutral launches (8 clients each), maximum crossing
spread 13.5 ms. No retries or guard changes. The earlier abort remains
unexplained. Await review. Individual end-highlight checks previously
failed at run_score_browser.py:68 on both the CI-fix baseline and connector
with the same synthetic inputs, blocking later checks in that runner.
No individual UI change. See [draft CI](https://github.com/Vorms/OpenStageMix/actions/runs/53031713803).

## 2026-12-31 - Practice v0.0.34, conditional score display (#16)

Implementation tested at `aac49d00658f27ec4b13c2ce706270633ced58b8`.
Parent `f3fd76c4d7028348b2394320d75d9b547c5c6fea` remains the frozen
v0.0.33 experiment (#15). The earlier v0.0.32 milestone (#14) is unchanged.
No merge or deployment. Scope ends at score visibility.

Windows, Node 24.14.1, Python 3.12.14, Playwright 1.66.1, Chrome
159.0.8154.113, FFmpeg 9.1. Only generated test signals and the public
demo. Browser checks used loopback servers and simulated viewports.
No physical audio or tablet validation.

- Baseline: 150 Node tests passed. Chrome showed Old 100th on a synthetic
  WAV page without a demo parameter. The baseline WAV score suite failed
  its end highlight check at run_score_browser.py line 68.
- `npm test` passed 151/151. With PYTHONUTF8=1,
  `python -m unittest discover -s tests -p "test_*.py"` passed 55/55.
  Without UTF-8 mode the existing accented filename round trip failed
  under the Windows default encoding.
- See docs/TEST_PLAN.md 0.0.34 for fixture and browser commands.
  Conditional score WAV and M4A passed, including unavailable viewer,
  image error, rejected association, mobile mixer, reload and keyboard.
  Score-first layouts and five contexts passed. Both block suites passed
  playback, pause/seek, outage and missing-file scenarios.
- With the workflow's generated 44100/48000 test sets and
  PRACTICE_BROWSER_CHANNEL=chrome, `python tests/run_browser.py` passed.
  Also passed `python tests/run_bypass_browser.py --url "$URL"`,
  `python tests/run_dsp_browser.py --url "$URL"` and
  `python tests/run_dsp_recovery.py --url "$URL"`. The adaptive suite
  used the installed Chrome channel via an in-memory launcher override
  because bundled Chromium was unavailable. Its original assertions passed
  at `?test=m4a&buffer=auto&parallel=8`.
- `python tests/run_group_browser.py --smoke` initially rejected the stale
  0.0.33 version literal. After updating only the advertised version and
  adding a metadata regression test, two local clients passed. No changes
  to group synchronization or version validation. No full group campaign.
- The first two loop suite runs timed out at Connecting before the first
  demo loop after the numeric cases. A standalone demo loaded. Repeating
  the complete unchanged suite with the test server's Python
  ThreadingHTTPServer.request_queue_size set to 64 in memory before startup
  passed both codecs, numeric and note selection, DSP on/off and recovery.
  Cause of the intermittent startup failure remains unconfirmed. No server
  queue configuration change is included.

Known failure kept separate: run_score_browser.py still fails at line 68
on both WAV and M4A after playback ends. The highlight remains visible
instead of hiding. Later assertions in that script were not reached.
No change to the assertion or highlight behavior. Review separately before
any correction. Check the draft PR for Actions results and maintainer review.

## 2026-12-31 - OpenStagePreprocessor 0.0.35 (#18), offline only

Tested implementation `369b111944938026aacb72c09c85b127184e472b`,
based on `c323d0993a17f64ffe066d727232e0a49d604b4d` (#17).
The player remains at 0.0.34 including its previous attenuation.
No player implementation, HMI, deployment, merge or directory migration.

See [CLI and measurement contract](tools/preprocessor/README.md).
Opt-in analysis and common-gain modes use the existing Python entry point.
The optional private sidecar binds readback results to the delivered files.
The gain has already been applied to the audio. Future playback must not
apply it again. No playback protection for arbitrary changes is implied.

Windows, Python 3.12.14 (PYTHONUTF8=1), FFmpeg/ffprobe 9.1 essentials,
Node 24.14.1. From practice, with both media tools on PATH:

- `python -B -m unittest discover -s tests -p "test_offline_levels.py" -v`
  passed 13 tests with real FFmpeg enabled. These include a deterministic
  injected post-encode failure as well as real AAC readback.
- `python -B -m unittest discover -s tests -p "test_*.py"` passed 68/68.
- `npm test` passed 151/151. Existing GitHub Actions run on the draft PR.
  Codec integration requires FFmpeg; local evidence includes those cases.

Only synthetic test inputs. In an additional encoder experiment, generate
a mono WAV with `ffmpeg -f lavfi -i sine=frequency=1000:r=48000:d=5.4 -af volume=4 tone.wav`
in an empty external test directory. Run the CLI with that input,
`--full-song --apply-common-gain` and a different new output per trial.
With `--reserve-db 0`, decoded AAC reached -2.834684 dBTP and preparation
correctly refused publication. The default 0.5 dB reserve applied +2.52 dB,
yielding -3.502893 dBTP WAV and -3.371794 dBTP decoded AAC. Different
encoder builds may give different results. The meter test also checks
an above-full-scale interpolated peak that was initially masked by implicit
integer conversion. Explicit float resampling preserves the overshoot.

Limits: estimated true peaks, heuristic review flags, FFmpeg-only decoder
measurements and synthetic coverage. No listening claim, private song
processing, browser output calibration or physical tests. Stop for review.

## 2027-01-01 - Practice 0.0.38 / #24

Base 024ee7fa97b764caf66a778142493bd2fc4be05b. Implementation
256fe1808407867bdc5ec678c518ae2e73f27c2a including shared adapter 4ee0cd3.
Windows PC, Python 3.13 and Node 24.14.1. Targeted checks during development:
five synthetic HTTP library cases passed (discovery, cache, integrity, local
selection, proxy and diagnostic policy), three existing library tests passed,
symlink creation skipped on Windows. Standalone HTTP origin regression and
version test passed. Internal loopback with simulated canonical headers only.
No real TLS endpoint, device, NUC, deployment or acoustic validation. No new
audio campaign. Proposed standing policy: select checks by changed interface
and reuse accepted evidence for untouched playback paths. Review the static
publisher contract and deployment assumptions before any separate pilot.

Initial CI on c59ce08 found the group advertisement still at 0.0.37. Updated
only its version literal. Targeted advertised-version test passed on Windows.

## 2027-01-01 - Practice 0.0.39 / #26

Base c7d24403c46265b007e455079a3c7ea59f3cc63c. Implementation
e0b8ca89ea2f18eda9983e4cbaa979a4f2e6f964. Windows PC, Python 3.13, Node 24.
Two synthetic authenticated TLS tests passed including anonymous HTTPS,
revocation, pinned publication changes and denial after cached activation.
Eight local/HTTP library cases passed, Windows skipped symlink creation.
Both version checks passed. No DSP, device, deployment or real service tests.
Review the optional profile and session limits before separately authorizing
a disposable compatibility test against an actual Nextcloud implementation.

## 2027-01-01 — Practice 0.0.40 / #28

Frozen #27 4bcf94b43615c5526bbb59ab3723b90e8767dac6, implementation
dae3f9cef260b20c84fba7cd3b4a43c559c41508. Windows PC Python 3.13 and
Node 24. Targeted archive, synthetic TLS, original library and version
checks passed except unavailable Windows symlink creation. One transient
WinError 10053 in test_proxy, passed in isolation and on the targeted rerun.
PowerShell launcher syntax checked. Temporary Python 3.12/Chrome 159
loopback harness, verified 15 s generated grid. Short protected playback
with active meters and master 0 dB, cold 202 then 200, warm 200. Seven
cold browser GETs including one 23,376,833-byte ZIP, four warm metadata
GETs. Independent fresh processes shared a cache (5 GETs then 4, no second
archive). No real remote storage, private data, infrastructure, physical
device or deployment tests. Review before a separately approved pilot.

## 0.0.41 PC checks through dff6873006b1e68e9590572da9dcc25fe42f35b3

Windows PC, Node 24, Python 3.12/3.13, FFmpeg and muted headless Chrome.
Generated two-block compact fixtures passed dual-format offline verification.
ZIP member counts 9/17/69. Browser WAV GET and decode counts 2/6/32.
Reload and same-origin server restart, isolation, reset, missing entry and
blocked/corrupt storage passed. One intermediate browser run stalled at
Connecting. Instrumented rerun and restart smoke passed, cause undetermined.
Local TLS WebDAV simulation passed legacy and compact ZIP, warm reauthorization,
denial and manual retry. Windows symlink check skipped when unavailable.
No physical Android, listening, compact AAC browser playback, live service,
production proxy or endurance validation. Follow TEST_PLAN.md before rollout.
