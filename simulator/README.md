# PC simulator

A host-side C/C++ test harness for OpenStageMix, intended to run on Linux and eventually Windows. This is a planned scaffold, not a working simulator yet.

The simulator should support:
- Synthetic PCM sources (sine, impulse, silence and independent channel identifiers).
- UDP sender implementing OSM-P0, with configurable channels, sample rate, frames per packet and pacing.
- Multiple virtual receivers, packet decoding, jitter buffer and stereo mixer.
- Controlled injection of delay, jitter, loss, reordering, duplication and clock drift.
- Optional WAV output and latency/statistics reports.
- Loopback testing without physical boards; interoperability with a real Linux gateway or ESP32 receiver.

## Layout

- `src/`: host application and simulation modules.
- `include/`: shared interfaces and headers.
- `scenarios/`: reproducible network and audio test configurations.

Use CMake for the host build when the first implementation is added. Reuse portable protocol and mixing code across host and firmware wherever feasible. Keep platform-specific I/O separate.

The simulator does not replace measurements of physical I2S, DAC, USB or wireless latency.
