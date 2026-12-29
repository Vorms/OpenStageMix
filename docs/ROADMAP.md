# Roadmap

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

## Practice (separate rehearsal client)

- v0.0.8: autonomous startup format/initial buffer, automatic private reports.
- Next gate: static score display on an actual low-power tablet, then
  synchronized page changes against the shared audio clock.
- Later: adaptive encoded/decoded buffers and recovery based on measurements;
  authenticated users, private music/score library, Nextcloud integration,
  administrator dashboard and activity journal by user. No release dates
  promised; validate each stage on PC and tablet.

- Before further client changes: offline compact report analysis (mandatory
  Codex workflow); compare controlled HTTP concurrency 1/2/4/8, initial
  buffers and startup progress. Verify 10-minute physical playback before
  proceeding to encoded/decoded buffer separation, bundled transport,
  automatic recovery, or partition display. Interrupted sessions remain
  incomplete, not audio failures.

- v0.0.9: URL-controlled bounded HTTP batches, preparation progress,
  existing serial normal mode. Establish measured configuration on
  PC/Nemone before transport grouping or continuous buffer adaptation.

- v0.0.9 field matrix complete: six configurations each reached 600 s
  on low-performance Nemone; one D failure also recorded. See
  [validation and v0.0.10 plan](../practice/docs/V009_VALIDATION_V010_PLAN.md).
- Approved v0.0.10: three coherent implementation increments: seek/rebuild,
  bounded network recovery, adaptive policy and durable telemetry. Score
  display/sync follows, then private catalog and authenticated server.
