# Technical requirements and acceptance criteria

All numbers below are targets or experimental baselines, not validated specifications.

| Item | Initial baseline | Later target |
|---|---|---|
| Input | 2 PCM channels | 16, then 32 |
| Sample rate | 48 kHz | 48 kHz |
| Transport resolution | Signed PCM16 | Optional PCM24 |
| Output | Stereo I2S | Stereo with EQ/limiter |
| Network | Wired UDP unicast | Wired multicast; experimental 5 GHz |
| Receivers | 1 | 4, then 8–16 |
| Latency | Measure every stage | Aim for <5 ms analog-to-analog |
| Receiver BOM | Track actual cost | Aim for <USD 50 bare hardware |
| Reliability | 30-minute bench test | Multi-hour test under realistic load |

## Bandwidth (payload only)

48,000 samples/s × channels × bits/sample:

| Channels | PCM16 | PCM24 |
|---:|---:|---:|
| 2 | 1.536 Mbps | 2.304 Mbps |
| 16 | 12.288 Mbps | 18.432 Mbps |
| 32 | 24.576 Mbps | 36.864 Mbps |

Protocol, UDP/IP, link-layer overhead, contention, retransmissions and control traffic are additional. Unicast fan-out multiplies traffic by number of receivers. Multicast shares a stream but may have poor wireless reliability. Keep datagrams below path MTU and benchmark.

## Acceptance gates

- Correct channel order and independent gain/pan/mute, verified with distinct test tones.
- No integer wraparound; bounded output and quiet startup/shutdown.
- Measure analog-to-analog latency including mixer, capture, network, buffering, processing and DAC. Report median, p95, p99 and worst observed values.
- Record packet loss, sequence gaps, jitter, underruns, clock drift, CPU, memory and thermal behavior.
- Test overloads, disconnects and reconnects; audio must fail to silence without uncontrolled transients.
- Before live trials require stable wired performance, safe output limits, volunteer consent and an independent fallback monitoring system. Wireless is optional until independently validated.
