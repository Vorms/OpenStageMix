# Practice — validation and handoff

## 2026-12-27 — consolidation checkpoint

Prototype reference: `a385c04850b77a13f5196b38979259d642595fbb`
(branch feature/practice-proof-of-concept; draft PR #5, issue #4).

| Check | Evidence / status |
|---|---|
| Windows PC manual functional test | Maintainer reports prototype works; exact browser/format and performance not reported. |
| Windows local Codex preflight | Reports branch and SHA recovered, AGENTS.md and README read, Node 24 tests 6/6, server started and HTTP verified from PC; no source edits. |
| CI unit tests | 6/6 passed. |
| CI offline browser WAV, 16 tracks | 44.1 kHz: 0.023 ms maximum peak timing error; 48 kHz: 0.000 ms, short fixtures. |
| CI AAC/M4A | Decode failed in CI Chromium at both sample rates; cause not conclusively isolated. |
| Android tablet | Access/actual playback not validated; maintainer reported a certificate-related difficulty, exact error and browser details pending. |
| Long-duration playback, CPU, memory, iPad | Not validated. |

Source of Windows/Android observations: maintainer and local Codex handoff
reported in conversation. CI evidence: [run 52068381210](https://github.com/Vorms/OpenStageMix/actions/runs/52068381210).
No private network details recorded.

## Next action (validation only)

1. Preserve the prototype unchanged.
2. Capture Android model, OS/browser version, exact URL scheme and error
   (without private address), then attempt a short WAV fixture where appropriate.
3. Record loading, playback, independent level/mute/solo and any interruption.
4. Reproduce issues and propose a correction if necessary; do not implement
   until the maintainer approves. Do not start TypeScript migration, tempo,
   scores, Nextcloud, buffering or new features during consolidation.
5. Keep the draft PR open; phase 0 is not fully validated.
