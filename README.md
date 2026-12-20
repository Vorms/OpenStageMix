# OpenStageMix

**Open-source personal monitoring for musicians.**

OpenStageMix aims to make independent in-ear monitoring (IEM) affordable for small churches, worship teams, bands and independent musicians. Each musician receives individual audio channels and creates a personal stereo mix without consuming a dedicated mix bus on the main console.

**Status: design and research. No working system or measured latency is claimed yet.**

## Design goals

- 16 independent channels initially, expandable to 32.
- 48 kHz PCM, with 16-bit transport for the initial prototype and optional 24-bit support.
- Under 5 ms end-to-end latency as an ambitious research target, not a guarantee.
- A reliable wired Ethernet baseline and experimental 5 GHz Wi-Fi.
- A Linux audio gateway, with an ESP32-based personal receiver and local stereo mixing.
- Independent gain, pan, mute, master level and eventually EQ per musician.
- Smartphone-friendly local web control; the phone is a controller, not the audio path.
- Open, documented transport and interchangeable hardware.
- Affordable receiver hardware; initial aspirational BOM under USD 50, excluding earphones, enclosure, power and shipping.

## Architecture

```mermaid
flowchart TD
    A[Digital mixer / audio interface] -->|USB Audio initially| B[Linux audio gateway]
    C[ADAT interface or AES67 source - future] -.-> B
    B -->|UDP PCM over Ethernet| D[Network switch / dedicated access point]
    D --> E[ESP32 receiver 1]
    D --> F[ESP32 receiver 2]
    D --> G[ESP32 receiver N]
    E --> H[Local stereo mix + I2S DAC]
    F --> I[Local stereo mix + I2S DAC]
    G --> J[Local stereo mix + I2S DAC]
    H --> K[Musician 1 IEM]
    I --> L[Musician 2 IEM]
    J --> M[Musician N IEM]
    N[Phone browser] -.-> E
```

USB multichannel capture from a mixer such as the Behringer XR18 is a candidate first integration. Actual routing, capture compatibility and latency must be tested. ADAT and AES67 are optional future input paths; the native prototype protocol is not AES67.

## Getting started

There is no firmware to flash yet. The first milestone is a two-channel Linux-to-ESP32 wired audio experiment. See the architecture and roadmap before purchasing hardware.

- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Documentation index](docs/README.md)
- [AES67 introduction and project status](docs/protocols/AES67.md)
- [OpenStageMic — proposed single-channel wireless microphone experiment](docs/OPENSTAGEMIC.md)
- [Latency budget](docs/performance/LATENCY_BUDGET.md)
- [Technical targets and acceptance tests](docs/REQUIREMENTS.md)
- [Development roadmap](docs/ROADMAP.md)
- [Draft wire protocol](protocol/README.md)
- [Hardware candidates](hardware/README.md)
- [Measurement plan](tests/README.md)
- [PC simulator](simulator/README.md)
- [Contributing](CONTRIBUTING.md)

## Call for contributors

We welcome embedded C/C++ developers, Linux audio engineers, ESP32 and networking specialists, PCB designers, DSP developers, sound technicians and musicians willing to test prototypes. Contributions can be small: measurements, compatibility reports, design review, documentation or implementation.

Which mixer do you use? How many channels and personal mixes do you need? What latency, budget and reliability requirements matter most? Open an issue or, once enabled, use GitHub Discussions to share your experience.

## License

Proposed licensing for maintainer approval before public release: Apache-2.0 for software and protocol implementation; CC BY 4.0 for documentation and hardware design files initially. See [licensing notes](docs/LICENSING.md). No third-party firmware, vendor protocols or trademarks are claimed as project property.

## Disclaimer

Experimental equipment must not be relied on for live performance or hearing protection. Use conservative output levels, a tested limiter and a fallback monitor system. Product names identify potential interoperability targets only.
