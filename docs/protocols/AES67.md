# AES67 introduction and OpenStageMix status

## What AES67 is

AES67 is an Audio Engineering Society interoperability standard for high-performance audio over IP. It defines a common operating profile for synchronization, media clock identification, network transport, audio encoding and streaming, session description, and connection management.

AES67 is not a complete mixer-control protocol and does not define the OpenStageMix user interface, personal mix parameters or device management. Those functions remain separate from the audio stream.

The current published edition listed by the AES is **AES67-2023**. The normative AES document is the authority; this page is only a project-oriented introduction.

## Main building blocks

| Function | Technology | Purpose in an AES67 system |
|---|---|---|
| Media transport | RTP over UDP/IP | Carries real-time audio packets over unicast or multicast networking. |
| Audio payload | Linear PCM, including formats profiled by AES67 | Represents uncompressed professional audio samples. |
| Network timing | PTP based on IEEE 1588 | Provides a shared time and media-clock reference between senders and receivers. |
| Session description | SDP | Describes addresses, ports, payload type, format, channel count and timing reference. |
| Session announcement | Commonly SAP/SDP in practical workflows | Allows receivers to discover advertised sessions; other connection-management methods can also exist. |
| Network membership | IP multicast and IGMP when multicast is used | Distributes one stream efficiently to multiple receivers. |

RTP provides sequence numbers and timestamps, but RTP alone does not guarantee delivery, reserve bandwidth or make a stream AES67 compliant. UDP does not retransmit lost live-audio packets. The receiver therefore needs bounded buffering, loss handling and clock management.

## RTP/L24 packet concept

The OpenStageMix Python generator currently emits RTP version 2 with dynamic payload type 96. Audio is signed, big-endian, interleaved L24 PCM at 48 kHz. Each packet represents 1 ms, or 48 sample frames per channel. RTP timestamps advance by 48 for each packet.

L24 carriage in RTP is specified by RFC 3190. RTP itself is specified by RFC 3550. SDP is currently specified by RFC 8866, which obsoletes RFC 4566.

This is useful for developing packet parsing, multicast reception, channel mapping, sequence-gap detection and jitter-buffer behavior. It is not sufficient to claim AES67 interoperability.

## Synchronization and clock drift

Professional audio devices do not run at exactly the same physical sample rate. Without a shared clock or active correction, a receiver buffer will eventually underflow or overflow even when no packet is lost.

An AES67 endpoint uses the applicable PTP profile to relate RTP media time to the network clock. Hardware timestamping and PTP-aware switches can improve timing performance, but the exact requirements and selected implementation must be validated against the normative standards.

For early OpenStageMix experiments, the Python sender uses a free-running local clock. A prototype receiver may therefore need controlled sample-rate correction or may only be suitable for short functional tests.

## SDP and SAP

SDP describes a stream; it does not transport the audio. A description typically provides the multicast or unicast address, UDP port, RTP payload mapping, sample rate, channel count and clock-related attributes.

SAP can periodically announce SDP descriptions on a multicast network. The V2 generator writes local SDP files and can optionally send SAP announcements; manual SDP transfer remains available.

## AES67 and Dante

AES67 is an interoperability standard. Dante is a commercial audio-networking ecosystem with its own discovery, routing and management facilities. Some Dante products provide an AES67 interoperability mode, but Dante and AES67 are not interchangeable names, and support must be checked for each device and configuration.

OpenStageMix favors openly documented interfaces. It may interoperate with equipment that exposes a compatible AES67 stream without implementing proprietary Dante control functions.

## Current OpenStageMix status

| Capability | Status |
|---|---|
| RTP v2 packet generation | Implemented in the Python test generator |
| 48 kHz L16/L24 multicast audio | Implemented for functional testing, 1–32 channels |
| Local SDP file generation | Implemented |
| Sequence and timestamp checking | Implemented in the Python checker |
| PTP synchronization | Built-in software PTPv2 grandmaster and monitor, tested against LinuxPTP on virtual links; external LinuxPTP/CLOCK_TAI integration; neither validated on real hardware |
| SAP transmission/discovery | Optional SAP announcements implemented; discovery receiver not implemented |
| RTCP | Not implemented |
| AES67 interoperability test | Not performed |
| AES67 compliance/certification claim | None |

The accurate description today is: **OpenStageMix includes an experimental RTP/L16/L24 V2 test generator with optional SAP and external PTP clock integration. Full AES67 interoperability is a future goal.**

## Proposed path to interoperability

1. Verify RTP/L24 packet format, channel order and SDP with independent analysis tools.
2. Add a PTP-capable clock source and document the selected AES67 timing profile.
3. Relate RTP timestamps and SDP clock attributes to the synchronized media clock.
4. Add session announcement or a documented connection-management workflow.
5. Test receiver behavior for packet loss, reordering, clock changes and source restarts.
6. Exchange streams with at least two independent AES67 implementations.
7. Publish packet captures, configurations, measured latency and known limitations.

## Network guidance

- Begin on a dedicated wired Ethernet test network.
- Use managed switches with appropriate multicast support when scaling beyond a simple bench.
- Configure IGMP snooping and a querier deliberately; do not assume multicast will behave well on every switch.
- Keep audio traffic off an uncontrolled public or office network.
- Measure packet loss, inter-arrival jitter and buffer occupancy rather than relying only on audible results.
- Treat Wi-Fi as a separate experiment; successful wired AES67 transport does not prove wireless reliability.

AES67 transport is normally intended for trusted professional networks. Do not assume that the base workflow provides authentication, confidentiality or protection against malicious senders.

## Primary references

- [AES67-2023 listing and abstract — Audio Engineering Society](https://aes.org/publications/standards-store/)
- [RFC 3550 — RTP: A Transport Protocol for Real-Time Applications](https://www.rfc-editor.org/rfc/rfc3550.html)
- [RFC 3190 — RTP payload format for 20- and 24-bit linear sampled audio](https://www.rfc-editor.org/rfc/rfc3190.html)
- [RFC 8866 — Session Description Protocol](https://www.rfc-editor.org/rfc/rfc8866.html)
- [RFC 2974 — Session Announcement Protocol](https://www.rfc-editor.org/rfc/rfc2974.html)
- [IEEE 1588-2019 — Precision Time Protocol](https://standards.ieee.org/ieee/1588/6825/)

This documentation summarizes public material and does not reproduce the normative AES67 specification.
