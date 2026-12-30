# Tempo and pitch experiment · v0.0.24

Status: isolated preview, excluded from ordinary playback. Keep the tablet
deployment at tag practice-baseline-v0.0.23 (fba274e606896b05505579cfc6362d6fbaaeb5fb)
until device and listening acceptance. No change to existing media.

## Run

Serve the practice directory with tools/diagnostic_server.py on loopback
or trusted HTTPS. Add dsp=1 to the blocks.html query. Example with the
existing separate score demo:

    blocks.html?demo=old-100th&test=m4a&buffer=auto&parallel=8&dsp=1

Select 50–125% in 5% steps and -6 to +6 semitones in the shared header
before Play. Reset restores 100% / 0. The controls lock during playback,
pause, rebuilding and manual recovery. Stop before changing them. No
live retuning in this experiment. The known demo BPM scales with tempo.
Unknown source tempo stays hidden. Plain HTTP on a LAN address is not a
secure context. The preview controls stay disabled when unavailable.
Never bypass browser certificate or security checks.

## Rationale and boundaries

1. Guard the direct path first (97fb1bb). At unity and zero semitones,
   playPrepared never imports the bus, calls addModule or connects an
   AudioWorkletNode. The existing merger remains directly connected to
   destination. Native playbackRate is untouched. No new audio callback,
   FIFO, fixed latency or DSP buffer. Normal scheduling still executes
   a control-rate condition. Browser CPU is noisy even with no DSP.
2. Test a bounded kernel separately (a8644d2). At 48 kHz one stereo pair
   uses two 8192-frame Float32 rings and one 1024-frame fade table
   (69632 bytes). This excludes browser objects and Web Audio buffers.
   No new package is required by the player. One shared lag search preserves
   channel timing. Each overlap anchors to the input clock, preventing
   unbounded lag accumulation. Linear interpolation and sparse matching
   can smear attacks, color chords or alias at high ratios. A sinusoid
   test cannot establish musical transparency.
3. Integrate once after the merger (4025e6b). Let t = tempo/100 and
   p = 2^(semitones/12). All 16 native sources use rate t and the same
   start time. Pitch correction reads overlapping stereo grains at p/t.
   A single AudioContext supplies all deadlines. Five source seconds occupy
   5/t audio seconds. Seek offsets remain in source seconds. The displayed
   musical position subtracts the nominal 2560/48000 s worklet delay
   before scaling by t. Output hardware latency and local transient motion
   remain unmeasured. Ordinary blocks preserve worklet state. Seek or
   discontinuous recovery disposes the old node and starts with empty rings.
   Natural completion permits the last overlap to drain. Reset after stop
   leaves no connected DSP node. A previously registered module can remain
   cached by the browser. Worklet failure stops the experiment.
4. Expose controls only when requested (3d15296). The v0.0.24 preview
   retains the original player URL, score data and diagnostics endpoint.
   A reported tempo is a setting. It does not prove acoustic synchronization.

The single bus shifts the click and percussion too. Recommended follow-up:
exempt the metronome from key changes, make percussion opt-in, and require
explicit track roles instead of guessing names or indices. Both buses must
apply tempo. A rhythm bus needs pitch correction 1/t and matching delay,
including at t=1. Measure attack displacement and memory before enabling
it. A per-track processor is not justified by the current controls.

## Regression and acceptance

From practice, use Node 24, Python, the existing Playwright installation,
and the prepared fixtures. Use separate diagnostic directories for each
configuration and one browser at a time for controlled comparisons.
URL denotes a local blocks.html page without query parameters.

    npm test
    python -m unittest discover -s tests -p "test_*.py"
    node tests/measure-shift.js
    python tests/run_browser.py
    python tests/run_bypass_browser.py --url URL
    python tests/run_dsp_browser.py --url URL
    python tests/run_dsp_recovery.py --url URL
    python tests/run_adaptive_browser.py --url "URL?test=m4a&buffer=auto&parallel=8"

Repeat with FORMAT=m4a and wav, including the optional long recovery:

    python tests/run_score_browser.py --url URL --channel chrome --format FORMAT
    python tests/run_block_browser.py --url URL --channel chrome --format FORMAT --buffer 3 --parallel 8 --send-report
    python tests/run_block_browser.py --url URL --channel chrome --format FORMAT --buffer 3 --parallel 8 --late-return

Endurance sampling uses optional PC-only psutil for per-process RSS.
Run the first line on the baseline and preview, the second on the preview.

    python tests/measure_endurance.py --url URL
    python tests/measure_endurance.py --url URL --tempo 125 --pitch 3
    python tools/analyze_logs.py --log-dir REPORT_DIRECTORY --latest 20 --details 0

Require 120/120 blocks, zero underruns, bounded PCM, successful recovery,
no direct-path graph change, and no new timing drift. Record actual wall
time separately from musical time (600 s at 125% takes 480 s). Compare
CPU and memory across repeated single-browser trials on matched hardware.
Sum of sampled browser working sets can double-count shared pages. Do not
compare it directly with logical decoded PCM reservations or ring storage.
Listen at low volume for attacks, bass, chords and tails, check metronome
and score against recorded output, and repeat over real Wi-Fi. No release
decision from diagnostics alone.

## Subsequent increments

* Keep the preview isolated while verifying neutral playback, sound quality
  and Wi-Fi performance. Revert to the baseline tag for any regression.
* Trial a second, delay-matched rhythm bus only after track roles are agreed.
* Consider live changes only after transition, synchronization and resource
  measurements on the slow tablet. Do not publish a version on a plan alone.
