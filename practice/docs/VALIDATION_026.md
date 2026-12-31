# Windows handoff · 2026-12-30 · #9

Local branch feature/practice-validation-026. Reference tags
practice-baseline-v0.0.23 (fba274e), .24 (d62d8e3) and .25 (3f32851)
retained in a separate Git backup. The .25 reference was verified before
editing. Application metadata and isolated policy proof 25dc7f8, profiler
8cbed295c3c91f2046a00207da897860a74d89ec. No player, production server,
music or service configuration changes. The usual Wi-Fi reference remains .23.

Windows 11 Famille 10.0.26300, Core i7-12700H, Node 24.24.0,
Python 3.11.9, FFmpeg 9.1, Playwright 1.66.1, bundled Chromium 161.0.8219.4
and Chrome 159.0.8154.113. Headless muted processes on loopback.
Only generated fixtures and the prepared public-domain Old 100th demo.

## Paired samples

Fresh browser per sample, serial ABBA, same fixture and automation, separate
report directories. AAC automatic buffer (two blocks), HTTP parallelism 8,
neutral rehearsal, diagnostics visible. Start to Stop target 30 s, observe
through 33 s. Two cycles at +3/+15 s, zoom in, Mixer and Score, rotate from
960×600 to 600×960, then +2 s open/close settings, zoom out and rotate back.
Each yielded four resize events, eight sheet mutations and four zoom actions.
Times below in ms since navigation. Task entries show start + duration.
Lead is the minimum of seven scheduled-lead observations per run.

| Build | Long tasks | Start–Stop | Upload start (duration) | Lead | Last reported source s |
|---|---|---|---|---:|---:|
| .25 | 384+306 | 1092–31121 | 2946 (6), 31122 (7) | 139 | 28.031 |
| .26 | 313+212 | 793–30820 | 1537 (5), 30821 (7) | 150 | 29.141 |
| .26 | 75+57, 138+277 | 777–30802 | 2514 (7), 30805 (6) | 142 | 28.149 |
| .25 | 382+227 | 989–31015 | 2509 (7), 31016 (6) | 150 | 28.351 |

All five long tasks ended before Start. None overlapped measured uploads,
resizes or interaction cycles. The analyzer accepted eight reports for four
distinct runs across four directories. Each stopped intentionally after
five completed blocks of ten, zero reported underruns, peak reserved PCM
29.3 MiB, zero score errors. Final snapshots and browser wall time differ.
The first invalid profiler launches (report path inside the baseline parent,
then missing archived page) were excluded and corrected before the four runs.

Long startup tasks of comparable magnitude were observable in both builds.
The two historical tasks (maximum 271 ms over a ten-minute page lifetime)
lack precise phase evidence. Their cause and recurrence during playback
remain unresolved. These shorter samples omit repeated routing changes and
cannot establish a speed difference or exclude rare stalls. No UI fix.
If repeated, capture a bounded startup main-thread trace with script stacks
and layout timings before proposing any change.

## Reproduction

From practice in a fresh isolated tree. Keep reports outside both repository
parents. Use the same demo and generated assets in a separate .25 export.
The baseline ran the first three checks too. Run the third with the existing
diagnostic-capture Python environment. Use an empty fixture tree only.

```powershell
npm.cmd test
python -m unittest discover -v -s tests -p 'test_*.py'
python -m unittest discover -s tests -p diagnostic_capture_checks.py
python tools/generate_test_audio.py --rate 44100 --output fixtures/44100 --m4a
python tools/generate_test_audio.py --rate 48000 --output fixtures/48000 --m4a
python tools/generate_block_fixtures.py --seconds 30 --mode smooth
python tools/generate_m4a_blocks.py --seconds 30
# Reuse the prepared public demo in fixtures/score-demo
python tests/profile_ui.py "$proof\baseline" "$env:TEMP\practice026matched2"
python tools/analyze_logs.py --log-dir $runDirectory --latest 20 --details 0
```

Set $proof to a scratch directory containing the exported .25 practice
directory as baseline. Use a fresh output name for each profile. Set
$runDirectory separately for children 0 through 3 and each regression group.
For a quick safe check run the Python unit suite or the explicitly muted
profiler alone.

Browser command equivalents below. The local temporary runner invoked these
entry points with runpy and identical arguments, forcing headless=True and
args=['--mute-audio'] on Playwright launches. Each group used make_server
on 127.0.0.1 port 0 with a separate ReportStore and shutdown after tests.
Use $url for that server's /blocks.html without query. The six groups ran
concurrently after profiling. Timing comparisons exclude those groups.

```powershell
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
```

## Outcomes

- Baseline 137/137 JavaScript, 47/47 Python on repeat and 3/3 complementary
  checks. One initial Python error was filtered out of the captured detail.
  Its cause could not be reconstructed. No baseline changes.
- Experimental 137/137 JavaScript, 49/49 Python after adding the isolated
  proof, 50/50 after HTTP regression coverage (8458f98), 3/3 complementary
  checks. The existing HTTP server still accepts valid same-origin reports.
  Configured HTTPS was simulated only. See [matrix](AUDIT_026.md).
- Offline markers on 16 tracks in both formats at 44.1/48 kHz, maximum
  peak timing errors 0.023/0.000 ms respectively. Nine stereo routing cases.
  Both formats retained unity direct merger with no DSP in the bypass test.
- Offline 16-source 440 Hz boundary test at 48 kHz. For (tempo %, st)
  (50,0), (125,0), (100,−6), (100,+6), (50,+6), (125,−6), observed
  439.5, 440, 311, 622, 622.5 and 311 Hz. First detected signal at frame
  2561 in each, channel difference zero, maximum adjacent jump below
  0.041, minimum short RMS above 0.347. This is a synthetic tone check.
- Score-first layout across nine viewports, full score playback, page turn,
  zoom, pause and bidirectional seek passed in the applicable scripts.
  Rehearsal pause, seek, drain, reset and bypass passed in both formats.
  Adaptive recovery grew from two to three blocks.
- WAV and AAC each recovered after two 18 s simulated outages. The
  deliberately missing file produced the expected permanent HTTP 404.
- Both late-return cases passed two 57 s outages with delayed downloads,
  then a discovery timeout (65 s outage setting, restored on timeout)
  and explicit reconnect at 15 s. Both DSP recovery cases resumed at 10 s
  with the expected pitch, rate, routing and rearm.
- 12/12 browser invocations passed. analyze_logs.py scanned 75 reports for
  42 regression runs plus eight for four paired samples, none invalid.
  Among 46 final states, 12 ended, 30 stopped, four error states in the
  four block tests with deliberate missing files. Zero reported underruns.
  Intentional network drains still interrupted playback.

No ten-minute endurance rerun, CPU comparison, listening test, hardware
latency claim or physical device operation. Trusted Wi-Fi provisioning and
device validation await the maintainer. No push, merge or replacement.
