# OpenStagePractice — proposed v0.0.27 validation gate

## Status and authority

This is a planning-only handoff linked to #8 and #9. This remote planning branch starts from the published v0.0.23 baseline; **it does not contain the local v0.0.26 implementation**. Do not check out or merge this planning branch over local work. Read this document as instructions when the maintainer authorizes the next task.

The maintainer supplied the final v0.0.26 report, consistent with the local validation handoff in #8. Local branch `feature/practice-validation-026`, evidence SHA `b9789805138643dd4b82115514e290a609ffb246`; source and detailed local reports have not been independently inspected from GitHub. Preserve v0.0.23 (usual Wi-Fi service), v0.0.24, v0.0.25 and v0.0.26. No deployment or source changes are authorized by this document alone.

Reported evidence: 137 JS, 50 Python, 3 complementary audio checks, 12 Chromium scenarios, 9 stereo cases. 83 reports / 46 distinct runs, zero reported underruns; comparative logical PCM peak 29.3 MiB. Four intentional missing-file errors. One baseline Python failure not reproduced. Four short Windows comparison runs revealed 2 vs 3 long tasks (maximum 306 vs 277 ms), all before Start; cause unknown. DSP algorithm nominal delay 53.33 ms and array allocation 68 KiB confirmed by simulation, not acoustic latency or total browser memory. Opt-in HTTPS origin validation was tested with synthetic headers locally; no trusted TLS real Wi-Fi deployment. Long endurance and physical hardware were not repeated in v0.0.26.

## Objective

Complete a bounded real-world validation phase before promoting a new reference or implementing separate DSP buses / live tempo-pitch adjustment. Do not refactor the audio engine or change the existing DSP. Preserve the score-first UI and the existing direct bypass, codec handling, buffer caps, timing, mix/routing and recovery policies.

### A. Baseline and technical review

- [ ] Inspect local Git branch/status and exact SHA before work; preserve validated refs and uncommitted work. Read AGENTS.md, local AUDIT_026.md, VALIDATION_026.md, CONSOLIDATION_025.md, STATUS.md and issues #6–#9. Use a dedicated local validation branch when approved.
- [ ] Verify the actual documented DSP algorithm, language, window/overlap, latency accounting and limitations. Summarize in the handoff; distinguish algorithmic delay from output device/browser delay. Do not assume SIMD or hardware DSP. No tuning unless separately approved.
- [ ] Run existing regression suites and record exact tool versions. Keep version at 0.0.26 if validation/docs only; increment to 0.0.27 only for a separately approved implementation revision and synchronize version.js/package.json.

### B. Trusted private HTTPS (maintainer present, approval required before provisioning)

- [ ] Present an explicit HTTPS deployment plan: existing private server/reverse proxy, canonical origin/host, certificate trust, device/browser compatibility, same-origin diagnostics and HTTP fallback reference. No changes until the maintainer approves the concrete network/certificate configuration. Confirm VPN state and LAN reachability without altering VPN, firewall, routes, DNS, trust stores or exposing service publicly. Never disable certificate checking or browser security.
- [ ] Use an isolated experimental endpoint after approval. Preserve existing HTTP service and files. Validate actual secure context, trusted TLS, audio processing, diagnostic uploads, retries and origin rejection over real Wi-Fi; compare neutral and DSP paths. No broad CORS or implicit trust of forwarded headers.
- [ ] Document existing and new service/rollback procedure without publishing private addresses, credentials, certificates/keys or logs.

### C. Physical validation and listening

- [ ] With the maintainer present, start short Windows, physical Android tablet and physical phone trials on approved private Wi-Fi. Verify portrait/landscape, full screen, zoom, note navigation, independent mixing, neutral bypass, tempo/pitch before playback, diagnostics and reconnect. Keep safe user-controlled listening levels; no unattended audio or device control. Record model/OS/browser/output connection without identifiers. Do not count emulation/USB as Wi-Fi evidence.
- [ ] On authorized test material, use matched-volume A/B listening of neutral vs active DSP: voices, held strings, chords, bass, attack of percussion/metronome. Try 75%/100%/125%, zero and moderate positive/negative semitone shifts, then supported extremes in short tests. Note artifacts separately from underruns. Current transposition affects the whole stereo mix; report this known limitation, do not redesign DSP.
- [ ] Measure actual output latency with reproducible synthetic markers and an appropriate capture reference where available; distinguish algorithmic delay from hardware/audio I/O/measurement uncertainty. Compare marker alignment and score position at different tempo/shift values. If measurement unavailable, mark it pending, not passed.
- [ ] After short checks succeed, run matched-condition 16-track 10-minute source endurance tests in WAV and AAC, neutral and active DSP on the weakest physical device (prioritize representative combinations and avoid redundant runs); verify completion, no underruns under stable conditions, bounded reservation, diagnostic delivery, correct real duration/score alignment. Record CPU peaks/means over comparable intervals, actual output route, connection, PCM vs total memory. Earlier short CPU windows are not directly comparable with full-run averages.
- [ ] Investigate startup long tasks via one bounded trace if feasible; no correction until reproducible root cause, concrete change and approval. Avoid speculative refactoring.

### D. Exit gate and handoff

- [ ] Provide pass/fail/blocked with commands, exact local commit, version, device and test conditions, independent observations vs hypotheses, listening feedback and remaining issues. Update #8 and #9 with redacted summary and local STATUS/test docs. No raw diagnostic logs or licensed music on GitHub.
- [ ] Recommend whether the experimental release may be promoted. Keep v0.0.23 as normal Wi-Fi reference until the maintainer explicitly approves replacement. Do not push or merge local implementation without approval.
- [ ] Separate follow-up tasks: rhythm/tonal bus split, live tempo/pitch, A/B loop and controller integration. None are part of this validation phase. If a fix/new feature, network/trust change or physical intervention needs approval, stop that item and report; finish safe independent work only.

Success means trustworthy evidence supporting a reliable experimental path on real devices with secure Wi-Fi, acceptable audio/score timing and listening quality; otherwise document remaining blockers and preserve baseline. No version promotion based solely on synthetic tests.
