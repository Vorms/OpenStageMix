# Roadmap

Three module workstreams advance through independent evidence gates. A successful browser audio experiment does not validate a live wireless link.

## Personal monitoring milestones

## M0 — Design and community feedback
- Confirm use cases, channel counts, budget and mixer compatibility.
- Select first receiver board and DAC; review license proposal.
- Agree on protocol and measurements.

## M1 — Two-channel wired proof of concept
- Generate known test signal on Linux; UDP unicast to ESP32.
- Receive, buffer, mix and output stereo via I2S.
- Validate channel identity, latency and dropout behavior.

## M2 — Multichannel gateway
- Add ALSA capture from a USB interface; test XR18 if available.
- Scale from 2 to 16 channels; document routing and capture latency.
- Add stream counters, loss detection and drift correction.

## M3 — Personal controls
- Implement 16-channel gain, pan and mute; master and limiter.
- Local web UI, pairing, labels and presets.
- Verify independent mixes on multiple receivers.

## M4 — Wired scale and reliability
- Compare unicast and multicast with 4–8 receivers.
- Run multi-hour load, network interruption and recovery tests.
- Validate headphone output circuit and conservative volume limits.

## M5 — Wireless feasibility
- Evaluate 5 GHz Wi-Fi using suitable boards and dedicated AP.
- Compare packet delivery, jitter, radio airtime and end-to-end latency.
- Decide whether wireless meets practical stage reliability criteria.

## M6 — Hardware and integration
- Publish tested reference PCB, assembly instructions and reproducible BOM.
- Explore AES67 gateway, ADAT input and 32-channel operation.
- Pilot with volunteer musicians only after acceptance and fallback checks.

Milestones are sequential gates rather than promised dates. Contributions can address independent experiments in parallel.

## OpenStageMic milestones

- MIC0: receive mono RTP/L16 from Python, I2S output, channel identity and loss counters.
- MIC1: capture mic input with verified bias/preamp and I2S ADC; bench link.
- MIC2: compare Wi-Fi bands and wired baseline, measure analog-to-analog latency, drift, loss and RF reliability.
- MIC3: electrical/output validation, battery runtime, enclosure and fallback before live trials.

See [OpenStageMic](OPENSTAGEMIC.md).

## OpenStagePractice milestones

- P0: 16-track browser feasibility; short WAV renders pass, AAC/M4A decoding and 10-minute device tests remain open.
- P1: robust transport controls, memory-bounded playback, tempo/key changes and loops.
- P2: score display, editable time map and synchronized score scrolling.
- P3: private Nextcloud library, authentication, offline caching and per-musician settings.
- P4: recording and comparison tools; later rehearsal/monitoring integration through documented interfaces.

See [OpenStagePractice](OPENSTAGEPRACTICE.md) and [tracking issue #4](https://github.com/Vorms/OpenStageMix/issues/4).
