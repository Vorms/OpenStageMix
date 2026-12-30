# Practice v0.0.25 · consolidation and extension boundaries

Scope: local preview. See issues [6](https://github.com/Vorms/OpenStageMix/issues/6),
[7](https://github.com/Vorms/OpenStageMix/issues/7) and the living
[backlog](https://github.com/Vorms/OpenStageMix/issues/8). The following
interfaces are design notes. No remote command handler, session service,
synchronization, gateway or protocol is installed.

## Review of the six v0.0.24 commits

| Commit | What to preserve | Review finding and disposition |
|---|---|---|
| 97fb1bb | Direct merger, unity sources and no worklet loading at rest | Graph instrumentation only. Keep the numerical offline checks and real-device runs separate. |
| a8644d2 | One linked stereo kernel, bounded ring storage, state across blocks | Sparse matching and interpolation need perceptual testing. No kernel or bus changes. |
| 4025e6b | Context-time deadlines, musical-time seeks and delay compensation | Rate factors and block boundaries are spread across scheduling, recovery and snapshot code. The engine owns the bus lifecycle including an asynchronous tail. Moving this logic would risk recovery behavior. Defer extraction pending dedicated timeline tests. |
| 3d15296 | Explicit preview, pre-play settings, no live changes | The composition root wrote viewer fields and called render, read router internals and owned form state. These dependencies are now removed from that boundary. |
| 4e7e9de | Browser CPU and sampled working sets | Add the maximum sampled CPU interval for comparison. This misses short audio-thread peaks. |
| d62d8e3 | Physical and browser evidence | Distinguish the local implementation from the remote v0.0.23 branch, and USB from Wi-Fi. |

## Changes in this version

* The native details element owns disclosure and keyboard semantics. Its
  summary is outside the disabled fieldset. Users can inspect the selected
  percent and signed semitones while the transport is locked. The mixer
  and notation share one sticky header. Short screens can scroll the
  header away. The score toolbar remains in the score tab.
* mountRehearsal(panel, onTempo, supported) owns the two selectors and
  reset action. read() returns an immutable pair of percent and semitones;
  lock(boolean) combines transport restrictions with browser capability.
  The UI ranges are generated in one place. The DSP boundary still
  validates its input independently. Only Play reads the selection.
* ScoreViewer.setTempoPercent updates presentation. Cue offsets are still
  original source frames. The visible key setting applies to audio only.
  The existing score layout takes its usable height from the bottom of
  the full control row, including wrapped navigation. Song details, help
  and the PDF link follow the notation. The viewer never starts audio.
* Mixer construction reads stereoAvailable and trackRoutes from one
  existing engine snapshot. No new timer, observer, worklet, library,
  network fetch loop or DSP buffer. The original transport still owns
  preparation, pause, seek and recovery. Loaders own codec checks. Existing
  diagnostic services own storage and delivery.
* Existing DOM listeners, ResizeObserver, UI timer and context are page
  lifetime resources. The panel installs element-local handlers only.
  Before embedding multiple players, explicitly own disposal of observers,
  listeners, pending UI frames, timers and graph connections. Test repeated
  mount/dispose and history restoration before such a change.
* Constants for the 48 kHz, 16 track, 5 s source grid remain duplicated
  across loaders, manifest, diagnostics and presentation. Future work
  should first add contract tests for the grid, neutral timing, drain
  boundaries and reconnect. Do not move constants across the player,
  manifest and preprocessing tools as part of a layout change.

## Proposed contracts · design only

All values are immutable and independent of UI objects and wire formats.
The individual player must work without any controller or group. Use an
opaque song key plus revision, never a private path. Version contracts
separately from the song and the player.

### Commands and results

A transport command identifies a song revision and generation, command
key, monotonically increasing sequence and action. Actions are select,
prepare, query readiness, arm locally, start at a future instant, pause,
resume, stop, seek to source frame, set tempo percent or pitch semitones.
Local and external intents would use the same validation. A result records
accepted, applied, rejected or superseded, with a reason and new state
revision. Acknowledging a request does not prove audible output. Reject
unknown revisions, invalid frames and invalid transitions. Settings stay
immutable during playback and pause. Stop cancels pending preparation.
Late completions from an older generation cannot start a newer song.

### Status and readiness

A snapshot or change event includes state revision, song revision, mode,
transport state, selected format, prepared horizon in source frames,
scheduled lead in real seconds, current source frame, effective tempo,
pitch, nullable BPM, local arm state and error category. Report readiness
separately for assets, audio context permission and clock quality.
A controller cannot grant local permission. Change subscribers would
receive one initial snapshot followed by ordered changes, with a disposal
handle. Refresh a snapshot on a sequence gap. Keep local mixer, zoom and
output selection out of shared status.

### Musical clock

One mapping segment associates a source frame, source rate in Hz,
local audio time in seconds, tempo ratio and measured output delay in
seconds. For constant tempo, a delta of N source frames occupies
N / (sampleRate * tempoRatio) audio seconds. Project the heard position
using the output delay once. Freeze on pause; establish a new mapping at
seek, discontinuity or recovery. Keep scheduled lead and network budgets
in real time. A reference-clock estimate would also report its timestamp,
uncertainty and drift. Never interchange wall time and audio time.

### External controllers and groups

An optional authorized adapter translates external intent, validates
identity, scope and expiry, and exposes results. No transport-specific
types enter the scheduler. A client explicitly joins or leaves. The
designated controller owns group transport, each musician retains local
mix, display and output. Local stop or loss of consent takes priority
and disarms that client. Deduplicate by generation and command key,
reject stale commands and rejoin using a fresh snapshot after disconnect.
Never replay an old start on reconnection.

For a synchronized start, collect readiness from required clients, bound
clock uncertainty, choose a future session instant and convert it to each
local audio clock. Abort or reschedule when a required client is missing,
late or insufficiently synchronized. A late joiner waits for a new agreed
boundary. Measure start skew and subsequent drift using a common captured
reference. The backlog's 50–100 ms visual target is provisional and
does not imply coherent multi-device audio.

### OpenStageMix output

Only an explicitly designated reference client would provide guide/click
and backing audio through its current left/right output. Define channel
roles, levels, mute, fault indication and local emergency stop before
connecting an analog input. Prevent monitoring feedback. Loss of the
reference client silences its output and requires an explicit re-arm.
A digital gateway or AES67 connection requires a separate clock, safety
and interoperability experiment. No transport protocol is selected here.

### Future acceptance tests

Compare five and eight heterogeneous clients using simulated clocks and
then physical capture. Vary preparation times and latency; inject loss,
clock drift, duplicate and stale intents, client replacement, late join,
permission denial, stop during preparation and reconnect. Require no
unintended start, no preference leakage and explicit resynchronization.
Measure visual alignment, audio skew, resource ceilings and recovery
separately. The five-context UI check is not a group synchronization test.

## Secure Wi-Fi feasibility · investigation only

[MDN AudioWorklet](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet)
requires a secure context. A [loopback origin](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts)
on the tablet through USB is suitable for local testing. Plain HTTP on a
private LAN IP does not give equivalent access.

A candidate deployment would restrict access to the intended rehearsal
LAN and devices, serve only allowlisted assets and authorized audio, and
keep logs and source control outside the served tree. Prefer an existing
managed DNS name with a matching trusted certificate, private name
resolution and renewal. An internal CA requires managed trust on every
device, separate protection of the CA key and a removal plan. See
[Caddy certificate trust](https://caddyserver.com/docs/automatic-https).
No certificates installed, no additional server dependency, no firewall
or browser-security changes.

The existing diagnostic POST handler compares Origin against HTTP plus
the Host value. A TLS proxy alone will normally produce HTTP 403 on
uploads. Before enabling Wi-Fi, separately approve a deployment design
with one configured public HTTPS origin and explicit same-origin validation
at a trusted boundary. Preserve rejection of missing/foreign origins,
schema and size checks. Do not trust arbitrary forwarded headers, strip
the origin check, or bypass certificate warnings. Keep the backend
loopback-only. Check device trust, secure context, actual worklet load,
MIME types, no mixed content, same-origin report receipts, foreign-origin
rejection, offline recovery, renewal and access control before promotion.
