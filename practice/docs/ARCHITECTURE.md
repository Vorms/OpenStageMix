# Architecture

Phase 0 runs inside a browser served by a static HTTP server.
Local File -> decodeAudioData -> synchronized AudioBufferSourceNode ->
per-track GainNode -> shared output. Start uses one AudioContext timestamp
and offset for all tracks. Channel gains are independent of track count.
Solo does not amplify. Stop/restart creates fresh sources.

Full decoding provides a reference for later chunked playback. Float32
PCM memory is frames × channels × 4 bytes plus decoder/browser overhead.
A temporary validation button fetches the three bundled M4A fixtures over HTTP
from the same static server and passes them through the regular File/decode path.
Two temporary device-load buttons use the same path for generated WAV fixtures.
The loader reports elapsed acquisition/decode time; the memory guardrails
and audio engine scheduling/gain policy are unchanged. A bounded local log and
read-only playback monitor observe decoded metadata, context state and source
lifetime. Optional engine diagnostics attach a parallel mono analyser to the
post-gain signals; the existing gain-to-destination connections are preserved.
The analyser output is not connected, so it does not feed the speakers.
No Nextcloud credentials, live network audio, scores, or server state in this phase.
Later phases may share song metadata, timing maps, channel IDs, test data
and protocol definitions with OpenStageMix live monitoring, NOT necessarily
the same real-time audio engine (browser vs Linux/ESP32).

## Approved Phase 1 isolated experiment: block playback

A separate `blocks.html` page and BlockEngine use a 48 kHz AudioContext,
16 persistent track gains with the reference gain law, and pre-split mono
WAV fixtures. No change to the reference Engine or its limits. The loader
downloads one track file at a time within a five-second block and validates
exact byte size and decoded sample grid. A maximum of two block reservations
includes scheduled nodes and a block being decoded. The first two blocks
are prebuffered; after all source onended events for the oldest block, the
next block loads. Its absolute schedule is origin + block_index * 5 seconds;
no per-block clock reset or accumulated timer drift. Source nodes are
disconnected on end or stop. Each run has an AbortController; a new run
cannot begin until a previous in-flight decode settles.

The safety deadline is 50 ms before the next unscheduled block. A late block,
bad format or network failure stops the run and logs the cause. A foreground
250 ms UI watchdog flags an unscheduled deadline; it does not drive playback.
Background timer throttling and delayed onended callbacks can cause failure,
which must be detected rather than hidden. Full-buffer browser GC is not
deterministic; reservation counts are application-level bounds, not heap or
process memory. At 16 mono tracks, two 5s blocks reserve 29.30 MiB PCM and
each individual encoded WAV is about 0.46 MiB. Aggregate WAV network data
rate for real-time replenishment is 1.536 MB/s (12.288 Mbit/s), before
protocol overhead. This is a fixture experiment, not general streaming.

### Block acquisition observations

An opt-in BlockLoadDiagnostics observer uses performance.now() (wall-clock
milliseconds, not audio-clock seconds). It records response-header wait,
body-read time and decode promise duration per sequential track, block totals
and effective application payload rate. Validation and UI/log overhead remain
in the end-to-end elapsed time; the measurements do not isolate Wi-Fi,
decoder CPU or garbage collection. An abort listener reports the current
track/phase immediately, including non-abortable decoding, and is removed
when loading settles. It retains no audio payload. Scheduler errors now
show the measured lead and existing 50 ms minimum; deadline decisions and
two-block reservations are unchanged. The browser page enables diagnostics;
other loader callers may omit the observer. Log rendering itself can affect
main-thread timing; no performance improvement is claimed.

### Approved AAC-LC fixture comparison

WAV remains the default fixture selection. The shared sequential acquisition
helper retains WAV's exact size/grid checks and the diagnostic observer.
The experimental AAC loader validates encoded size (at most 256 KiB per file,
before allocation when Content-Length is supplied), requests a separate
alignment probe during first prebuffer, and checks two known energy centroids
against a strict <1 ms tolerance. FFmpeg generates AAC-LC blocks with exactly
640 intentional tail samples appended to each 240000-sample source block.
The loader requires 240640 decoded mono frames at 48 kHz, verifies the
probe first, and copies only the original 240000 samples to a new buffer.
It does not infer or remove unknown leading priming, or support generic M4A.
A codec-specific length or alignment mismatch stops the run. The extra
decoded buffer/copy/probe are transient allocations beyond the unchanged
29.30 MiB logical reservation; browser process memory is not measured.
The clock, scheduled source grid and mixer are unchanged. Independent
compression can introduce seam artifacts despite a correct sample grid.

### Offline stem import (approved v0.0.4)
The independent Python CLI `tools/preprocess_song.py` composes an
AudioConverter (probe/decode/resample), FixtureWriter (fixed-grid WAV chunks,
reuse existing AAC encoder/probe), and Preprocessor (validation, staging,
manifest). Decode complete stems to temporary mono PCM16/48 kHz raw files,
one stem at a time; read only one five-second PCM block at a time. Reject
unequal decoded lengths; the operator supplies the source alignment and
explicitly permits stereo averaging. Same common crop/pad at the selected
test duration, and silent slots to reach 16 tracks. Publish a local bundle
only after successful processing; no remote access or source modification.
The manifest is operator-facing metadata, not a browser contract yet.
The existing two fixed fixture paths and player engine remain unchanged;
operator activation keeps baseline fixtures separately.

### Local diagnostic report experiment (v0.0.5)
The block UI wraps the existing loader with an optional full-buffer PCM
observer and uses the existing EngineDiagnostics parallel mono analyser.
No changes to BlockEngine, decoding, scheduling, gain policy or logical
reservation. The UI samples the analyser approximately once per second
while playing, disconnects it at stop/end, and records completed track
control actions, gain targets and observed values, and context transitions.
The existing display is bounded; a separate capped per-run archive tracks
dropped lines and survives display clearing. Explicit submission only after
a run is inactive and pending decode has settled. A dependency-free Python
HTTP server serves the same tree plus same-origin POST /api/diagnostics;
it validates bounded JSON and saves a uniquely named private file outside
the repository, with a server UTC timestamp and receipt ID. No read API,
no automatic submission, authentication or TLS; trusted LAN testing only.

### Source-provided labels (v0.0.6)
Preprocessor schema 2 maintains the exact basename plus exact stem and
number; silent slots have no source filename. The root manifest and
per-format directory copies are identical, staged with their corresponding
audio. The block UI loads only the selected format's metadata before
playback and validates exact ordered slots and fixed grid. Schema 1
remains supported without invented extensions. Missing/invalid metadata
results in visible numbered controls. The player never classifies audio,
reorders slots, or changes routing; private label text is not included
in diagnostic logs. Directory activation must preserve audio/manifest
identity (verify file sets and SHA-256 when attaching legacy metadata).

### Full prepared duration and pause (v0.0.7)

The manifest's validated block count (2–120), exact source and played frame
counts determine the default prepared duration. Full-song import chooses the
grid from the first decoded stem and rejects unequal subsequent lengths or
sources greater than 600 seconds; only the final grid interval is padded
(minimum two blocks). The UI never downloads the complete source.

PauseTransport owns the asynchronous suspend/resume transition outside
BlockEngine. AudioContext.currentTime, in seconds, is the sole playback clock.
Suspension freezes already scheduled nodes, gain state and watchdog deadlines;
an in-flight load may finish, within the existing two-block reservation limit.
No new sources are created by the transport. Stop cancels the run and Play
cannot start another run while a context transition is pending. Diagnostics
are collected in memory independently of the collapsed display.

### Autonomous startup and automatic reports (v0.0.8)

AutomaticBlockLoader observes monotonic milliseconds for the first actual
decoded block. It selects WAV at <=2500 ms, otherwise tries matched AAC
with the existing probe; a failed alternate can retry WAV. The selected
format is fixed. BlockEngine accepts an initial capacity callback after
its first reservation (2–4 blocks, bounded by song length), and schedules
the accepted sources on the original audio grid. No additional decoded
block references are retained across a fallback. Logical reservation is
not the browser heap; transient decoding allocations may be higher.

ReportQueue retains at most four reports in per-origin localStorage and
uses stable random client/run/report IDs. Start and periodic checkpoint
summaries are small; final reports include the retained full log. Startup
and checkpoint submission only begins with a full idle prebuffer near
the beginning of a block; timeout 2 s. Final transfer/retry can run idle.
Server records observed request IP, saves atomically and returns the same
receipt for an identical report ID/payload. No authenticated identity,
administration API or new dependencies. Storage eviction or shutdown
can prevent delivery.

### Offline diagnostic analysis

`tools/analyze_logs.py` reads the existing private JSON envelope. ReportReader
bounds input and groups client/run IDs privately; RunAnalyzer extracts only
known numeric fields and enums. Block owns per-attempt measurement state
and only accepted blocks contribute to timing distributions; interrupted
loads and startup fallback are separately identified. No changes to the
browser, telemetry transport, or audio scheduler. Outputs are compact,
privacy-minimized text or JSON for local automation and future administrator
analytics. Nearest-rank P50/P95/P99 are empirical, with sample count.

### Bounded HTTP acquisition experiment (v0.0.9)

TestConfig parses an explicit engineering URL and validates only enumerated
settings. Serial acquisition remains the default. Parallel block loader
acquires one bounded batch, with a shared cancellation signal for sibling
requests, then decodes sequentially in slot order. The block reservation
is retained until all pending siblings settle. Encoded payload is bounded
per response and per batch; actual transient browser allocations may
exceed logical payload. BlockLoadDiagnostics maintains per-track phases
and distinguishes summed HTTP service time from batch wall-clock time.
The first block still drives selection; initial capacity remains fixed.
Preparation progress counts accepted blocks/decoded tracks; before the
initial target is known it is indeterminate. Playback clock is unchanged.


### Navigation increment (v0.0.10)

BlockEngine owns an explicit timeline segment per seek. The old segment is
aborted and its scheduled sources disconnected; new reservation waits for
any outstanding non-abortable decode and checks segment identity afterward.
Successive seeks supersede the previous segment and Stop clears it. Rebuild
uses the existing chosen loader and capacity. For position P on the 48 kHz
grid, first index is floor(P/5); first source offset is P minus 5*index.
The new origin is current audio clock + 150 ms minus P; later blocks retain
the common grid. The watchdog uses the segment's next unscheduled index,
not a cumulative count. Persistent track gains and externally owned
PauseTransport are not replaced. A seek never resumes a suspended context;
the UI disables seek during the initial format selection and during an
asynchronous pause/resume transition. Logical PCM cap remains unchanged.
The current implementation re-fetches rather than caches blocks.

Elapsed snapshots report current position (including backward seeks and
stopped/error position), not maximum reached position. A distinct set
counts fully played blocks; partial first blocks and skipped blocks do
not count. A seek counter distinguishes navigation from endurance. The
analyzer's existing per-index retained timing remains limited for repeated
seeks. Automatic report collection and engineering overrides are retained.

### Network resilience increment (v0.0.11)

http-recovery.js owns typed transient acquisition errors, an AbortSignal
attempt deadline and cancellation-aware delay. Both sequential and parallel
fixture acquisition can opt into the policy; application callers do so.
Native Fetch cancellation terminates headers/body and retries await
settlement; no decoded retry or orphan request. AAC probe uses the same
HTTP policy but remains serial and retains validation. The outer startup
budget and playback audio-clock watchdog still take precedence.
Successful track phase measurements omit failed attempts, while elapsed
batch time includes retry and delay. Counters are independent of text
retention.

BlockEngine shares the seek/recovery segment-rebuild path. The restart
position is the sample-grid floor of the current position capped by the
next unscheduled block boundary (or the partial-segment origin). This
prevents skipping audio even if main-thread watchdog delivery is late.
A failed rebuild may retry once more within the two-per-session cap.
All old sources disconnect; pending decodes must settle before new PCM
reservation. Backoff is abortable, 0.5 s then 5 s by default. Existing
transport retains pause state and gains; no AudioContext resume from
recovery. Stop or user seek supersedes the segment. State is buffering
with explicit recovery rebuild kind; UI reports progress and permits
pause/resume and cancellation. Permanent errors remain terminal.

### Recovery budget rearming (v0.0.12)

RecoveryBudget separates incident attempt count from BlockEngine cumulative
attempts/recoveries. It retains a bounded queue (six entries) of monotonic
wall-clock attempt timestamps in a sliding 60-second window, and grants a
maximum of two attempts per consecutive incident. The stable interval starts
at the scheduled audible start of each rebuilt segment and advances only
while the shared audio context is running. Observe caps the clock by the
next scheduled-grid boundary, so time beyond unplayed audio cannot count.
Pause freezes audio-clock time; seek/rebuild invalidates the current interval,
and HTTP retry while running starts a new interval. After three stable audio
seconds, incident attempts reset but the rolling window and cumulative
diagnostics are not reset. Delay is based on incident attempt number. Stop
and seek continue to supersede recovery without refunding attempts.

### Network wait and scheduled-tail preservation (v0.0.13)

The block UI injects the availability probe into BlockEngine; callers
without a probe retain the old direct-rebuild behavior for isolation.
NetworkWindow owns the bounded wall-clock signal and probe cadence
(30 s / 2 s / 1 s per native HEAD probe). Segment abort also cancels
the probe. Once the initial transient failure settles, discard only
unscheduled/partial reservations and rewind next to nextScheduled.
Do not stop already scheduled sources. BlockEngine snapshots clamp
position to the scheduled grid even if the audio clock runs beyond it.
Watchdog with probe enabled waits until the grid boundary; if active
load is still pending at exhaustion, abort its segment and await settle.
When the server responds and the missing block fits before the existing
50 ms scheduling threshold, schedule with unchanged origin. Otherwise
allow old audio to drain and rebuild from the exact boundary. No
simultaneous duplicate loader; all new loads observe the incident signal.
RecoveryBudget is consumed only for reconstruction, not availability
checks or a seamless continuation. One incident deadline is shared
across failed rebuilds; terminal error on expiry or budget exhaustion.
No adaptive capacity/parallelism changes. Native Fetch and foreground
clock/watchdog assumptions remain; process memory is not measured.

### Connectivity instrumentation and explicit reconnect (v0.0.14)

Supersedes the v0.0.13 timing/probe policy: NetworkWindow now uses 60 s,
2 s cadence and 3 s native probe timeout. ConnectivityTrace owns bounded
structured observations (256 probes, 128 browser events) separate from log
truncation. HEAD/GET alternate; no concurrent probes or audio downloads
during failed checks. The fixed three-byte GET body distinguishes an HTTP
success from an unexpected payload. Query parameters contain only run
pseudonym and sequence. DiagnosticHandler records private journal receipts
before responding (best effort, bounded at two 1 MiB files). Analyzer joins
on run/sequence/method without exposing identifiers. Local wall-clock times
are recorded, not assumed synchronized.

A terminal timed-out/refused network run is explicitly reconnectable.
BlockEngine retains the exact clamped position, gains, selected loader,
capacity, rolling budget and cumulative diagnostics. User reconnect resets
only per-incident attempts, allocates a fresh segment and waits for the
server before any reconstruction. Stop invalidates reconnect. A resumed
run supersedes its unsent final report; a later report supersedes an earlier
final for analysis. No change to audio source timeline or adaptive policy.

### Prepared transport and two-phase network deadline (v0.0.15)

BlockEngine.prepare() creates a bounded segment and decodes its initial
target without resuming the context or constructing BufferSources.
State ready owns those decoded blocks. playPrepared() invokes resume in
the user's gesture, then schedules the same buffers on the common grid.
The original start() convenience remains for engine tests. Ready retains
PCM and mixer state, is not playback, and does not upload a final report.
Stop/end/error permit explicit re-preparation; configuration changes in
ready cancel that reserve before starting another. The normal page
prepares automatically after metadata. No hidden source playing or
autoplay-policy bypass. Reports expose preparedBeforePlay, preparationMs.

NetworkWindow has discovery (60 s), one reconstruction allowance (15 s
from first successful probe), and an absolute 75 s foreground limit.
New load signals use the active phase and absolute controller; the old
discovery deadline no longer interrupts a successful late discovery.
Neither probe retries nor rebuild retries renew the allowance. The
reconstruction counters distinguish two deadline types. A suspended
context with insufficient scheduled lead rebuilds at its actual clamped
frame, not an unplayed future boundary; no implicit resume. Same PCM
bound and recovery budget as v0.0.14.

Planned stereo routing is a separate output-graph change after acceptance,
not an alteration to decoded block format or timing.

### Per-track stereo output assignment (v0.0.16)

TrackOutputRouter owns a single stereo ChannelMergerNode and two mono
branch GainNodes per track, downstream of the existing effective mono
gain. Both branches connect to explicit merger inputs (0 left, 1 right).
Centre coefficients [1,1], Left [1,0], Right [0,1]; no equal-power centre
attenuation or gain boost. The old per-track level/normalization and
mute/solo law is untouched; default centre preserves nominal channel
amplitude. Only routing AudioParams change, with 5 ms smoothing when
the context is running, immediate values when suspended. A device
declared mono (or lacking a merger) uses the direct gain-to-destination
path. Physical downstream OS/channel mapping is not controlled.

The router lives as long as the BlockEngine; segment rebuilds only
replace BufferSourceNodes and do not recreate gains, merger or routes.
Disposal disconnects the graph. Snapshot captures bounded route enum
array; analyzer allowlists it. Optional diagnostic mono probe remains
attached before the routing branches. Mono buffers, single clock,
scheduling and HTTP/recovery policy are unchanged. Additional audio
graph CPU and allocations are separate from logical decoded PCM.

### Adaptive buffer policy (v0.0.17)

AdaptiveBuffer is a deterministic hysteresis controller using block
preparation wall duration (HTTP + decoding + processing) and scheduling
lead measured against the audio clock. Startup uses AutomaticBlockLoader's
existing first-block target. Raise one step for load >=3000 ms or lead
<1500 ms, and once per network incident. Lower one step only after >=12
consecutive fast loads (<=2000 ms, lead >=3000 ms) over >=60 audio seconds.
Pause, seek, retry and recovery invalidate stability. Max target=min(4,
song block count). Fixed configurations never adapt. No changes to codec
selection or HTTP batch size within a run.

Target and effective reservation ceiling are separate: while shrinking,
ceiling=max(target, currently reserved blocks). Existing scheduled
sources are never stopped for this decision. Pump waits for natural
release before allocating below the new target. Growth raises the
ceiling and permits the same single pump to fill it. New recovery segments
use the target and the previously approved 60+15 s deadlines. Telemetry
retains counts and last 32 safe decisions, even after text log truncation.
No guarantee of recovery if sustained transfer/decoding exceeds media
duration; background timer behavior and actual CPU/memory remain untested.

### Musician diagnostics visibility (v0.0.18)

The block application hides its diagnostic DOM panel unless an explicit
engineering format and a single debug=1 parameter are present. No technical
panel rendering or optional PCM probes in default mode. ReportLog, ReportQueue,
connectivity evidence and automatic report delivery remain independent of UI
visibility; hiding or clearing the display cannot discard archived evidence.
Debug is a presentation switch, not an authorization boundary. The Phase 0
local-file diagnostic page remains an engineering-only proof of concept.

### Independent score display (v0.0.19)

ScoreViewer is a separate presentation controller, mounted by score-app.js.
It has no references to the AudioContext, block engine, clock, diagnostics,
transport, or loaders. User-selected pages are same-origin fixed assets;
there is no arbitrary URL or file upload. The PDF is a source/download
artifact; the reader displays its two pre-rendered 1440x840 PNG pages.
No PDF runtime on Android. A page is requested only on open or navigation
and the DOM retains at most one page image (not a browser process-memory
guarantee). Zoom is bounded to 100/125/150/200%; stale load/error events
are ignored; a page error is local and explicitly retryable. The audio
engine, format policy, recovery behavior and diagnostic schema are frozen.
The public-domain score is only a display fixture, not the selected song's
sheet music or a timing map.

### Score timing and isolated fixture selection (v0.0.20)

The existing UI reads BlockEngine.check().elapsed; the viewer receives only
this read-only number in seconds through the existing 250 ms refresh.
No animation clock or extra polling, no calls into the engine by ScoreViewer.
The generated map uses integer source samples at 48000 Hz, half-open note
intervals and normalized top-left page rectangles. Binary search selects
the cue; DOM changes only when it changes. Page and zoom are bounded.
At normal zoom the highlight overlays the correct image geometry; at larger
zoom horizontal scrolling keeps it in view. After the 48 s music ends no
cue exists. The physical timing precision remains to be measured; display
updates are not sample-accurate and can lag due to UI scheduling/image loads.

The demo selection redirects only known fixture requests to its own local
directory; validate manifest duration and source slots before association.
No change to engine, codec, fixture loading algorithms or recovery policy.
Normal song fixtures are not redirected. No automatic score inference.
ScoreActivity retains at most 64 allowlisted events with musical seconds
and cumulative counts; no extra upload, no personal names or asset paths.

### Presentation tabs (v0.0.21)

PracticeTabs owns selected panel and presentation-only fullscreen
state. It delegates visibility to ScoreViewer and toggles the mixer
panel's hidden attribute; does not replace track elements or access
transport or engine. The score starts visible, with one page image
loaded at initial mount. When hidden it updates only the cue reference;
page loading and highlight rendering resume on selection. The common
header remains outside both panels. Native fullscreen is feature-
detected with expanded-layout fallback on rejection.

### Score hit testing and local zoom (v0.0.22)

ScoreViewer owns the session zoom and persists only an allowlisted
integer percentage. The viewport-relative pointer is normalized via
the current image's bounding client rectangle; only a hit in a mapped
note rectangle on that page yields a cue. The target is cue.start divided
by the map sample rate, never a position inferred from a raw pixel ratio
of playback length. A callback asks the existing application-level seek
handler to invoke BlockEngine.seek; transport eligibility is checked
against the current engine snapshot, and follow/pause remain independent.
The engine, scheduler and network code are unchanged. The diagnostic
allowlist now includes seek events and compact zoom values.

### Responsive notation (v0.0.23)

The offline generator exports pitch steps and durations from the existing
public-domain fixture, plus the known tempo and a small clef crop from
the CC0 engraving. The browser calculates note columns from measured
usable width and scaled glyph spacing, and visible rows from available
height. A single local vector image is generated on layout changes;
no external font, score library or additional audio requests are needed.
Resize events are coalesced; each resize or zoom preserves the active
cue when following. Hit testing and highlighting share the same geometry
and independent sample-based timing map. Legacy score diagnostic page
values refer to the source PDF page of the first displayed note (seek
records the selected cue's page). The source PDF is unchanged.

### Optional rehearsal path

The [tempo and pitch experiment](TEMPO_PITCH_PREVIEW.md) keeps sample-grid
offsets in source time and recovery deadlines in AudioContext time. One
optional linked stereo processor follows the persistent routing merger.
The neutral path connects directly without loading the DSP module. No
per-track time stretcher or full-song PCM allocation is introduced.

### v0.0.25 · presentation boundaries

The [consolidation review](CONSOLIDATION_025.md) traces the six baseline
commits and distinguishes existing components from proposed interfaces.
The composition root reads the mixer snapshot and locks the settings
panel. The panel owns the settings, and the score owns its BPM rendering.
After starting an eligible report upload, refresh reads the current
pending flag before enabling Prepare again or Reconnect. There is no
change to network eligibility, retries, scheduling or the processing graph.

## 0.0.26 boundary

[Signal path, clock and deployment design](AUDIT_026.md) documents the
unchanged engine. Only the synthetic test imports the standalone HTTPS
policy. This avoids enabling a proxy trust path without a TLS boundary.

## Practice 0.0.27 - transport extension (#10)

loop-panel owns two local draft fields and a one-tap selection mode.
Changing the song manifest clears the draft. The existing score hit test
passes source seconds to the app. Returning false for a mark prevents a
false seek event. No UI timer schedules music.

BlockEngine.setLoop({a,b}) validates with loopRange in source seconds,
freezes the rounded range and arms an idle prepared song or rebuilds at A.
setLoop(null) releases the range and uses the existing seek path from
elapsed position to replace sources that already have a scheduled cutoff.
Manual seek inside keeps B. Seek to B or beyond, or before A, exits.
Stop deactivates and aborts outstanding work. Suspension freezes the same
context. Re-enabling while recovering is refused. Disabling while waiting
lets recovery finish without another wrap. Stop wins over any late callback.

The last eligible block index is ceil(B/5)-1. Source offsets and the
common stop at run start + B/rate use the same mapping as ordinary seek.
No source begins at B. The final source event waits for the existing
bus delay on the audio clock before initiating a rebuild. The timeout
only polls for tail completion. WSOLA grain overlap can extend the measured
output envelope slightly. Elapsed time is clamped at B. A partial block
does not count as a completed endurance block. Each return cancels the
old run and waits for pending work before reserving the next bounded set.
Rebuilding avoids a second concurrent graph or a passage cache. It costs
the existing startup lead, loading, dispatch and any new DSP priming.
No changes to the recovery budget, adaptive targets, codecs or worklet.

## 0.0.28 quick loop

The panel keeps the score selection mode separate from the positions menu. Committing B calls the existing setLoop command. The pause flag permits edits. No new audio state or clock.

## 0.0.29 - visible score marks

ScoreViewer projects local draft marks through the existing cue and layout mapping. The overlays ignore pointer events. Selecting a mark leaves transport time unchanged.

## 0.0.30 - Start at A

The panel supplies source seconds for a standalone A. The ready view previews that position without changing the audio clock. On Play, a nonzero start uses the existing seek rebuild before scheduling any source. An active loop takes precedence. A disabled pair supplies no start override.

## 0.0.31 - Direct selection

The view dispatches note events by transport state. Score marks use source seconds and the existing loopRange validator. A stopped selection stays local until preparation. Pause uses the existing seek and loop operations with the context suspended. No scheduler or DSP changes.

## 0.0.32 - Automatic preparation after Stop

The UI requests a single preparation after queuing the final report. The existing idle gate waits for upload settlement before loading. No audio engine changes.

## 0.0.33 - Collective start prototype

[Group protocol and clock mapping](COLLECTIVE_START.md) are isolated from the individual path. Only group preparation and the optional absolute first-source deadline extend the engine. The prepared run owns the existing bus until Stop or failure. No change to the DSP algorithm.

## 0.0.34 - Score association boundary

The initial HTML selects Mixeur. The lightweight score-mode module handles
demo selection, metadata checks and bounded event counters without loading
the cue map. Only a matching isolated demo can dynamically import the viewer
and notation. Presentation failure detaches the viewer and returns to Mixeur.
Audio preparation never waits for that import.

A future score link must be explicit, scoped to the same validated song
identity and revision, and checked for resource availability and compatible
timing before enabling follow or note seeking. Clear the prior association
before switching songs. Absent or invalid links leave the mixer available.
There is no filename inference, general link schema or importer in this stage.

## Protected output 0.0.36

Both pages feed one manual Master followed by one terminal AudioWorklet.
Block playback routes mono stems to L, both or R before optional DSP.
The dry path skips pitch processing but always uses the same protected sink.
Local files retain native mono/stereo mixing. Engine probes are upstream
diagnostics. Only the terminal processor supplies output meter values.
No source clock, block size, DSP compensation or collective deadline changes.

For slider x through 0.5, amplitude is (2x)^3. Above it the gain in dB is
12(x - 0.5). Mute and solo gate channels without redistribution. Changed
parameters ramp linearly over 5 ms during playback. The linked limiter uses
the larger absolute sample to constrain both channels to -2 dBFS immediately.
It holds for 10 ms then releases with a 100 ms time constant. It stores no
future audio. The state survives block boundaries and transport operations.
Packets at about 20 Hz carry peaks, energy and minimum gain. RMS spans up
to six packets and peak hold lasts one second. A fault disconnects output.
No insecure, unsupported or unprotected fallback is provided.

### Private activation

The trusted operator verifies the complete 0.0.35 bundle fingerprint offline,
including media, then serves that immutable tree at fixtures/<bundle>/ on
the same origin. In a private copy of blocks.html only, set the content of
the practice-activation meta element to a JSON object with four lowercase
64-digit hex strings. Use bundle for the verified bundle_sha256, analysis
for the SHA-256 of raw audio-analysis.json bytes, wav for blocks/manifest.json
and m4a for blocks-m4a/manifest.json. Use single quotes around the attribute.
Never commit the descriptor, media or sidecar. Replace the revision atomically
and reload the page for each change. The browser checks pinned metadata and
all eligible manifests, without rehashing streamed audio. Mutable storage
breaks this trust model. A missing or mismatched proof cannot grant unity.
The applied scalar is checked for consistency and never enters the signal path.

## Local library 0.0.37

Keep imports, working exports, publisher-controlled local copies and temporary
server snapshots separate. Publish completed directories atomically while
stopped. Use only local private storage with no concurrent writers or remote
mounts. At startup the adapter copies expected grid files into a fresh process
cache, checks schema, sizes and manifest copies, recomputes the 0.0.35
fingerprint and checks any trusted sidecar pin. Allow space for one extra
library copy. Unpinned structural checks cannot detect same-size corruption.
The server uses UUID and per-start opaque revision routes, a fixed file map,
no directory listings and no request logging. The existing player verifies
the injected descriptor. Restart for changes or revocation and reopen the
index. Diagnostics stay outside the served tree. No group mode or remote
storage in the adapter. Only the group protocol version literal advances.

## 0.0.40 transport boundary

A version-1 catalogue row can reference one immutable stored ZIP. The
archive SHA-256 authenticates bytes relative to the trusted publication.
The existing grid fingerprint and optional sidecar pin remain mandatory
when specified. Only the trusted manifest-derived paths are materialized.
One private worker prepares a cold revision while the same-origin page
polls. Other selections wait for that job. The pinned connection streams
128 KiB or smaller chunks. The archive is discarded after extraction.
The complete grid is checked before the final authenticated publication
check and same-volume cache rename. Staging has no browser route.

Nextcloud discovery and before-publication checks use two metadata reads
each. Browser handoff after a 202 triggers another live two-read page
authorization. A direct cold activation uses five GETs including the ZIP.
A complete cold browser visit normally uses seven. A fresh process with a
verified warm cache uses four and no media GETs. Active media routes retain
the 0.0.39 session limits. No per-format activation or parallel downloader.

## Practice 0.0.41

Compact manifest 3 uses contiguous numbered tracks with unique ordered IDs,
N = source_track_count = length(tracks). Analysis 2 binds the same track_ids,
total_slots N, roles, reference gains, measurements and grid to the bundle.
The song pins analysis SHA-256. Each format manifest must match the grid.
Legacy published manifest 2 still uses 16 slots, including structural silence.
The ZIP contains both formats and the AAC probe. Playback requests a selected
format with N channels. All supplied tracks count, including quiet material.

For pan p in [-1,1], L = 1 - max(0,p), R = 1 + min(0,p). Centre is unity
on both branches, endpoints isolate one side. Smooth ramps, independent
faders, mute/solo and the downstream linked guard remain in the signal path.

Browser preferences v1 are origin-local, capped at 20 mixes and 65536
characters. Keys combine a source digest with production UUID. Only a
verified ready player restores controls. Legacy slots require identical bundle
hash. Stable compact IDs can retain level, mute and pan across revisions.
A changed bundle resets master to the verified reference. Solo is temporary.
Tempo and pitch keep their defaults. The existing score demo keeps its own
origin-local zoom. Library entries currently carry no linked score.
Last opened stores a local title and identity. Display uses the current
catalogue label and fresh link only. No auto-selection or playback. Nextcloud
checks publication again on activation. Clearing site data removes preferences.
Use separate browser profiles for shared devices.
