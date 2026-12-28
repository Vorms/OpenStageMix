# Phase 0 requirements

| Item | Acceptance target | Status |
|---|---|---|
| Track count | 16 independent tracks | Logic tested; browser pending |
| Formats | WAV PCM and AAC in M4A, 44.1/48 kHz | Fixtures generated; browser pending |
| Alignment | Peak offset <1 ms | Pending browser integration |
| Long playback | 10 min, no drift or audible glitches | Pending device tests |
| Resources | CPU, PCM memory, peak process memory recorded | Pending |
| Platforms | Windows, Android, iOS/iPadOS, macOS | Initial functional success reported on Windows and one Android tablet; full device acceptance pending |

AAC priming and browser-specific decoding may change sample length; do not
silently pad or trim unverified inputs. Reject unequal decoded grids.
A shared start timestamp is necessary but is not an empirical proof of
synchronization. Track audio must be aligned at source.

## Phase 1 experiment acceptance targets (approved)

| Item | Target | Status |
|---|---|---|
| Block playback | 16 mono tracks, five-second blocks, 5 minutes | Short browser test passed in CI; PC/Nemone completion reported; 5-minute acceptance pending |
| Application PCM reservation | At most two blocks / 29.30 MiB at 48 kHz | Mock-node verified, actual device pending |
| Boundary continuity | Common clock; no audible gaps or underruns | Mock schedule and short completion reported; repeated physical continuity acceptance pending |
| Failure | Stop and report missing or late block | Unit tests; browser/device pending |
| Controls | Same independent level/mute/solo law | Unit tests; physical test pending |

Ten minutes follow five-minute validation. This is a separate proof of
concept; generic AAC/M4A imports, stereo, and Nextcloud are out of scope.
The maintainer approved the isolated AAC-LC fixture comparison below.

## Experimental AAC comparison acceptance

- Same 16 local fixture tracks, five-second engine blocks, 30 seconds first.
- Probe passes with each marker offset <48 frames at 48 kHz; unknown AAC
  priming, incorrect decoded format or missing files stops the test.
- Only the explicitly generated 640-frame trailing pad is discarded:
  engine receives exactly 240000 frames per track, two block reservations.
- Measure actual encoded bytes, fetch/decode durations and audible seam
  continuity against the same WAV set. Zero underruns and six blocks complete
  on each target device before longer endurance tests.
- No generic import, production codec compatibility or gapless acceptance
  is claimed solely from marker-probe or mock results.
