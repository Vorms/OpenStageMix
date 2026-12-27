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

## Android phone — approved test-only correction

The maintainer reports downloading the three demonstration files to Android
but being unable to select multiple files at once. The approved change adds
one button to fetch those fixed files from the same static HTTP server. It does
not access Android Downloads or change the existing audio engine or file picker.
Acceptance: three tracks appear in order without selection; playback and
independent controls work; missing files report an error. Physical-device
validation remains pending.

Local verification (Node 24.24.0): `npm test` passed 9/9, including three
new loader tests (fixed names/order, missing file, network failure);
`node --check src/app.js` passed. Browser UI test could not run because the
Chromium executable was missing in the test environment. Existing CI M4A
limitations above remain unresolved.

## Next action (validation only)

1. Preserve the validated audio engine; use the approved demo-loading aid.
2. Capture Android model, OS/browser version, exact URL scheme and error
   (without private address), then attempt a short WAV fixture where appropriate.
3. Record loading, playback, independent level/mute/solo and any interruption.
4. Reproduce issues and propose a correction if necessary; do not implement
   until the maintainer approves. Do not start TypeScript migration, tempo,
   scores, Nextcloud, buffering or new features during consolidation.
5. Keep the draft PR open; phase 0 is not fully validated.
