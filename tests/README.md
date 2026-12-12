# Test and measurement plan

1. Generate distinct tones or impulses per channel at conservative levels.
2. Verify channel mapping, gain, pan, mute, clipping prevention and independent mixes.
3. For true end-to-end latency, split an analog test pulse into the mixer input and measurement reference; record the receiver analog output on a synchronized scope or two-channel capture device. Measure the time difference. Document any measurement interface delay.
4. Repeat at least 1000 events; report median, p95, p99, worst observed and measurement method. Also capture packet counters, XRUNs and buffer fill.
5. Test with 2, 16 and eventually 32 channels; vary receiver count, packet size and buffer depth.
6. Run sustained wired sessions before radio tests; add Wi-Fi traffic, vary distance and channel occupancy.
7. Simulate loss, reorder, sender restart, cable removal and control traffic. Verify bounded latency, recovery and safe muting.
8. Verify clock drift over multiple hours, thermal behavior and power-cycle startup.

Report template: board/revision; firmware commit; Linux/kernel/audio driver; mixer and routing; sample format; frames per packet; actual buffer sizes; network topology; test duration; receiver count; latency statistics; loss/XRUN counts; CPU/memory; audio artifacts; pass/fail and notes.

Use dummy loads for initial electrical tests. Never deliberately test high sound pressure on a person.

## Test code layout

- `unit/`: packet codec, arithmetic, mixer and jitter buffer tests.
- `integration/`: simulator-to-server and simulator-to-ESP32 interoperability.
- `fixtures/`: deterministic PCM vectors and expected results.
- `performance/`: throughput, latency and stress benchmarks.
- [PC simulator](../simulator/README.md): executable test harness and virtual devices.
