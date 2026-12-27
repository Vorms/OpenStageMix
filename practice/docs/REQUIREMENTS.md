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
