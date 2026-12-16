# Behringer XR18 USB latency — vendor guidance

Status: vendor guidance received; measurement still required. Updated 15 December 2026.

Music Tribe Technical Support replied to an OpenStageMix inquiry on 11 December 2026 and provided XR18-specific clarification on 15 December 2026. The second reply corrects the earlier statement about Linux support.

## What Behringer confirmed for the XR18

- The specifications list Linux as a supported operating system for the **18 × 18 USB audio interface**, at **44.1 or 48 kHz**. Windows uses the manufacturer's ASIO driver. Linux capture, routing and stability remain to be tested by OpenStageMix.
- The published **analog-input-to-analog-output latency is 0.8 ms**, including channel and bus processing but excluding insert effects. This is **not** an XLR-to-USB latency specification.
- Behringer has not supplied a separate XLR-input-to-USB latency figure. Host buffering and scheduling, including the ALSA/JACK period size and number of periods, affect USB audio latency.
- A wired system with small buffers may be able to meet a 10 ms budget, but this is not a measurement or guarantee. Wireless transmission adds its own latency.

## Personal monitoring alternatives

| Mix location | Available source channels | Independent personal mixes | Latency considerations |
|---|---:|---|---|
| XR18 internal auxiliary buses | Up to 18 | 6 buses (up to 6 mono mixes; stereo linking uses two buses) | Console path, no additional USB or network audio transport |
| Linux computer via USB | Up to 18 | Limited by processing and output/transport capacity, not by console buses | USB capture, host processing and playback path |
| POWERPLAY P16 via ULTRANET | 16 | Personal mixing at each P16 | Vendor reports system latency below 1 ms; proprietary transport |

Of these options, USB capture can provide all 18 channels to more than six independent personal mixes. OpenStageMix proposes distributing individual source channels over an open network transport and mixing them locally at each personal receiver. The initial project target remains 16 channels, with room for expansion.

## Recommended latency measurements

Behringer recommends using JACK and `jack_iodelay` to characterize the XR18 USB round trip on the actual Linux computer.

1. Select a dedicated mixer input and output; route USB playback to the output and the selected input to USB capture.
2. Connect the output to the input with a suitable cable at safe line levels. Disable phantom power on that input, mute other routes and avoid feedback loops.
3. Connect the `jack_iodelay` output to the appropriate JACK playback port and the returning JACK capture port to its input.
4. Record the sample rate, JACK period size, number of periods, XR18 routing, measured round-trip latency and xruns. Repeat at several buffer sizes and under realistic multichannel load.

This loop measures combined USB playback/capture and associated host/console processing. It does **not** isolate one-way USB capture latency; dividing the round trip by two is not a reliable way to obtain it. Do not simply add the 0.8 ms analog I/O figure to the measured round trip, as this might double-count processing.

For OpenStageMix, audio leaves the PC via Ethernet rather than returning to the XR18 over USB. The relevant final test is analog XR18 input to analog receiver headphone output, including USB capture, packetization, network transport, jitter buffer, mixing and DAC. See the [latency budget](performance/LATENCY_BUDGET.md).

## Interface constraints relevant to OpenStageMix

- The XR18 Ethernet connector carries remote-control traffic, not multichannel audio. Remote control of console auxiliary mixes is possible over this network.
- ULTRANET carries audio over RJ45, but its protocol is proprietary and Behringer does not publish its specification or support third-party implementations.
- The ESP32-S3 USB full-speed interface (12 Mbit/s) is insufficient for 16 channels at 24-bit/48 kHz, whose raw payload alone is about 18.4 Mbit/s (18 channels require about 20.7 Mbit/s).
- The ESP32-P4 high-speed USB host is a more appropriate candidate for direct multichannel USB experiments; USB audio class host support and performance still require validation.

## OpenStageMix implications

1. Use the XR18 and Linux as a candidate multichannel USB capture baseline.
2. Measure USB round-trip and the complete analog-to-headphone path separately before claiming latency figures.
3. Evaluate wired Ethernet before Wi-Fi; reserve a portion of the budget for network transmission and receiver buffering.
4. Compare the prototype against the P16 on latency, channel count, flexibility and cost.
5. Retain the ambitious sub-5-ms research target; the 10 ms discussed with the vendor is a feasibility budget, not a measured result or revised requirement.

## Follow-up

The 15 December reply refers to an attached XR18 remote-control protocol document, but no protocol document was present among the received attachments. Request it again and review redistribution terms before committing it to the public repository.

## Source

Technical summary of direct Music Tribe Technical Support correspondence dated 11 and 15 December 2026. This page paraphrases the technical guidance rather than reproducing private correspondence and does not imply vendor endorsement of OpenStageMix. Project-specific performance claims remain subject to independent testing.
