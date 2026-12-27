# OpenStageMix Practice — Phase 0

Experimental local multitrack rehearsal module. It is separate from the
existing live monitoring firmware and server. Not production-ready.

## Run
Requires Node 24 for unit tests, Python 3 for generation and a modern browser.
From the repository root:

```sh
cd practice
npm test
python tools/generate_test_audio.py --m4a
python tools/generate_hymn.py
npm run serve
```

FFmpeg is required only for the optional M4A fixtures. Open
http://127.0.0.1:8080/ and select all files of ONE fixture set (not both
formats). The public-domain hymn files are in examples/generated.
Play at conservative volume. No audio is sent to the server.

## Browser integration test
```sh
python tools/generate_test_audio.py --rate 44100 --output fixtures/44100 --m4a
python tools/generate_test_audio.py --rate 48000 --output fixtures/48000 --m4a
```
Open http://127.0.0.1:8080/tests/browser.html or use
`python tests/run_browser.py` after installing Playwright and Chromium.

## Status
- Unit tests cover scheduling arguments and mixer controls with fake nodes.
- Browser integration measures actual rendered marker timing for short fixtures.
- Real-time 10-minute playback, memory, CPU, device compatibility and AAC
  encoder delay remain to be measured; no feasibility claim until measured.
- Full-buffer decoding, 64 MiB encoded / 128 MiB decoded guardrails; a single
  compressed file can temporarily allocate more before the guard is checked.
  Longer songs may require streaming/block decoding.
- The initial spike uses dependency-free ES modules; migrate to strict
  TypeScript after establishing a working browser baseline.
- The next phases include scores, time stretching, Nextcloud, offline and AES67.
- Only deterministic generated test data and public-domain example sources
  belong in Git. Keep licensed music and credentials out of the public repo.

See [requirements](docs/REQUIREMENTS.md), [architecture](docs/ARCHITECTURE.md),
[validation](docs/TEST_PLAN.md) and [example attribution](examples/README.md).

For a quick test without generating or downloading files, click **Load demo
(3 tracks)** and then **Play**. The browser fetches `click.m4a`, `melody.m4a`
and `octave.m4a` from `examples/public-domain/` on the same static server.
This is a temporary validation aid for mobile devices where multi-file selection
is difficult. The regular file selector remains available. See attribution in
examples. A successful Android tablet demo was reported by the maintainer on
2026-12-27; wider compatibility and quantitative measurements remain pending.
See [STATUS.md](STATUS.md) for test evidence and CI limitations.
