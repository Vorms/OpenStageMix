# OSM-P0 — experimental UDP PCM protocol

This draft is intentionally provisional and is not AES67, RTP or a compatibility promise.

## Datagram layout

All header integer fields are unsigned big-endian; PCM samples are signed little-endian, interleaved frame-major (frame 0 channel 0, frame 0 channel 1, etc.).

| Offset | Size | Field |
|---:|---:|---|
| 0 | 4 | ASCII magic OSM0 |
| 4 | 1 | Version (0) |
| 5 | 1 | Format (1 = PCM16LE) |
| 6 | 1 | Channels (1–32) |
| 7 | 1 | Flags (zero initially) |
| 8 | 4 | Stream ID |
| 12 | 4 | Sequence number, modulo 2^32 |
| 16 | 8 | First sample-frame index |
| 24 | 4 | Sample rate (48000 initially) |
| 28 | 2 | Frame count |
| 30 | 2 | Reserved (zero) |
| 32 | variable | PCM samples |

Exact length = 32 + frames × channels × 2. Reject malformed lengths, unsupported format/version, invalid channel/frame counts and oversized packets before copying data. Stream IDs change when source restarts; sequence increments by one per packet; sample-frame index increments by frame count.

Use a configurable UDP port (development default 50000) and explicitly configured receiver address initially. Keep UDP payload at or below 1200 bytes for the prototype. At 16 channels, 24 frames per packet gives 800 bytes (0.5 ms of audio); at 32 channels, 16 frames gives 1056 bytes (0.333 ms). Benchmark packet rate and CPU overhead. These are starting points, not fixed requirements.

No retransmission in the live audio path initially. Handle duplicate, late, out-of-order and lost packets using a bounded jitter buffer. Reset on stream changes. Sample-frame counters do not by themselves synchronize hardware clocks.

The protocol has no authentication or encryption yet. Use a dedicated trusted test network, never expose it publicly, and accept only explicitly configured senders. Security and discovery are future design work.
