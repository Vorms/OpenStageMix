# Phase 0 requirements

| Item | Acceptance target | Status |
|---|---|---|
| Track count | 16 independent tracks | Logic tested; browser pending |
| Formats | WAV PCM and AAC in M4A, 44.1/48 kHz | Fixtures generated; browser pending |
| Alignment | Peak offset <1 ms | Pending browser integration |
| Long playback | 10 min, no drift or audible glitches | Pending device tests |
| Resources | CPU, PCM memory, peak process memory recorded | Pending |
| Platforms | Windows, Android, iOS/iPadOS, macOS | Initial functional success reported on Windows and one Android tablet; full device acceptance pending |

AAC priming and browser-specific decoding may change sample length; do not
silently pad or trim unverified inputs. Reject unequal decoded grids.
A shared start timestamp is necessary but is not an empirical proof of
synchronization. Track audio must be aligned at source.

## Phase 1 experiment acceptance targets (approved)

| Item | Target | Status |
|---|---|---|
| Block playback | 16 mono tracks, five-second blocks, 5 minutes | Short browser test passed in CI; PC/Nemone completion reported; 5-minute acceptance pending |
| Application PCM reservation | At most two blocks / 29.30 MiB at 48 kHz | Mock-node verified, actual device pending |
| Boundary continuity | Common clock; no audible gaps or underruns | Mock schedule and short completion reported; repeated physical continuity acceptance pending |
| Failure | Stop and report missing or late block | Unit tests; browser/device pending |
| Controls | Same independent level/mute/solo law | Unit tests; physical test pending |

Ten minutes follow five-minute validation. This is a separate proof of
concept; generic AAC/M4A imports, stereo, and Nextcloud are out of scope.
The maintainer approved the isolated AAC-LC fixture comparison below.

## Experimental AAC comparison acceptance

- Same 16 local fixture tracks, five-second engine blocks, 30 seconds first.
- Probe passes with each marker offset <48 frames at 48 kHz; unknown AAC
  priming, incorrect decoded format or missing files stops the test.
- Only the explicitly generated 640-frame trailing pad is discarded:
  engine receives exactly 240000 frames per track, two block reservations.
- Measure actual encoded bytes, fetch/decode durations and audible seam
  continuity against the same WAV set. Zero underruns and six blocks complete
  on each target device before longer endurance tests.
- No generic import, production codec compatibility or gapless acceptance
  is claimed solely from marker-probe or mock results.

## Offline preprocessor experiment (approved)
- Accept 1–16 local, pre-aligned WAV/M4A/FLAC/MP3 stems in explicit order or
  deterministic directory order. Reject ambiguous stream count, unsupported
  channels/files, duplicate paths, unequal decoded frame counts and existing
  output. Require explicit consent for stereo averaging.
- Emit 16 slots, mono PCM16/48 kHz, 240000 frames and 480044 bytes per WAV
  chunk; preserve continuous per-stem sample grid. Explicit test duration of
  30/300/600 seconds; report uniform crop/pad and silent extra slots.
- Optional AAC-LC generation must reuse the existing padding/probe procedure.
  Manifest reports source names, ordering, timing/grid, count and sizes;
  no absolute paths. No source rewrite, upload, or partial published bundle.
- Preserve both player engines, fixed paths and guardrails. Real musical
  listening/decoder results remain pending; no production import claim.

## Local diagnostic report acceptance (approved)
- Explicit button after stop/end/error; no uploads during playback.
  Preserve report on network/HTTP failure; a new run starts a new archive.
- Capture version, format, browser/platform, timing/context/final state and
  controls with optional full decoded PCM and post-gain probe statistics.
  No raw audio, user source file names, private URLs or report files in Git.
- Bound archive and report size/count; mark truncation; reject invalid,
  oversized and foreign-origin submissions; store files outside the public
  tree and return unique receipts only after saving.
- Preserve existing audio scheduling/gain/loader/PCM guardrails. Compare
  with observer disabled; browser/hardware playback remains separate.

## Source-provided track label acceptance (approved)
- Preprocessor records exact stem and basename in schema 2, with case,
  accents and input order preserved. Silent slots identify no source.
- Store identical manifest alongside each generated format; display only
  verified numbered slot metadata, not guessed instrument names.
- Accept legacy schema 1 exact labels; never infer missing extension.
  Missing/invalid format manifest falls back to numbering without blocking
  playback. Names remain private and are not sent in diagnostic reports.
- No audio changes, no deletion of silent slots, no new dependencies.

### Approved v0.0.7 scope

- Simplified block mixer; retain named tracks, version and explicit private
  report upload; diagnostic display closed by default.
- Full aligned source import up to 600 seconds, with no truncation and only
  grid padding; validated manifest determines available duration.
- Pause and resume without position reset, track gain reset or a new clock.
- Retain two-block memory cap and separate WAV/AAC validation.
- No seeking, tempo change, remote catalog or background playback guarantee.

### Approved v0.0.8 scope

- Choose format at first real block without musician input; reuse accepted block.
- Pair only identical prepared manifests; support either available single format.
- Fixed startup buffer target 2–4 blocks, based on measured preparation time.
- Automatically send bounded start/checkpoint/final reports, retry failed sends,
  record server-observed IP and origin-local client/run/report identifiers.
- Keep data private and report delivery limitations explicit. No authentication,
  score display, persistent mix, user activity dashboard or mid-song switching.

### Diagnostic analysis tooling (approved)

- Analyze reports locally without writing them, requiring network access,
  or sending raw report contents to an AI agent.
- Group modern reports by client/run, prefer final evidence, flag
  incomplete sessions and distinguish unconfirmed format choices.
- Calculate observed timing distributions with sample counts; do not
  infer missing measurements or treat interruption as failure.
- Bound scan size and anomaly output; redact raw logs, paths, addresses,
  identifiers and source metadata from the summary.
- Codex must run the analyzer before requesting detailed log evidence.

### Approved v0.0.9 experimental scope

- Only explicit engineering URLs may force format, capacity 2/3/4 and
  HTTP parallelism 1/2/4/8; defaults and limits remain safe.
- Normal client retains automatic format/initial capacity and serial
  download reference; no musician-facing technical choices.
- Bounded batches, strict single-decoder track order, cancellation of
  siblings and release before another block; no scheduler or AAC grid change.
- Show preparation progress before playback, independent of position.
- Report observed HTTP service vs wall time, concurrency and encoded batch
  payload; analyzer compares distinct runs.

### Approved v0.0.10 scope

See [field validation and acceptance per increment](V009_VALIDATION_V010_PLAN.md).
Seek/rebuild, bounded recovery and adaptive buffer/concurrency are now approved;
fixed five-second grid, existing gain/codec checks and four-block ceiling remain.

### Rehearsal preview acceptance

Require 50–125% tempo with pitch preserved, independent -6 to +6 semitones,
effective known BPM, linked stereo, score alignment, reset and no DSP
graph or DSP imports at 100% / 0. Preserve all original playback,
connectivity and memory requirements. Test on Windows and low-end Android
against the v0.0.23 tag before promotion. See [validation](TEMPO_PITCH_PREVIEW.md).

### v0.0.25 · score-first acceptance

Keep a whole 100% staff above the fold at 640×360 and 360×640 with
the rehearsal panel collapsed, no horizontal page overflow, a full-width
responsive score, visible settings, separate mixer and accessible playback
controls. At 960×600 fit at least three demo systems at 100%. Preserve
the bypass, audio scheduling, buffering, recovery, codec and stereo paths.
No live tuning, added buses, external controller or synchronization code.

## Validation scope for #9

Preserve the direct neutral graph, playback and HTTP defaults. Compare
muted, matched Windows samples. Reject ambiguous header sets in the isolated
HTTPS proof. Require authenticated trusted-device checks before any
deployment. See [acceptance evidence](VALIDATION_026.md).

## #10 - optional local A/B loop

Select finite original seconds in [0, duration] and require A < B after
48 kHz quantization. Minimum span is 0.1875 source seconds, one existing
150 ms startup lead at the fastest 1.25x rate. This is a usability floor,
not a claim of continuous repetition. Keep mark selection silent, keep
ordinary note navigation outside selection mode, preserve pause, release
old resources and measure the real repeat gap. Do not cache the passage
or change format, buffer, routing, recovery, clock or DSP policy.

## 0.0.28 quick loop

Allow four score taps to arm a valid range without starting a prepared song. Provide a green pressed A/B control with a check mark. Toggle without losing marks and keep manual positions and Clear accessible.

## 0.0.29 - visible score marks

Show the selected A immediately, including before Play and without a B. Keep both labels visible on their displayed score lines when repetition is off.

## 0.0.30 - Start at A

With B empty, a valid A selects the start while ready. The score and timeline preview A silently. Play starts all tracks together at A and playback ends normally.

## 0.0.31 - Direct selection

Linked scores use direct note selection while ready, stopped, ended or paused. Repeat A to clear, repeat B to remove the end, select before A to restart selection. Later notes replace B. Playback taps still seek. Keep numeric controls for audio-only songs.

## 0.0.32 - Automatic preparation after Stop

Stop during linked playback or pause must return to Play silently with the same marks. Stop during preparation or network recovery remains a cancellation.

## 0.0.33 - Collective start prototype

Issue #14 limits collective rehearsal to 2-8 locally armed members, one fixed synthetic six-block song, identical source frames and settings, independent local controls and a single future start. No late starts or replay. The target is <=50 ms scheduled and source spread. Individual <1 ms offline assertions remain unchanged. No physical phase synchronization claim.

## 0.0.34 - Conditional score display (#16)

Start on Mixeur for ordinary v1/v2 manifests and scoreless test fixtures.
Hide Partition from pointer and keyboard navigation and avoid requesting
demo assets. Keep numeric A/B controls, routing and transport available.
Only a single explicit Old 100th selection with matching isolated metadata
can activate the score. Failed notation leaves valid audio usable.
Discard the previous presentation on navigation or reload.

## Player 0.0.36

Require unity at midpoint regardless of populated slots, +6 dB maximum,
manual Master, visible stereo metering and persistent overload indication.
Never reapply a prepared scalar. Fail silent without protected mono or stereo
output. Preserve scheduling, PCM budgets, transport, group and DSP semantics.

## Individual discovery 0.0.37

Offer only explicitly published, complete schema-2 local entries. Reject
duplicate IDs, malformed or oversized metadata, unsafe paths and failed pins.
Open each selection in a fresh protected player without carrying a score over.

## Optional archive acceptance (0.0.40)

Retain anonymous/local and authenticated individual-file libraries. A
declared archive is authoritative for cold transfer. Reject unsafe paths,
ambiguous entries, links, extra/missing files, compression, encryption,
noncanonical headers, oversized input, corruption and quota violations.
Require a bounded classic ZIP_STORED (at most 2,147,483,647 bytes and
3,845 members) and validate the complete original bundle. No partial
publication or gain changes. Keep private cache across restarts, live
authorization before new Nextcloud activation, bounded status polling
intervals, operator cancellation and explicit cleanup without silent eviction.

## Individual practice 0.0.41

Accept 1 through 16 explicit compact tracks and retain strict legacy grids.
Allow named sibling productions and individual A/B. Require verified
activation for saved mixes and recheck Nextcloud even on cache hits.
Keep permissions, credentials, cache and audio outside browser preferences.
See ARCHITECTURE.md and the HTTPS entry point in README.md.
