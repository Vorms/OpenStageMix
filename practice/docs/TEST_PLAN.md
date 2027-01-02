# Test plan

1. Node unit suite: validation, synchronized scheduling arguments, gain
   policy, independent controls, and cleanup. No real audio hardware.
2. Offline browser suite: WAV and M4A samples at 44.1/48 kHz, 16 marker
   tracks, 2 seconds, measure peak error to scheduled reference. Fail
   if >=1 ms or any marker missing. These are render tests, not output latency.
3. Physical devices: record OS/browser/device model, sample rate, number
   of tracks, duration, maximum marker deviation, CPU/memory, audible
   glitch count and playback interruptions. Repeat 10 min. If the PCM
   guard prevents loading, report the failure and implement bounded buffering
   before long-playback acceptance; do not increase the limit blindly.
4. Mobile demonstration aid: load the three bundled files with one button;
   verify all three names in order, playback and independent controls. Repeat
   using the local file selector on a supported device. Confirm a missing file
   produces an error. Unit tests exercise the download helper with fake responses.
5. Verify pause/seek, tempo, score and network only in their later phases.

No pass claimed until evidence is recorded. Do not use commercially licensed
music in CI. The public-domain example is for subjective listening only.

## Progressive device load matrix

Mono PCM16 WAV at 48 kHz; decoded Float32 assumes a 48 kHz AudioContext.
Actual decoded sizes depend on the browser sample rate.

| Case | Tracks | Duration | WAV payload (MiB) | Decoded PCM (MiB) | Expected |
|---|---:|---:|---:|---:|---|
| A | 8 | 60 s | 43.95 | 87.89 | Load/play |
| B | 16 | 30 s | 43.95 | 87.89 | Load/play |
| C | 16 | 60 s | 87.89 | 175.78 | Encoded limit rejection on PC |
| D | 16 | 300 s | 439.45 | 878.91 | Exceeds limits; calculated only |
| E | 16 | 600 s | 878.91 | 1757.81 | Exceeds limits; calculated only |

WAV headers add 44 bytes per track. The encoded and decoded limits remain
64 MiB and 128 MiB. Compressed M4A could lower the encoded size but not the
decoded allocation. Do not attempt D/E on constrained devices or claim
playback success; revisiting long-duration architecture requires approval.

For A/B, acceptance: correct number of tracks, reported duration within
0.01 s of fixture duration, all tracks start, no audible dropout during
the complete run, responsive level/mute/solo/stop/restart. Record the
load/decode time and PCM allocation from the status line. Subjective
listening is not a quantitative clock/latency measurement. CPU and peak
process memory require separate device tooling; record unavailable if not
measured. Case C acceptance: expected error, Play stays disabled, no crash.
Use the Nemone tablet (maintainer-reported low-performance device) and PC;
record exact model, OS/browser and SHA when available.

## Diagnostic UI acceptance (no engine correction)

- After load, log each decoded track, sample count/rate and first-second
  PCM peak/RMS. These statistics do not establish audible output.
- Play: log requested/resolved resume, scheduled source count/time and
  advancing AudioContext clock (five-second heartbeat).
- Green active state when sources exist and context is running; amber
  while waiting/suspended. Restore normal state on natural end, Stop,
  new load or error. Confirm Stop during pending resume does not later
  restart playback.
- Report user-heard output separately. The impulse test may be too quiet
  after per-track gain normalization; that is a hypothesis, not a diagnosis.
- Unit tests use fake audio/DOM/timers; check actual browser and physical
  speakers separately. Original fixtures remain unchanged for comparison.

## Engine diagnostic acceptance

- With diagnostics disabled, the original audio graph and scheduling remain
  unchanged. With diagnostics enabled, every gain remains connected to the
  destination and has one parallel analyser tap; the analyser never connects
  to the destination.
- Log effective gain targets, observed parameter values, scheduled timestamp,
  clock after all start calls, per-track start acceptance and source end/stop.
- During the 8x60 test, record several 32768-sample post-gain mono windows
  (read every 500 ms). Seek nonzero peak/RMS/nonzero count; single zero windows
  are inconclusive with sparse impulse signals. Record the actual audible
  result separately. Compare with the short M4A reference and do not change
  fixtures or gain policy yet.
- Unit tests check tap routing, probe statistics, lifecycle, unchanged shared
  scheduling and fallback when the analyser or logger fails. A mock-node
  result is not proof of real browser rendering.

## Audible-tone fixture correction

After direct playback of the original WAV produced small clicks, the
maintainer approved a fixture-only change. Use `--mode tone` for the
device-load tests; keep default `impulse` for offline marker timing.
At 48 kHz, expect 9600 tone frames per track slot, 2400 silent frames
afterward, 480-frame fades, and a 192000-frame cycle for 16 tracks.
Peak PCM16 magnitude must not exceed 16000. All WAV durations, sample
rates, track counts and byte sizes remain unchanged. The 8-track subset
plays the first eight slots then has two intentional silent seconds.
Acceptance: hear distinct tones in order, each mute/solo affects only
the corresponding track, no unplanned dropouts. Repeat on PC and tablet.
Use the engine log for diagnosis if still inaudible; do not increase mixer
gain or change the engine. Python regression tests check exact original
marker bytes, tone slot isolation, frequency/amplitude, exact duration
and repeated partial cycles at both supported sample rates.

## Phase 1 block experiment

1. Generate 16 tracks, 5s blocks, 48 kHz mono PCM16, first 30s then 300s.
   Check exact frame counts, byte sizes and continuity of synthetic source
   waveform across file splits. Run all JS and Python unit tests.
2. Mock-clock simulation: 60 blocks, 960 source start calls; check common
   origin + index * 5s timestamps, two-block reservation cap, natural finish,
   persistent gains, cancellation, invalid format and explicit underrun.
3. Run dedicated real Chromium test (`run_block_browser.py`) for six blocks,
   then optionally 60. Acceptance: all blocks complete, peak reserved
   PCM 29.30 MiB, zero underruns, and missing-file error visible.
4. PC then Nemone tablet, 30s then 300s: record OS/browser, Wi-Fi, sample
   rate, load times, reserved PCM, CPU/process memory if available, continuity,
   independent controls, natural end and restart. The new synthetic signals
   overlap on all 16 tracks. Do not claim sample-accurate acoustic timing
   without a separate quantitative capture. Keep foreground.
5. Generate 600s only after 300s acceptance; repeat on both devices.

## Windows loopback comparison (approved diagnostic only)

- Build the default-gain reference directly from the generated WAV chunks and
  listen to it independently of Practice. Analyze its envelope spectrum.
- Capture the 30-second block test at constant settings with stereo WASAPI
  loopback, only synthetic signals, with pre/post-roll. Record the browser log.
- Compare reference and each channel after integer-sample alignment and gain/DC
  fitting. Check correlation and residual jumps, especially around five-second
  junctions; do not assume residuals are defects without accounting for device
  DSP and drift. A separate capture of known-good standalone reference playback
  can establish whether the capture/endpoint itself introduces differences.
- Optional scripts use a private local virtual environment, not runtime
  dependencies; tests check alignment, injected discontinuity and short capture
  rejection. The audio player itself remains unchanged.

### Alternate loopback method

If SoundCard fails, record the exact error and try PyAudioWPatch/PortAudio
using the same 48 kHz stereo Float32 capture on the same WASAPI endpoint.
Reject non-loopback devices, short reads and overflows; do not claim a
clean recording until a whole-run capture is available. Audacity WASAPI
loopback is an independent GUI fallback. Compare with the same reference
using the existing analysis script; do not change the mixer or fixtures.

## Smooth endurance fixture (fixture-only change)

The comparative 30-second capture reported high agreement between Practice
and independent playback, without distinctive errors at the five-second
boundaries. Keep the original beating fixture reproducible. The approved
smooth fixture replaces the equal-spaced modulated signals with 16 distinct
steady harmonics (225–1350 Hz, 75 Hz spacing), distributed phases and the
same 4000 PCM16 per-track amplitude limit. It remains continuous across
blocks and all tracks are active. Check waveform continuity, reference crest
factor below 2.2, unchanged track count, frame count and disk size. Listen
to the new theoretical reference before running the 30-second playback,
then 300 seconds on PC and Nemone, zero underruns, 29.30 MiB peak logical PCM
reservation and no unexpected audible glitches. Report CPU/process memory
separately. A steady synthetic tone is not evidence of music quality.

## Block acquisition timing (diagnostic only)

- Verify deterministic mock timing for response headers/body/decode and
  payload-rate arithmetic, track order and block totals, including zero-time
  rate handling. Ensure a throwing log does not break playback.
- Abort during receipt and during a non-abortable decode; report the pending
  track and active phase immediately, once, without loading later tracks.
  Validate missing/invalid data still fails, and completed loads remove their
  abort listeners.
- Reproduce a block that arrives with 29 ms lead: the unchanged 50 ms limit
  rejects it, reports the lead and clears PCM reservations. Check watchdog
  deadline reporting and all existing scheduling/cleanup regressions.
- Repeat the same actual 30-second fixture on Windows and Nemone three times,
  recording per-track and block timings, scheduler lead, underruns, PCM
  reservation and audible observations. Keep page foreground and settings
  stable; no licensed audio or private network addresses in reports. A fast
  local HTTP mock-decode test is not a browser or Wi-Fi benchmark.
- The acceptance criterion remains zero underruns, six completed blocks,
  29.30 MiB logical peak reservation and no unexpected glitches. Do not
  alter transport or buffer capacity based on a single log.

## Practice version identification

- Both player pages show the same valid Practice version as package.json;
  the label is populated by the loaded UI module, before starting audio.
- Clear the diagnostic log, then start a valid run. Check that the version
  label appears in the new log. The reference mock-DOM test and the dedicated
  block-browser test check this behavior.
- Refresh after pulling a new revision and verify the visible version on
  PC and tablet. The label identifies the UI version, not proof that every
  cached module is current. No changes to source scheduling or buffer limits.

## AAC-LC fixture comparison (approved experiment)

- Validate generator input format, padding, marker probe, non-overwrite and
  encoded file sizes; FFmpeg/ffprobe verify AAC-LC mono/48 kHz duration
  240640 samples and decode sample counts. Keep WAV inputs unchanged.
- Unit-test known marker alignment, shifted/missing markers, wrong sample
  grid, explicit tail-only trim, actual encoded byte totals, missing and
  oversized files, cancellation and all previous WAV behavior.
- Keep CI's dedicated WAV browser test. On the PC run
  `python tests/run_block_browser.py --format m4a --channel chrome`.
  Expect a passing alignment probe, six blocks, 0 underruns and 29.30 MiB
  peak logical PCM reservation. Report unsupported AAC or grid/marker
  mismatch as failure, not as a successful test with a fallback.
- At identical Wi-Fi conditions, repeat WAV then AAC on Nemone; record
  complete log with version/format, bytes, fetch/decode sums, scheduling
  lead, actual completion and subjective listening separately.
- An audible seam or unexpected discontinuity requires independent
  measurement; probe timing is not seam quality or physical sound proof.

## Offline stem preprocessor acceptance
- Run all existing JS/Python tests plus `test_preprocessor.py`. Unit tests
  check order, count/format/duration validation, exact WAV headers, boundary
  samples and silent slots. FFmpeg integration uses deterministic generated
  non-musical ramps: resampling, explicit stereo downmix, crop/pad, matching
  PCM concatenation, AAC probe and representative decoded frame counts,
  manifest/file sizes, source preservation and error cleanup.
- CLI smoke test from practice, with private ignored output. Existing
  bundle rejection and mismatch/corrupt input must leave sources intact.
- Run the existing browser regression when Chromium is available; compare
  the WAV and AAC import of the same real 30-second excerpt on PC/Nemone,
  no underruns or audible seams, all blocks ended. Verify control mapping
  using the manifest; preserve baseline synthetic fixtures. Only after
  success progress to the whole song. Do not use private music in CI.

## Local report and audio instrumentation acceptance (v0.0.5)
- Baseline and new Node/Python tests, including full decoded PCM statistics,
  observer tap and disposal, gain effects, unavailable probe, archive bounds,
  mock block UI upload gating, report retention on clear/failure and receipt.
- Real localhost HTTP integration: static page GET, successful report POST
  and unique JSON files outside web root, reject foreign origin, bad schema,
  wrong content type, path, oversize and full quota; report GET not served.
- Browser runner verifies decoded PCM/mix probe and prior scheduling
  acceptance; optional --send-report against explicit local server checks
  receipt. Real PC/tablet: WAV/AAC, same 30 s fixture, confirm saved report ID,
  check 6 blocks/underruns/PCM reservation, listen and test Solo/level.
  Compare observer enabled/disabled. Read log evidence separately from
  acoustic quality; no internal Android xrun count is available.

## Source-provided track label acceptance (v0.0.6)
- Unit/integration: exact case/accent/order/extension, null source for
  padding, identical root and format manifests, WAV-only behavior.
- Client tests verify schema 1/2, format-specific paths, missing/invalid/
  oversized response, wrong ordering/count and literal names. Mock block
  UI confirms source filename tooltip, silent slot, numbered control log,
  unchanged report upload. Existing audio tests must all pass.
- PC/tablet: attach legacy manifest only after SHA-256/file set comparison,
  refresh, compare displayed names against private manifest for WAV and
  AAC; solo each known slot to verify physical identity. Repeat without
  metadata (synthetic baseline). No licensed data in Git.

### v0.0.7 acceptance

1. Verify version, collapsed diagnostics, visible track labels and automatic
   prepared length with a private full-song bundle. A 30-second excerpt must
   not be labeled a complete song if it was cropped.
2. WAV first: play the full song on PC, then Nemone Android; pause near a
   five-second boundary, wait several seconds, resume. Repeat with mute/solo
   and volume changes; verify progress is frozen while paused, resumes from
   the same position, no audible gap beyond the pause, and mix is retained.
3. Stop while paused and Play again; verify fresh run starts at zero.
4. Run to end and upload report without expanding diagnostics. Verify all
   blocks ended, no underruns and peak reserved decoded PCM <=29.30 MiB.
5. Repeat independently for M4A only if prepared and supported; document
   observed quality and browser/OS. Synthetic browser checks do not establish
   physical listening quality.

### v0.0.8 acceptance

1. Activate matched WAV/AAC bundle; standard URL has no format selector.
2. Fast PC should retain WAV if first block <=2.5 s; slow Nemone should
   select AAC if compatible and available. Record startup timings and format.
3. Test WAV-only, AAC-only, mismatched manifests, unavailable codec,
   cancellation and missing block; no format switching mid-song.
4. Verify initial buffer 2/3/4 blocks, maximum 58.60 MiB logical PCM,
   playback completion, zero underruns as target, pause/resume and mix.
5. Verify start/checkpoint/final automatic receipts, client/run IDs, server IP,
   upload failure, reconnect/retry and duplicate receipt. No public logs.
6. Repeat physical PC and Nemone listening with optional PCM diagnostics
   disabled and enabled separately. Compare with v0.0.7.

### Offline report analyzer acceptance

Run `python -m unittest discover -s tests -p "test_analyze_logs.py"`.
Generated reports cover partial downloads, negative lead, phase and track
timings, percentiles, duplicate startup attempts, truncated checkpoint,
missing final report, legacy format, invalid input, grouping, and private
field omission. Verify the CLI on local real reports without copying them
into Git or an agent context. Continue physical playback validation separately.

### v0.0.9 acceptance

- Test URL validation, including duplicate or invalid values; normal URL
  has no technical override. Mock all 1/2/4/8 configurations with delayed
  different completion orders, one active decoder, exact slot order,
  encoded size bound, sibling abort and cancellation during decode.
- AAC probe/normalization, PCM limits, pause/resume and report delivery
  regression; compact analyzer reports summed service and elapsed HTTP
  separately. Verify visible startup/hidden playback progress while the
  first block is loading, then the switch to actual preparation and playback.
- Physical runs: AAC 10 minutes, 2/3/4 blocks at concurrency 1; then
  buffer 3 at 2/4/8. Leave PCM probes off, retain same source, log each
  actual setting, evaluate HTTP wall and engine percentiles and underruns.
  Complete at least one full run per configuration, repeat variability.
  Interrupted runs are incomplete. No code change between trials.


### v0.0.10 navigation increment acceptance

- Node mock tests: seek offsets on every track and subsequent common
  schedule; gain retention; partial final block and exact endpoint; invalid
  bounds; repeated seeks while an old decoder is pending; Stop during rebuild;
  no resume on paused seek; peak logical PCM bound. UI test seeks while
  paused, preserves labels/gains and reports actual position and seek count.
- Python analyzer: a navigation run reaching the endpoint is not classified
  as an uninterrupted endurance result.
- Browser runner: existing uninterrupted regression plus a paused seek to
  2.5 seconds before end and explicit resume; expect correct position, end,
  and no underrun. Repeat WAV and AAC separately when installed/supported.
- Physical PC/Nemone: manually seek back and forward, partial blocks,
  repeated seek, pause/resume, stop during rebuild, endpoint; listen for
  synchronization and discontinuities beyond the intentional rebuffer.
  Separate untouched full 600-second run confirms original semantics.
- No browser or device acceptance claim from fake contexts.

### v0.0.11 resilience acceptance

- Node: injected header and body stalls, cancellation, transient status
  and permanent 404, validation/codec failure, one retry per request,
  batch bound and sequential decode, retry exhaustion.
- Engine: delayed watchdog restarts no later than next missing block;
  no new PCM before old decoder settles; common offsets/gains; bounded
  failed recovery; non-transient errors remain terminal; paused recovery
  preserves suspended context; Stop cancels backoff.
- Browser: existing complete and seek regressions plus injected two 503
  replies for one renewal track, then successful request and recovered
  playback; missing-file still fails. Repeat WAV/AAC on supported browser.
- Physical: repeat baseline uninterrupted 600 s and seek on PC/Nemone
  at fixed engineering settings. Controlled temporary interruption:
  observe actual retry/recovery counts and listening synchronization,
  verify no automatic restart after Stop, and explicit terminal error
  when outage exceeds budget. Do not demand a recovery if the existing
  buffer already absorbed the interruption.
- Analyzer distinguishes recovered completion from uninterrupted playback.

### v0.0.12 rearm acceptance

- RecoveryBudget tests: 2 attempts per incident, exact 3-second audio
  threshold, cap at end of scheduled audio, reset interval on seek/retry,
  six attempts per rolling 60 seconds and exact expiry.
- Engine tests: first interruption uses both attempts, recovery succeeds,
  three seconds of stable playback rearms, second interruption recovers
  and cumulative attempts reach three. Paused seek cannot mechanically
  rearm; playback after seek must advance. Existing persistent failure,
  late watchdog, memory, stale decoder and stop tests remain.
- Analyzer: cumulative attempt/recovery counts above two retained with
  new incident/rolling-window/rearm fields; legacy reports accepted.
- Browser runner injects four 503 replies across the original attempt
  and first recovery, allows the second recovery to succeed, waits for
  the rearm, seeks and injects two additional failures; expect two
  successful recoveries out of three attempts. Permanent error remains
  terminal. Run on PC with Chromium for WAV/AAC separately.
- Tablet: repeat two independent real outages after audible stable
  playback, and a persistent outage; compare 3/8 with previous 2/1
  engineering configuration. Log compact evidence and subjective sound.

### v0.0.13 scheduled-tail and server-wait acceptance

- Tests: lightweight HEAD only, cache bypass, probe timeout/cancellation,
  sequential polling; preserve scheduled sources after future-block
  failure and retry exact index on existing grid; late recovery clamps
  to boundary and preserves PCM bound; no audio loads while probe fails;
  persistent timeout consumes no reconstruction attempts; Stop; old
  pending decode cancelled/settled before new allocation. Existing legacy
  seek/recovery/persistent-failure/limits tests remain.
- Analyzer: new integral incident/probe/seamless/drain counts and cumulative
  wall duration survive diagnostic text truncation; seamless full end is
  distinguished from a drained/recovered run.
- Browser runner: two 18-second outages covering audio and probe, require
  first real drain/rebuild, stable rearm, seek and second drain/rebuild;
  verify unchanged permanent missing-file handling. Run on Windows Codex
  in WAV and AAC with generated fixtures; no real browser run here.
- Physical: low-end Nemone repeat previous failed 2/1 and 3/8 settings,
  shorter and longer Wi-Fi interruption, actual return within 30 s,
  preserve audio until reserve exhausted, observe position and sound
  continuity, Stop and expiry. Record compact analyzer results separately
  from synthetic simulation.

### v0.0.14 connectivity acceptance

- Unit: alternating HEAD/GET, fixed body, HTTP/network/timeout/cancel
  classification, browser event snapshot; manual reconnect after expiry
  preserves exact drained position and gain, Stop prevents restart.
- HTTP integration: private matching receipt, HEAD no body, GET fixed
  three bytes, malformed query rejection, receipt not served publicly;
  compact analyzer joins receipts and distinguishes observed failed response
  from missing evidence. Reopened run supersedes unsent final only.
- PC: restart the diagnostic server and verify version 0.0.14. Run the
  existing WAV and AAC Chromium scenarios, now intercepting both probe
  methods. Manually or via browser simulation hold server loss past 60 s,
  verify explicit reconnect after service returns and exact position/mix.
  Verify permanent 404 remains terminal. 
- Nemone: repeat AAC 2/1 then 3/8, two independent Wi-Fi outages after
  5 s audible stable playback; note actual switch off/on times, not just
  browser icon. Observe drained position, 60 s wait, manual reconnect if
  needed. Fetch compact analyzer report with the server's log directory.
  Keep Wi-Fi quality, browser and hardware constraints in evidence.

### v0.0.15 preparation and two-phase recovery

- Mock: initial target decoded without source nodes, context resume,
  position advancement or start report. Play uses the retained blocks,
  gains and one audio clock; Stop releases everything. UI indicates
  ready vs playing, preserves reporting, pause and seek.
- Deadline: simulated late discovery followed by reconstruction crossing
  the old discovery deadline; first successful probe grants only one
  rebuild window; timeout preserves position and manual reconnect; no
  refund of rolling cap. Pause with only a short tail preserves the
  unplayed frame and suspended context. Analyzer distinguishes counters.
- Browser: wait for ready before Play; verify no progress without gesture,
  rerun duration/diagnostic selection, stop and restart. Run WAV/AAC and
  optional --late-return (two 57 s outages plus 65 s timeout/manual
  reconnect), retaining permanent missing-file tests. Browser fixture
  alignment tests are unchanged.
- PC and Nemone: open page and verify automatic preparation, green
  Play, no sound before Play, and normal independent level/mute/solo.
  Repeat AAC 2/1 and 3/8; include a return around 55–58 s with enough
  reconstruction time, a persistent loss and manual reconnect, pause/seek.
  Do not infer that the Wi-Fi switch timing equals network loss time.
  Check sound and measure PCM reservation separately from process RAM.

### Next approved output routing experiment (not implemented here)

- Left / Centre / Right per independent track. Verify left and right
  channel output independently with a known synthetic mono signal,
  centre unchanged, all existing gain/mute/solo behavior unchanged.
- Confirm settings survive seek, pause, automatic/manual recovery and
  block boundaries. Check level, clipping, physical headphones, mono
  output behavior and usability on Nemone. Keep 16 mono buffers and
  the scheduling clock unchanged.

### v0.0.16 output routing acceptance

- Deterministic node mocks: one merger, exact input mapping, centre
  unity, independent branch coefficients, no gain changes, smoothing,
  invalid route rejection, direct mono fallback and disposal. Existing
  engine tests now exercise stereo graph and route retention across seek,
  pause, automatic recovery and manual reconnect.
- Browser: OfflineAudioContext renders known elementary constant
  samples solely for channel verification. Validate two adjacent blocks,
  centre equality to previous direct path, swapped split, hard left/right,
  mute, solo and mono fallback. Real-time UI tests check initial centre,
  selectors and retained assignment. Run in WAV and AAC; offline result
  is not physical sound acceptance.
- On PC and low-performance Nemone, use stereo headphones and AAC 3/8.
  Solo an audible track, switch left/centre/right, change level/mute/solo;
  check independent tracks in opposite ears, pause/seek and a Wi-Fi
  reconnect. Listen for clicks after switching and at block boundaries.
  Confirm version, expected logical PCM reserve, unchanged timeline,
  no accidental auto-play and retained routing in compact report.
  Repeat representative endurance and late-network tests separately.

### v0.0.17 adaptive buffer validation

- Deterministic policy: growth on low lead or slow load, bounded at four;
  one change per observation, two-block short-song cap; stable duration
  and sample-count hysteresis; interruption invalidates shrink evidence.
- Mock timeline: grow 2->4 then shrink 4->2 during 45 consecutive blocks;
  assert no skipped/duplicate requests, no source stops, no clock shifts,
  no underrun, max four PCM reservations; natural drain before shrink
  takes effect. Recovery grows once, retains exact position and route.
- Analyzer: allowlisted bounded event history, no private strings, initial
  prebuffer exclusion preserved for variable-capacity timing statistics.
- Browser: fixed WAV/AAC regressions, offline stereo checks independently
  of hardware output, adaptive scenario with 18 s server outage and
  target growth. Device tests on mono PC may skip real-time left/right
  controls only; do not skip offline stereo verification.
- Nemone: use explicit buffer=auto&parallel=8 and compare fixed 3/8.
  Allow several minutes of stable audio to see shrink, then cause network
  loss and check growth, position, memory and audio. Full ten-minute
  uninterrupted and 55–60 s late-return trials remain desired.

### v0.0.18 consolidation

- Default and forced-format player URLs: diagnostics hidden; explicit
  debug=1 with test=m4a/wav: collapsed diagnostics available. Invalid or
  duplicate debug/format flags never expose the panel.
- Run start/final report and failed-upload retry UI tests with diagnostics
  both hidden and enabled. Confirm archive is identical on retry and that
  clearing the display does not clear the archive; PCM probes opt-in only.
- Complete 120-block simulated adaptive timeline: growth, shrink, no
  duplicate or missing blocks, no scheduled source eviction, zero underruns,
  zero reserved PCM at end. Fixed-format and routing regressions unchanged.
- On the physical Nemone tablet, verify the clean player and run the full
  600 s automatic test, the fixed 3/8 comparison and the 4->3->2 reduction
  after repeated outages and stable playback. Verify automatic final reports
  using tools/analyze_logs.py; record actual interruptions as distinct from
  underruns. Independently check physical stereo when headphones are available.

### v0.0.19 score display

- Unit: hidden initially, no image creation/request before open; bounded
  pages and zoom; zoom does not reload; stale events do not overwrite a
  newer selection; failed page can be retried; local assets bounded.
- Browser: existing WAV/AAC runner opens the score during playback,
  navigates both pages, zooms, hides it and checks transport remains
  playing, all track controls remain accessible and full playback ends
  without underruns. Check on physical narrow/landscape tablet separately.
- Nemone: use AAC adaptive / parallel 8, select full song, play 600 s;
  open score, change page and zoom repeatedly during music, adjust mixer,
  pause, resume and seek. Compare report with v0.0.18 (120 blocks, zero
  underruns, logical PCM, renewal times, perceived audio). Test hiding
  the score and opening it again. Check PDF link separately (browser may
  download instead of opening). Optional offline page failure + retry.
- The score has no timing map and does not represent the selected private
  audio. No synchronization acceptance claim; do not infer physical audio
  quality or total browser memory from mock or browser counters alone.

### v0.0.20 synced score

- Deterministic generated map matches source note sequence and geometry.
  Every sample boundary, page turn at 24 s, no marker after 48 s;
  page/zoom clamps, stale events, manual follow toggle, backwards seek.
- Isolation: demo mode maps only fixture requests; a missing/unexpected
  manifest cannot activate follow; regular private playback unchanged.
- Run score browser suite in WAV and M4A after preparing separate demo.
  Full 50 s playback with page turn and zoom; separate paused seeks
  26 s then 5 s; highlight stable during pause, no underruns. Also run
  existing fixed/adaptive playback regressions against regular fixtures.
- Physical Nemone: listen to melody and visually compare highlighted
  notes, verify automatic page turn around 24 s, pause and resume,
  seek both directions, zoom and hide/reopen. Test a Wi-Fi interruption
  with follow enabled; compare the recovered position and score cue.
  On page load failure retry when connectivity returns. Check auto report
  score counts and audio results via analyzer; note subjective lag.
- Repeat 600 s regular AAC endurance with independent score actions,
  to check regressions. Do not infer precise timing from mock tests.

### v0.0.21 score-first tabs

- Unit: score selected initially, accessible selected state/keyboard
  navigation, repeated selection idempotent, no mutation of mixer
  controls; native fullscreen, exit/escape and expanded fallback;
  hidden score catches up on return without intermediate page loads.
- Browser: score visible at startup, mixer hidden; shared transport
  visible, toggle fullscreen and exit; adjust mute/route while playing,
  switch tabs repeatedly and verify settings remain, pause/seek from
  either view, stay in mixer across the page boundary then reopen score
  (correct page and retained zoom).
- Physical Nemone portrait and landscape, check readability and touch
  controls, full-screen fallback, audio stability and automatic reports.
  Repeat original 600 s AAC endurance and the short synchronized demo.
  Real-browser validation is distinct from deterministic tests.

### v0.0.22 zoom and direct score navigation

- Unit: 50–200% bounded zoom, centering by CSS, persistence across viewer
  recreation, invalid/blocked localStorage fallback, no extra requests
  on zoom. Hit each of 32 normalized note centers; blank space and invalid
  coordinates ignored. Real displayed image offset, matching page,
  no navigation on hidden/stale/unassociated/disabled views. Assert
  exact cue start seconds; allowlisted diagnostic counts and targets.
- Browser: set 75%, reload and check restored value, play then pause;
  seek via slider to page 2, tap the 27 s note at reduced zoom. Browse
  manually to page 1 and tap the 2 s note, confirm still paused and
  resume manually. Check position, highlight, no underrun. Test both
  WAV and AAC, and existing general transport/diagnostics regressions.
- Physical Nemone: zoom out to fit more of the page; verify legibility,
  zoom persistence after reopening, touch notes during play and pause,
  use manual page selection before seeking backwards. Unrelated private
  song's display-only score must not move playback.

### v0.0.23 responsive notation
- Unit: at widths 320, 720, 1100, zoom changes notes per staff
  monotonically while preserving full width; each cue is hit-tested
  accurately at each zoom/layout; resize preserves cue; tempo appears
  only for a matching demo.
- Chromium: score demo runner in AAC and WAV; check measured width,
  increased notes per staff at 75%, reload, paused note seeks in both
  directions, mixer tab catch-up and playback.
- Nemone: compare 100%, 75%, 50% in portrait and landscape; check
  legibility, full-width staffs, tempo, continuous audio and touch seek.

### v0.0.24 · experimental tempo and transposition

Follow the [regression matrix](TEMPO_PITCH_PREVIEW.md). Record the
direct-path graph before and after active processing, offline pitch and
boundary error, playback duration and peak PCM separately from browser RSS.
Physical acceptance requires listening and output timing measurements.

### v0.0.25 · compact header

Repeat the [rehearsal suite](TEMPO_PITCH_PREVIEW.md), including late return.
Run `python tests/run_score_first_browser.py --url URL` on a fresh diagnostic
server. Assert nine viewport sizes, keyboard disclosure, touch, lock
during playback, unchanged settings after tab changes, immediate disabling
of Prepare again during a delayed final POST, re-preparation on the first
enabled click, and independent mix and zoom in five browser contexts.
Use distinct report folders for repeated campaigns to stay under the
100-report server limit. See [measurements](VALIDATION_025.md) for
sampling windows, command arguments, platform differences and open gates.

## 0.0.26 regression procedure

Use [isolated Windows commands](VALIDATION_026.md) and the
[origin matrix and deferred physical checks](AUDIT_026.md).
Analyze each report directory separately and keep intentional error
injection and partial checkpoints distinct from completed playback.

## #10 - A/B

See [0.0.27 evidence](VALIDATION_027.md). Exercise invalid marks and
frame rounding, end boundary, paused seek, repeated wrap, commands in
flight, song replacement, network loss and Stop. On a muted loopback
test server with generated smooth blocks and the public score run
python tests/run_loop_browser.py --url $url where $url ends in /blocks.html.
The test-only parallel meter receives the final node and emits silence.
Measure frame indices only. Report digital gaps separately from device
listening. Confirm subsequent ordinary playback, mix, routing, score and
resource limits with the existing suite. No physical test while unattended.

## 0.0.28 quick loop

Run tests/run_loop_browser.py against the isolated demo and smooth fixtures. Check automatic B activation, toggle twice before Play, paused note editing, clear, network cancellation and score returns. Check touch at 960x600 without opening the menu.

## 0.0.29 - visible score marks

In the linked demo, select A then a note before Play. Verify unchanged sheet position, visible A, then B, zoom and clear. Repeat in WAV and AAC with and without DSP.

## 0.0.30 - Start at A

Run npm test for invalid positions and a 6.25 s start through natural end. Run run_loop_browser.py for touch selection at 4 s, silent preview, 16 first offsets and progression beyond 5 s in WAV at unity and AAC at 125% with +3 semitones. Repeat on Android.

## 0.0.31 - Direct selection

Run npm test and run_loop_browser.py for empty, A-only, moved B, invalid range, repeated marks, earlier A, pause edits, playing seek and Stop followed by preparation. Check WAV and AAC. Repeat on an Android tablet in both orientations.

## 0.0.32 - Automatic preparation after Stop

Exercise Stop during playback and pause, retained A/B, no new sources and a delayed report upload in the loop and score-first browser suites.

## 0.0.33 - Collective start prototype

Follow [the two group matrices](COLLECTIVE_START.md). Run npm test, Python unittest discovery, mixed Chrome, individual block, loop, score, adaptive and DSP checks. Check authorization, roster, duplicate and stale messages, clock expiry, lost ACK, delays, disarm, processor cleanup, and absence of implicit starts. Count every aborted launch as unsuccessful.

## 0.0.34 - Conditional score acceptance

Use a clean test checkout with FFmpeg, Chrome and Playwright. From practice
generate only the synthetic blocks and public demo, then run the loopback
diagnostic server. Run the browser commands in another terminal with URL
set to the local blocks.html page.

```sh
python tools/generate_block_fixtures.py --mode smooth --seconds 30
python tools/generate_m4a_blocks.py --seconds 30
python tools/prepare_score_demo.py
python tools/diagnostic_server.py --bind 127.0.0.1 --port 18034
# In the second terminal
URL=http://127.0.0.1:18034/blocks.html
python tests/run_conditional_score_browser.py --url "$URL"
python tests/run_score_first_browser.py --url "$URL"
python tests/run_loop_browser.py --url "$URL"
for fmt in wav m4a; do
  python tests/run_block_browser.py --url "$URL" --channel chrome --format "$fmt"
  python tests/run_score_browser.py --url "$URL" --channel chrome --format "$fmt"
done
```

Check schema versions 1 and 2 at 390 x 844, reload, demo-to-mixer navigation,
keyboard isolation, zero demo requests, rejected association, failed notation
import and image error. Verify demo navigation, zoom and follow, numeric A/B
without a score and note A/B with the demo. Report the existing end-of-score
highlight assertion separately and keep it enabled.

## Protected player 0.0.36

Run npm test and Python discovery. With the synthetic block server on loopback,
run python tests/run_master_browser.py --url http://127.0.0.1:18034/blocks.html
and optionally pass --synthetic with a fresh directory from preprocess_song.py
--full-song --apply-common-gain on an 11 s mono 500 Hz sine at 48 kHz made
by FFmpeg lavfi sine with default amplitude. Expect unity in both formats,
linked overload at +6, working reset and mute, and -30.1 with a bad digest.
Check first-frame and boundary impulses at both rates. Compare Chrome handler
time to 128 frames, keeping offline throughput separate from wall times.
Repeat bypass, DSP, block outages, score, loop and loaded group tests.
Check physical latency, secure tablet support, listening and sustained CPU
on target hardware before acceptance.

## Library 0.0.37

Run python -m unittest discover -s tests -p test_library.py and
python tests/run_library_browser.py SYNTHETIC with the existing dual-format
tone directory from the protected player plan. Check two eligible entries,
invalid folder rejection, protected audio, separate labels, verified and
legacy levels and reload after a publisher edit. Use no purchased content.

## Practice 0.0.40 targeted verification

From practice/, use python -B -m unittest discover -s tests -p with each
of test_archive.py, test_nextcloud.py and 'test*library.py'. Check
test_group.py with -k advertised_version and node --test tests/version.test.js.
Use only generated inputs. For a short manual browser smoke, package a
verified synthetic dual-format entry, serve that catalogue via isolated
authenticated test TLS, select it in muted Chrome and observe 202 then 200,
Ready, Protected, unity master and active meters. Stop playback. Restart
with the same private cache and confirm metadata authorization without a
second archive. Test a denied metadata request. Preserve existing evidence
for unchanged engine, preprocessor and device behavior.

## 0.0.41 targeted smoke

With FFmpeg and FFprobe, run python tests/prepare_compact_smoke.py NEW_TEMP_DIR
then python tests/run_compact_browser.py SAME_TEMP_DIR with Playwright and
Chrome. Use only generated tones. Check 9/17/69 ZIP members and 2/6/32 WAV
fetches and decodes. Run test_nextcloud.py for simulated HTTPS cold/warm,
denial and explicit retry.

Physical PC and Android follow-up on an authorized private test origin only

1. Use Chrome with a trusted certificate. Check secure context, protected
   output and a silent Ready state. Start with headphones at low volume.
2. Open a three-track fixture. Play, move PAN by keyboard on PC and by touch
   on Android, reset to centre, check mute, solo, faders, A/B, pause and stop.
3. Reload, check saved controls and cleared solo. Return to Library, switch
   production and verify isolation. Rotate Android and check score zoom and
   loop marks separately with the existing associated demo.
