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
