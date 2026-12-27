# OpenStageMix documentation

This directory explains the design, experiments and interoperability goals of the OpenStageMix toolkit: personal in-ear monitoring, OpenStageMic wireless microphone and OpenStagePractice individual rehearsal. Documentation is versioned with the code so that technical changes can be reviewed in pull requests.

OpenStageMix is in the research and prototyping phase. Statements marked as targets are not measured results or compatibility claims.

## Start here

- [Architecture](ARCHITECTURE.md) — Linux gateway, receiver, control and interfaces.
- [Requirements](REQUIREMENTS.md) — technical targets and acceptance criteria.
- [Roadmap](ROADMAP.md) — gated development milestones.
- [Latency budget](performance/LATENCY_BUDGET.md) — where delay is introduced and how it will be measured.
- [AES67 introduction](protocols/AES67.md) — the standard, related protocols and the current OpenStageMix status.
- [XR18 USB latency guidance](BEHRINGER_XR18_USB_LATENCY.md) — vendor information and what still requires measurement.
- [Audiocom AES67 hardware source candidates](AUDIOCOM_AES67_MODULES.md) — A264 I2S/TDM findings, analog mixer integration and validation plan.
- [OpenStageMic](OPENSTAGEMIC.md) — proposed single-channel wireless headset microphone, hardware choices and validation plan.
- [OpenStagePractice](OPENSTAGEPRACTICE.md) — browser multitrack rehearsal, private library, proof-of-concept status and tablet testing.
- [Licensing](LICENSING.md) — proposed licenses for software, documentation and hardware.

## Protocols

The live audio modules currently have two distinct transport experiments:

1. [OSM-P0](../protocol/README.md), a small native UDP/PCM research protocol. It is not RTP or AES67.
2. The [Python RTP/L16/L24 V2 generator](../simulator/src/README.md), with variable channel counts, optional SAP, and experimental external Linux PTP clock integration. RTCP and demonstrated real-hardware PTP interoperability are still absent.

These experiments must not be described as certified or fully compliant AES67 implementations. AES67 interoperability is a future target that requires implementation work and tests with independent devices.

## Testing and implementation

- [Test strategy](../tests/README.md)
- [PC simulator](../simulator/README.md)
- [Firmware](../firmware/README.md)
- [Hardware](../hardware/README.md)
- [Contributing](../CONTRIBUTING.md)

## Documentation conventions

- **Implemented** means code exists in the repository.
- **Tested** means a reproducible test and result are published.
- **Target** means planned but not demonstrated.
- **AES67 compatible** must only be used after the relevant mandatory functions and interoperability tests are documented.

Corrections and practical measurements are welcome through GitHub issues, discussions and pull requests.

## Practice branch

The first Practice implementation is being reviewed in [draft PR #5](https://github.com/Vorms/OpenStageMix/pull/5). The architecture and status overview above is on the default branch; do not confuse design documentation with released software.
