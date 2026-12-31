# Practice 0.0.27 - local A/B validation (#10)

Windows 11 Famille 10.0.26300, i7-12700H, Chrome 159.0.8154.113,
Playwright 1.66.1, bundled Chromium 161.0.8219.4, Python 3.11.9,
Node 24.24.0. Source under test on feature/practice-loop-027 at
4c0211736a2482bad15c54e86982e7125cf7bcb6. Earlier commits be0d056
(transport), a8c3462 (panel), 8eb4b51 (browser harness). Reviewed
planning document 44d9493 without merging. The active .26 worktree
remained clean. The new practice-baseline-v0.0.26 tag resolves to
b9789805138643dd4b82115514e290a609ffb246 in the main and independent
backup repositories. Kept .23/.24/.25 references and services intact.

## Scope and interpretation

Only the optional A/B control and transport boundary were added.
See [architecture](ARCHITECTURE.md) for the command semantics. No change
to WSOLA, direct bypass, playback rate, ordinary block grid, memory ceilings,
formats, recovery policy, infrastructure or dependencies. Network tests
intercepted browser requests. No device operation, audible output or deployment.

The output meter runs in the test page only. It observes the last node
before the destination in a parallel silent sink, detects activity above
0.0001 on channel 0 and separates passages after 30 ms of silence. It
reports sample indices on the 48 kHz rendering clock. No audio retained.
A preliminary main-thread callback was unsuitable for frame counting and
was replaced by this test-only worklet. This cannot measure acoustic delay.
Direct bypass is also tested separately without the meter.

## Procedure

From each practice directory, use the existing generated 44.1/48 kHz
markers, 30 s smooth synthetic blocks, and prepared public-domain Old
100th demo. The isolated .27 tree used copies of only those fixtures.
Commands below show the equivalent script arguments. All browser launches
were headless and muted. An external runpy wrapper selected existing
scripts with these arguments, forced --mute-audio and started temporary
test servers using make_server on loopback port 0 with separate private
report directories. No operational server was changed. Use $url for the
test server's blocks.html, $diag for the existing audio checks interpreter.
The new loop script was run on .27 only.

```powershell
npm.cmd test
python -m unittest discover -s tests -p 'test_*.py'
& $diag -m unittest discover -s tests -p diagnostic_capture_checks.py
python tests/run_browser.py
python tests/run_bypass_browser.py --url $url
python tests/run_score_first_browser.py --url $url
python tests/run_dsp_browser.py --url $url
python tests/run_adaptive_browser.py --url "${url}?test=m4a&buffer=auto&parallel=8"
python tests/run_dsp_recovery.py --url $url
foreach ($fmt in 'wav','m4a') {
  python tests/run_score_browser.py --channel chrome --format $fmt --url $url
  python tests/run_block_browser.py --channel chrome --format $fmt --parallel 8 --buffer 3 --send-report --url $url
  python tests/run_block_browser.py --channel chrome --format $fmt --parallel 8 --buffer 3 --late-return --url $url
}
python tests/run_loop_browser.py --url $url
python tools/analyze_logs.py --log-dir $runDirectory --latest 20 --details 0
```

## Regression results and exceptions

Baseline 137 JS, 50 Python and 3 complementary checks passed. All 12
browser invocations passed across attempts. In concurrent runs the .26
WAV score sometimes stayed Ready after a click and the five-client check
sometimes stayed Connecting for 60 s. The score and five-client checks
passed on rerun. Connecting was also observed on .27 under parallel
load. The cause is unresolved. No production workaround, timing relaxation
or test assertion changes. The first A/B panel prototype placed the
score at y=309 on 360x640 (required under 300). The final collapsed
control shares the slider row. Direct comparison with .26 gave y=279
at 360x640 and y=158 at 960x600 in both versions. The slider is narrower.

.27 passed 142 JS including five additional loop tests, 50 Python and
3 complementary checks. Unit coverage includes source rounding and
invalid spans, paused and external seeks, rapid toggle/Stop, song identity,
song end, DSP timing and network recovery/cancellation. Browser checks
separate ordinary full playback from intentional loop stops. Offline
16-track markers measured maximum error 0.023 ms at 44.1 kHz and 0 ms
at 48 kHz in WAV and AAC. Independent checks cover neutral bypass, nine
stereo cases, DSP reset, adaptive recovery and score navigation.

## Digital boundary evidence

A=4.5, B=5.75 source seconds. All 16 starts per block shared their
offset, rate and audio time. The second block started at 0.5/rate after
the first. No more than 32 connected sources, zero after Stop. At most
one connected processing worklet, none in the neutral path. Five onsets
and four gaps per case. Gap includes fresh loading, scheduling lead and
any priming. Independent local browser regressions ran concurrently.

| Format | Tempo / pitch | Four silence lengths (ms) | Active spans (ms) |
|---|---|---|---|
| WAV | 100% / 0 | 390.00, 459.33, 390.00, 440.67 | 1250 |
| WAV | 125% / +3 | 417.90, 399.23, 431.23, 439.23 | 1000.77 |
| AAC | 100% / 0 | 390.00, 408.67, 422.00, 448.67 | 1250 |
| AAC | 125% / +3 | 454.83, 484.17, 624.69, 612.17 | 1004.65-1006.50 |

Final samples across 16 returns averaged 450.80 ms of silence (median
435.23 ms). A previous trial before the last CSS-only change ranged
from 331 to 479 ms. Loading and test concurrency vary. Onset offsets against each newly scheduled A were
0.00 ms neutral and 53.35 ms processed to the reported precision.
No accumulating offset within this short series. The 125% processed
envelope extended up to 6.5 ms past nominal duration. This is a source
cutoff guarantee, not sample-perfect output trimming. The intervals
include substantial silence and cannot serve as a continuous beat grid.

For each format and mode the score test set marks via notes at 2 and
4 s before Play, verified no source started, then observed the highlight
leave and return three times. Pause, disabling while paused, Here, Clear,
resume and Stop were exercised. Two more scenarios used WAV neutral
and AAC at 125%/+3. Both returned to 1 s after a simulated interruption
at wrap, preserved left routing, wrapped again, then stopped during
the next failure without a restart.

Supplementary muted Playwright checks on the demo activated [2,4) while
playing, held pause for 2.4 seconds, resumed, observed a wrap, sought to
3 s (active) then 4 s (inactive with A retained). Passed for neutral WAV
and AAC at 75%/-2. The nine viewport score-first check passed. Eight
reported the same top position as .26. At 640x360 the top was 152 px
instead of 150 px. The panel expands only on explicit request.

## Final results and open gate

All 12 existing browser invocations passed on the final revision, including
nine viewport checks, five clients, two simulated 18 s outages per format,
two 57 s outages per format, manual reconnect after discovery expiry,
and permanent missing-file handling. All ten cases in the loop runner
passed. analyze_logs.py scanned 89 reports in eight isolated directories
for the final matrix including the two supplementary exercises. There
were 54 distinct runs, no invalid reports and zero reported underruns.
Four final errors correspond to the four block cases injecting missing
files. Intentional network drains and repeat silence still interrupt sound.
A/B runs peaked at 29.3 MiB reserved decoded PCM. Some ordinary recovery
tests reached 43.95 MiB with three blocks. No heap endurance claim.

Pending with maintainer present: listen to repeated short and long phrases
on Windows and Android, review touch target size and assess whether the
gap is acceptable. No physical Wi-Fi test, purchase material, new server
configuration or deployment. Obtain separate approval before investigating
changes to the core scheduler or DSP to reduce the gap.
