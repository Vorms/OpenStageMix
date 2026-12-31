# Practice v0.0.25 · comparative validation, 2026-12-30

Decision: local experimental use. Retain the Wi-Fi reference. The new
layout improves the usable score area. The tests show no new scheduler
underruns in completed stable runs. They cannot establish audible quality,
phase alignment at the output or equivalence under real Wi-Fi loss.

## Scope and provenance

- v0.0.23 fba274e606896b05505579cfc6362d6fbaaeb5fb and v0.0.24
  d62d8e3c4f782d587b3b4fb9e6de54b02b7aa9aa preserved by local tags
  practice-baseline-v0.0.23 and practice-baseline-v0.0.24, with an
  independent local Git backup. No remote branch protection claimed.
- Branch feature/practice-score-first-025. Presentation 19e423a,
  compact layout cfed250, browser coverage b23d05d, final UI fix
  fc6f27e70efdcc4337e123ce92fe6a38b5ffe4ce. Git comparison with .24
  shows no change to the engine, scheduling, DSP, loaders, media,
  network services or recovery policies.
- Windows, Node 24.24.0, Python 3.11.9, Chrome 159.0.8154.113,
  physical Mpad14 Android 12 Chrome 159.0.8154.112 via USB loopback.
  Reference CPU and memory from the v0.0.24 STATUS entry. The
  [review](CONSOLIDATION_025.md) describes limitations and proposals.

## Functional validation

Before editing .24: 135 JS and 47 Python passed, legacy four marker
cases, neutral graph guard and DSP browser both formats passed.
After: 137 JS, 47 Python and 3 optional capture analysis checks passed.
The capture checks use synthetic arrays. No physical loopback recording.

- Legacy 16-track offline audio, AAC and WAV, max marker error 0.023 ms
  at 44.1 kHz and 0 ms at 48 kHz. Nine offline stereo cases per codec.
- Both 50 s score demos, 30 s fixed 3/8 runs, mixer routing, gain/mute
  controls, switching, fullscreen, saved 75% zoom, bidirectional note
  seek, pause and resume passed. Five independent automatic-policy
  demo contexts retained separate mix and zoom. No shared session logic.
- Two 18 s and two 57 s simulated outages, manual reconnect after timeout,
  HTTP 404 handling and adaptive target 2 to 3 passed on PC. With DSP,
  both formats resumed at 10 s and rearmed after an 18 s interruption.
  Final late-return reports show a discovery timeout and manual reconnect
  per format. Intentionally missing blocks produce final error records.
- Reproduced a transient enabled Prepare again button with a held final
  upload on .24 and .25. Its click was ignored until upload completion.
  Approved fix moves disabled-state rendering after the existing upload
  decision. Same-turn test now passes. This is distinct from forced AAC
  probe failure on browsers unable to decode AAC. The codec policy remains
  unchanged. Prefer WAV for that particular browser.
- An early PC folder reached the 100-file quota. HTTP 507 was expected
  at capacity. Kept the evidence and repeated regressions in fresh folders.
  No quota changes. A USB interruption during a separate AAC +3 trial
  exhausted 60 s discovery at 205 s. After USB reauthorization, manual
  reconnect continued at 205 s with 125%/+3 retained. Stopped deliberately
  at 215.3 s. Analyzer: one timeout, one reconnect, one rearm, zero
  underruns, four blocks / 58.59 MiB peak. Excluded from stable runs.

## Score area

WAV demo, rehearsal preview enabled, 100% zoom, settings initially
collapsed in .25. Top of notation in CSS pixels, lower is better.
For .23 the rehearsal UI did not exist. No matching header measurement
was recorded for that version.

| Viewport | .24 top | .25 top | .25 visible systems |
|---|---:|---:|---:|
| 360 × 640 | 716 | 279 | 2 |
| 640 × 360 | 545 | 150 | 1 |
| 600 × 960 | 526 | 197 | 5 |
| 960 × 600 | 524 | 158 | 3 |
| 768 × 1024 | 524 | 158 | 4 |
| 1024 × 768 | 524 | 158 | 3 |
| 1366 × 768 | 478 | 158 | 2 |
| 900 × 1440 | 524 | 158 | 4 |
| 1440 × 900 | 478 | 158 | 2 |

No horizontal page overflow. Wrapping and zoom change the number of
notes per line, so a smaller system count can mean a more compact whole
score. Physical tablet portrait 720 × 1112 and landscape 1280 × 552:
top 158 in both. At 100/90/75/50%, 8/9/11/17 and 15/16/20/31
notes per staff respectively. Verified rotation, 90 BPM at 75%,
fullscreen, mixer, pause/seek/resume. Android touch input was automated.

## Endurance

16 mono tracks, 48 kHz, five-second blocks, automatic buffering, HTTP
parallelism eight. Each stable run reached 120/120, 600 source seconds,
zero reported underruns and 29.3 MiB peak decoded PCM. No codec fallback
in these completed trials. Endurance used the full fixture. Cue tests
used the separately mapped demo. Do not infer 600 s of score alignment.
At 125%, 600 source seconds represent 480 seconds of nominal listening.

| Release | Windows completed | Android completed | Stable peak PCM | DSP typed arrays |
|---|---:|---:|---:|---:|
| .23 reference in prior comparison | 4 | 2 | 29.3 MiB | none |
| .24 prior comparison | 6 | 4 | 29.3 MiB | 0 / 68 KiB |
| .25 this campaign | 5 | 5 | 29.3 MiB | 0 / 68 KiB |

Each platform includes one initial .25 AAC neutral run before the final
button fix and a complete matrix after it. The second Windows neutral AAC
run switched tabs, resized, zoomed and changed mix/routing every minute.
It ended after 602.19 s, with 10.44% mean CPU and 65.67% maximum sampled
CPU, 686.4 MiB peak aggregate RSS. Two browser long tasks, maximum 271 ms,
were observed over the page lifetime. Investigate before claiming smooth
interaction on every device.

Analyzer retained observations on the post-fix matrix. Values are HTTP
batch P95 / minimum retained scheduling lead in milliseconds. Each
summary contained 80–82 timings, not all 120 blocks. Startup excluded
from the retained tail can have substantially less lead.

| Platform | AAC neutral | WAV neutral | AAC 125% +3 | WAV 125% +3 |
|---|---:|---:|---:|---:|
| Windows | 51.7 / 4779 | 140.3 / 4579 | 46.3 / 3670 | 66.7 / 3841 |
| Android USB | 173.6 / 4033 | 374.6 / 4291 | 168.1 / 3313 | 385.6 / 3265 |

## Resource comparison

CPU estimates are percent of one logical core across Chrome processes.
Other tabs can contribute. Peaks are interval averages, not instantaneous
audio-thread maxima. Windows used ~1 s sampling, Android ~5 s sampling
with integer-second counters. Sum of process working sets can count shared
pages more than once. PCM and DSP storage are separately accounted above.
The active figures include faster decoding and the pitch processor.

| Mean CPU, AAC / WAV | .23 neutral | .24 neutral | .24 active | .25 neutral | .25 active |
|---|---:|---:|---:|---:|---:|
| Windows | 9.00 / 8.95 | 9.47 / 8.95 | 12.32 / 9.61 | 7.00 / 6.61 | 8.80 / 7.94 |
| Android | 72.82 / 71.52 | 73.44 / 72.87 | 86.33 / 86.02 | 67.02 / 60.66 | 77.99 / 81.21 |

Earlier CPU readings cover full playbacks. Some console measurements
were lost between sessions while complete diagnostic reports remained.
The .25 columns therefore come from a fresh, equal-duration protocol,
one low-volume run per cell stopped after approximately one minute.
Prior Windows neutral values use the sequential series; prior active
values were collected while other tests ran. These figures do not
establish a speedup or guarantee the absence of added CPU cost.

| .25 condition | Wall s | CPU peak % | Aggregate peak RSS MiB |
|---|---:|---:|---:|
| Windows AAC neutral | 60.50 | 19.46 | 695 |
| Windows AAC active | 60.05 | 22.72 | 642 |
| Windows WAV neutral | 60.55 | 17.18 | 796 |
| Windows WAV active | 60.52 | 34.44 | 832 |
| Android AAC neutral | 64.16 | 109.09 | 2053 |
| Android AAC active | 64.11 | 131.38 | 1961 |
| Android WAV neutral | 64.30 | 94.13 | 1980 |
| Android WAV active | 64.03 | 130.99 | 2017 |

All short samples were intentionally stopped, with no reported underruns.
These are separate from endurance pass counts.

## Physical tablet follow-up

Six 16-source offline renders spanning a five-second block boundary at
50/125% speed and ±6 semitone extremes matched Windows. A 440 Hz input
measured 439.5–440 Hz for tempo alone and 311 or 622–622.5 Hz at pitch
extremes, first nonzero sample 2561, matching L/R samples. Nominal
processing delay 2560 frames or 53.33 ms at 48 kHz. This does not
measure microphone, speaker or display latency.

Chrome graph instrumentation injected before page load showed a direct
merger, no worklet module and unity sources at cold neutral in WAV and
AAC. At 75%/+2 one processor was connected. Paused seek rebuilt it
once. Reset returned to direct unity playback without another processor
or module load. The previous module remains registered. The 90 BPM
display and eight sampled highlight positions matched the displayed
musical clock. CDP touch in the physical browser sought to 2 s in both
formats without resuming. Each short check was deliberately stopped.

## Reproduction and limits

From practice, follow [the documented command suite](TEMPO_PITCH_PREVIEW.md)
using independent diagnostic folders, local blocks.html URL and existing
fixtures. For both m4a and wav use --channel chrome with score and fixed
block runners. Run fixed --buffer 3 --parallel 8 --send-report, then
--buffer 3 --parallel 8 --late-return. Add:

    python -m unittest discover -s tests -p "diagnostic_capture_checks.py"
    python tests/run_score_first_browser.py --url URL
    python tools/analyze_logs.py --log-dir REPORT_DIRECTORY --latest 20 --details 0

The optional capture checks used the existing diagnostics environment.
Android runs used Chrome via Playwright CDP with a screen wake lock,
a dedicated tab and low volume. Load blocks.html with test=m4a or wav,
dsp=1, debug=1, buffer=auto and parallel=8. Select 120 blocks. Run
neutral and 125%/+3 separately in each format. Wait for Ready and
explicitly start; check completion and final reports. For CPU sampling
repeat with a manual stop after the first minute. On Android use
adb shell ps -A -o PID,NAME,RSS,TIME and sum positive CPU deltas for
continuing Chrome processes. On Windows use SystemInfo.getProcessInfo
and per-process working sets as in measure_endurance.py.

Next gates: investigate the long UI tasks with tracing, test on a physical
phone, verify real Wi-Fi loss and secure deployment including report
receipts, listen for transients and measure physical output timing.
The [secure deployment review](CONSOLIDATION_025.md) explains the HTTP-only
origin check. Keep authentication and shared control as future proposals.
No production promotion, certificate changes or changes to live firmware.
