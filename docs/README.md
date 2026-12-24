# OpenStageMix documentation

This directory explains the design, experiments and interoperability goals of OpenStageMix. Documentation is versioned with the code so that technical changes can be reviewed in pull requests.

OpenStageMix is in the research and prototyping phase. Statements marked as targets are not measured results or compatibility claims.

## Start here

- [Architecture](ARCHITECTURE.md) — Linux gateway, receiver, control and interfaces.
- [Requirements](REQUIREMENTS.md) — technical targets and acceptance criteria.
- [Roadmap](ROADMAP.md) — gated development milestones.
- [Latency budget](performance/LATENCY_BUDGET.md) — where delay is introduced and how it will be measured.
- [AES67 introduction](protocols/AES67.md) — the standard, related protocols and the current OpenStageMix status.
- [XR18 USB latency guidance](BEHRINGER_XR18_USB_LATENCY.md) — vendor information and what still requires measurement.
- [Audiocom AES67 hardware source candidates](AUDIOCOM_AES67_MODULES.md) — A264 I2S/TDM findings, analog mixer integration and validation plan.
- [OpenStageMic](OPENSTAGEMIC.md) — proposed single-channel wireless headset microphone experiment, hardware choices and validation plan.
- [Licensing](LICENSING.md) — proposed licenses for software, documentation and hardware.

## Protocols

OpenStageMix currently has two distinct transport experiments:

1. [OSM-P0](../protocol/README.md), a small native UDP/PCM research protocol. It is not RTP or AES67.
2. The [Python RTP/L16/L24 V2 generator](../simulator/src/README.md), with variable channel counts, optional SAP, a built-in software PTPv2 grandmaster and experimental external Linux PTP clock integration. RTCP and demonstrated real-hardware PTP interoperability are still absent.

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
