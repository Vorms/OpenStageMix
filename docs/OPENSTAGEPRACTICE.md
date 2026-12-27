# OpenStagePractice — individual musician training

**Status: Phase 0 experimental browser prototype, not a release.** Implementation is on [feature/practice-proof-of-concept](https://github.com/Vorms/OpenStageMix/tree/feature/practice-proof-of-concept/practice), with [draft PR #5](https://github.com/Vorms/OpenStageMix/pull/5) and [tracking issue #4](https://github.com/Vorms/OpenStageMix/issues/4).

## Purpose

Allow each musician to rehearse independently, learn a selected instrument part, adjust the other instruments, practice difficult sections and later synchronize the score with audio. No ESP32 or mixing console is required for individual practice.

## Architecture

- A static Web server delivers HTML/CSS and JavaScript; the present prototype uses a small Python HTTP server for local experiments.
- Web Audio API decodes local files and schedules individual tracks against a common AudioContext clock. Mix and control remain on the tablet, phone or computer.
- Nextcloud/WebDAV is planned for authenticated, private sharing of authorized audio, score PDFs and JSON song metadata. It is not implemented in Phase 0.
- Later: offline cache, editable score-to-time maps, tempo/key processing and a TypeScript production implementation.
- Later integration with personal monitoring is through explicit interfaces, not by treating the browser as a real-time stage receiver.

## Phase 0 evidence

| Check | Evidence |
|---|---|
| Node unit tests | 6/6 passed locally and in CI (scheduling arguments, gain controls, validation and cleanup) |
| 16-track WAV, 44.1 kHz | CI OfflineAudioContext short-render peak timing error 0.023 ms |
| 16-track WAV, 48 kHz | CI OfflineAudioContext short-render peak timing error 0.000 ms |
| AAC/M4A, both rates | CI Chromium could not decode audio; investigate browser/codec support |
| Real device playback, CPU, 10-minute drift and dropouts | Not yet validated |

Source: [CI run 52068381210](https://github.com/Vorms/OpenStageMix/actions/runs/52068381210). Short offline rendering is not proof of real-time output quality or long-duration stability.

## Tablet test — start small

On a computer with the repository cloned and Python installed:

```sh
git fetch origin
git switch feature/practice-proof-of-concept
cd practice
python tools/generate_hymn.py
python -m http.server 8080 --bind 0.0.0.0
```

On the tablet, connect to the same trusted Wi-Fi network and open `http://<computer-LAN-IP>:8080/` (replace the placeholder with the computer's private LAN address; use the local network, not public Internet or port forwarding). If the device cannot connect, check guest network isolation and the computer firewall. Close the local server when finished. The server only serves files; it does not mix audio. Individual practice files must be selected locally in the tablet browser. Copy the three WAV files from `practice/examples/generated/` to the tablet first, or download them individually from the local Web server at `/examples/generated/`. Choose all three WAVs together, start with low listening volume, play, mute each track, solo one, adjust level and stop/restart. The repository contains a short public-domain M4A example too, but WAV is the safer first compatibility test.

For an older tablet, test one track, then three short tracks, then 16 two-second WAV fixtures (generate using `python tools/generate_test_audio.py`, copy or download the files). Record tablet model, OS, browser, duration, track count, playback interruptions and UI responsiveness. Avoid long songs in Phase 0.

Decoded float PCM memory is approximately duration × sample rate × number of channels × 4 bytes. For 16 mono tracks at 48 kHz, five minutes is about 922 MB (stereo doubles this), excluding browser overhead. Current reference implementation guards total decoded memory at 128 MiB, so a full-length multitrack song may be rejected. Bounded buffering is a prerequisite for support on resource-constrained tablets. A tablet-only setup needs a reachable static Web server; GitHub source pages do not run this application.

## Content and licensing

The generated test example is based on the public-domain Old 100th melody (Genevan Psalter, 1551). See the [example attribution and generator](https://github.com/Vorms/OpenStageMix/tree/feature/practice-proof-of-concept/practice/examples). Purchased stems, PDFs, credentials and private recordings must not be published in the public repository. Private distribution and local caching must also respect the relevant content licences.

## Future phases

1. Measured browser audio baseline and codec compatibility.
2. Memory-bounded multitrack engine, controls, tempo/key and looping.
3. PDF score display and timing editor, with common song time maps.
4. Nextcloud authentication, library, offline use and preferences.
5. Recording, comparison and later group rehearsal/live monitoring integration.
