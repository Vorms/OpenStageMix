# Practice v0.0.9 — physical validation and v0.0.10 plan

Baseline: `fa5e5f184bcb96b3da6a7bbbb171012146275eba`.
Evidence: maintainer-supplied compact local Codex analyzer reports from
2026-12-28/29 UTC (41 reports, 24 distinct sessions, zero invalid).
The raw reports and private audio are not present in this workspace.

## Conditions

Entry-level, low-performance Nemone Android tablet (ARM, Chrome 159);
unstable Wi-Fi in Mexico, local Windows PC diagnostic HTTP server.
Same private prepared real musical multitrack bundle: 16 mono tracks,
AAC/M4A, 48 kHz, 120 five-second blocks, 600 seconds; PCM probes disabled.
No private names, IPs, audio or reports are published. Network conditions
varied; these are field observations rather than controlled network
benchmarks. No browser heap, CPU or quantitative acoustic measurements.

## Completed runs

| Test | PCM blocks | HTTP parallel | HTTP wall mean ms | Decode mean ms | Engine mean / P95 / max ms | Min lead s | PCM MiB | Full trials passed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Reference | 2 | 1 | 1530 | 561 | 2455 / 3030 / 3670 | 1.291 | 29.30 | 1/1 |
| A | 3 | 1 | n/a | 559 | 2564 / 3930 / 6660 | 3.299 | 43.95 | 1/1 |
| B | 4 | 1 | 1392 | 547 | 1971 / 2580 / 3340 | 11.659 | 58.59 | 1/1 |
| C | 3 | 2 | 957 | 558 | 1549 / 1860 / 2390 | 7.603 | 43.95 | 1/1 |
| D | 3 | 4 | 655 | 572 | 1268 / 1710 / 2320 | 7.670 | 43.95 | 1/2 |
| E | 3 | 8 | 515 | 547 | 1102 / 1310 / 1980 | 8.014 | 43.95 | 1/1 |

Each successful run ended with 120/120 blocks, 600 s and zero scheduler
underruns. D1 failed at 114.78 s (23/120), block 24, track 5 body
receipt stalled for 9689.9 ms; reported lead -34 ms. No causal attribution
to concurrency or Wi-Fi alone. A separate short D trial succeeded, and
another 2-block/parallel-4 run failed at startup; these are not full trials.
Historical v0.0.8 two-block trials also failed on HTTP deadline.
The successful-run distributions use approximately 81–83 retained
blocks, not complete-run statistics. The D1 stalled block is not included
in D2 statistics. Final counters are complete. PCM is logical reservation,
not process memory. Zero scheduler underruns is not acoustic proof.

E had 57% lower mean engine time than A at identical PCM allocation,
with diminishing observed gains from 1 to 2 to 4 to 8 requests.
B had the largest observed minimum lead. Differences include network
variability. All configurations have a successful run; none is proven
reliable for all devices or concurrent users. Two blocks are vulnerable
to short stalls. Retain five-second grid, shared audio clock, independent
gains, existing WAV/AAC validation and memory guardrails. No transport
bundling or engine rewrite justified now.

## Approved v0.0.10 development: three implementation increments

Publish coherent commits with code, tests and English documentation;
preserve the draft PR and v0.0.9 engineering baseline. Do not merge.
Version changes in both version.js and package.json; interim changes
must not be represented as a fully accepted release.

1. **Navigation and buffer reconstruction.** Accessible playback seek
   control, shared sample-aligned position, partial first block, stop/abort
   old sources and await any non-abortable decode before reserving new PCM.
   Keep gains/mute/solo and pause state; show preparation progress; seek
   within current/end/last-block bounds; rapid requests must be latest-wins,
   stale callbacks cannot restart playback, Stop wins. Reuse data only
   if safe, otherwise rebuild. Distinguish skipped blocks and actual
   playback completion in telemetry (position is not cumulative playback).
   Unit and real browser tests for boundaries, paused seek, repeat seek,
   cancellation, source alignment and memory caps. Physical PC/Nemone
   short fixture then full run and listening.
2. **Resilience.** Bounded header/body request timeout and limited retries
   for transient HTTP errors, bounded by playback deadline where applicable.
   Do not retry invalid codec/grid, cancellation, or missing files as
   transient. On underrun stop all tracks together, preserve exact
   position/mix, rebuffer, resume only if run not cancelled; bounded
   recovery attempts, explicit terminal failure if exhausted. Tests inject
   stalled HTTP, disconnect, decode failure, retry exhaustion, pause/stop
   during recovery and repeated interruption. Preserve failure evidence.
3. **Adaptive policy and telemetry.** AAC preferred; select only compatible
   available format at startup/rebuild, no mid-song codec switch. Start
   provisionally at 3 blocks / 4 requests; tune within 2–4 blocks (default
   3, raise to 4 under repeated low lead; 2 reserved for validated
   memory-limited case) and 2/4/8 HTTP requests, with hysteresis and
   changes at safe block boundaries; retain fixed engineering overrides.
   Hard logical PCM cap four blocks (58.59 MiB); bound encoded batches,
   decoder concurrency and retries. Track all-run bounded numeric metrics
   independently of truncated text, including sample counts, incomplete
   loads, seek/recovery, capacity/concurrency changes and discontinuities;
   analyzer-first backward-compatible reporting. Record private per-device
   history only if useful, stable pseudonym distinct from IP; no public
   log or activity dashboard in this phase. Test policy deterministically,
   regression both formats, prolonged network variations and repeat full
   600-second runs on PC/Nemone, then simultaneous clients when feasible.

Before implementing each increment read AGENTS and current docs; run
existing JS/Python tests and relevant browser suite, update STATUS with
actual results and remaining physical gates. No new dependencies or
TypeScript migration. Never publish private files. No guarantee of
continuous audio through an outage; controlled pause/rebuffer is expected.
Next after accepted v0.0.10: score display/synchronization, then private
server/catalog/users/activity, then Nextcloud integration.
