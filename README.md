# OpenStageMix

**An open-source audio toolkit for musicians, worship teams, churches and small bands.**

OpenStageMix brings together three complementary modules: personal in-ear monitoring, wireless microphone transmission and individual music practice. The aim is affordable, interoperable tools that can grow from home practice to group rehearsals and live performance.

**Status: research and early prototyping. None of the three modules is ready for live production.**

## Project modules

| Module | Purpose | Current status |
|---|---|---|
| [OpenStageMix — personal monitoring](docs/ARCHITECTURE.md#personal-monitoring) | Each musician receives separate audio channels and builds an independent stereo IEM mix. | Network/audio experiments and Python simulator; physical end-to-end latency and reliability remain unvalidated. |
| [OpenStageMic — wireless microphone](docs/OPENSTAGEMIC.md) | Battery-powered mono headset microphone transmitter and receiver connected to an analog or digital mixer. | Hardware and transport design; no validated wireless microphone yet. |
| [OpenStagePractice — individual practice](docs/OPENSTAGEPRACTICE.md) | Browser-based multitrack player, personal mix, synchronized scores and later rehearsal integration. | Phase 0 prototype on a draft development branch. WAV offline render tests pass; AAC/M4A decoding on the current CI browser fails. |

## System architecture

```mermaid
flowchart TD
    MIC[OpenStageMic headset + transmitter] -->|Experimental mono wireless link| RX[Microphone receiver]
    RX --> MIX[Analog or digital mixer]
    INST[Live instruments and microphones] --> MIX
    MIX -->|Multichannel capture when available| GW[Linux monitoring gateway]
    GW -->|UDP/PCM; AES67 interoperability target| NET[Stage network]
    NET --> IEM1[ESP32 personal receiver 1]
    NET --> IEMN[ESP32 personal receiver N]
    IEM1 --> HP1[Individual stereo IEM mix]
    IEMN --> HPN[Individual stereo IEM mix]
    STORE[Private licensed audio + scores] --> PRACTICE[OpenStagePractice browser]
    PRACTICE -.->|Future shared song metadata / accompaniment integration| GW
```

The monitoring and microphone audio paths are separate from browser practice. A phone used to configure a receiver is a controller, not the live audio path. Future integration may share song metadata, channel identities and test signals; it does not imply a common real-time audio engine across browsers, Linux and ESP32.

## Design goals

- **Personal monitoring:** initially 16 channels (scale to 32), 48 kHz PCM, independent gain/pan/mute/master and eventually EQ. Wired Ethernet first; experimental 5 GHz Wi-Fi. Ambitious end-to-end latency target under 5 ms, not a guarantee. Aspirational receiver BOM under USD 50 bare hardware.
- **Wireless microphone:** single-channel capture via preamp/ADC, ESP32 RTP/UDP transport, receiver DAC/line output, low latency, battery operation and measured RF reliability.
- **Practice:** browser-local multitrack rendering, tempo/key adjustments, loops, synchronized scores and offline use. A private Nextcloud library and a static web server are planned; musical content is not part of the open-source repository.
- **Common:** documented interfaces, interchangeable hardware, reproducible tests, small commits and measurable acceptance gates.

## Getting started

- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Documentation index](docs/README.md)
- [Technical targets and acceptance tests](docs/REQUIREMENTS.md)
- [Development roadmap](docs/ROADMAP.md)
- [Personal monitoring latency budget](docs/performance/LATENCY_BUDGET.md)
- [Draft native wire protocol](protocol/README.md)
- [AES67 introduction and project status](docs/protocols/AES67.md)
- [PC simulator](simulator/README.md)
- [Hardware candidates](hardware/README.md)
- [Measurement plan](tests/README.md)
- [OpenStageMic design](docs/OPENSTAGEMIC.md)
- [OpenStagePractice design and tablet test instructions](docs/OPENSTAGEPRACTICE.md)
- [Practice proof of concept (draft PR #5)](https://github.com/Vorms/OpenStageMix/pull/5)
- [Contributing](CONTRIBUTING.md)

The first monitoring milestone remains a two-channel Linux-to-ESP32 wired experiment. See the architecture before purchasing hardware. USB multichannel capture from a mixer such as the XR18 is a candidate, not tested compatibility. ADAT and AES67 are future interfaces; the native UDP prototype protocol is not AES67.

## Call for contributors

We welcome embedded C/C++, Linux audio, browser audio/TypeScript, ESP32 and networking developers, PCB/DSP engineers, sound technicians and musicians. Contributions can include compatibility measurements, design reviews, documentation, accessibility feedback or implementation. Open an issue with the module, hardware/browser and reproducible results.

## License

Proposed licensing for maintainer approval before public release: Apache-2.0 for software and protocol implementation; CC BY 4.0 for documentation and hardware design files initially. See [licensing notes](docs/LICENSING.md). No third-party firmware, vendor protocols or trademarks are claimed as project property. Do not commit purchased music, private recordings, personal data or credentials; only explicitly redistributable test material.

## Disclaimer

Experimental equipment must not be relied on for live performance or hearing protection. Use conservative output levels, a tested limiter and a fallback monitor system. Product names identify potential interoperability targets only.
