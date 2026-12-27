# OpenStageMic — a single-channel wireless microphone experiment

**Status: proposed research prototype; no working wireless microphone, measured latency, battery life or AES67 compliance is claimed.**  
Date: 2026-12-19

## Motivation

OpenStageMix is organized into three complementary modules: personal monitoring, OpenStageMic wireless microphone and [OpenStagePractice](OPENSTAGEPRACTICE.md) individual rehearsal. **OpenStageMic** will investigate a battery-powered headset microphone transmitter and a receiver connected to an existing analog or digital mixer.

A mono stream is a useful intermediate step: it exercises I2S capture/playback, RTP/UDP packetization, buffering, packet-loss handling, wireless scheduling and media-clock management without the initial load of 16 channels. The resulting modules can be reused in the main monitoring project. The existing wired OpenStageMix milestones remain unchanged.

## Proposed system

```mermaid
flowchart LR
  A[Headset microphone] --> B[Mic bias / preamp / ADC]
  B -->|I2S| C[ESP32 transmitter]
  C -->|RTP over UDP / Wi-Fi| D[ESP32 receiver]
  D -->|I2S| E[DAC / analog output]
  E --> F[Analog or digital mixer]
```

The transmitter should have a protected rechargeable battery, USB-C charging, power and mute controls, a clip-on enclosure, and a microphone input compatible with the actual headset wiring and bias requirements. The receiver can be USB-powered and initially use a mono 6.35 mm line connection; a balanced XLR option would require an appropriate output stage or DI with phantom-power protection. A headphone output is not automatically a professional balanced line output: verify signal level, grounding and noise.

## Transport profile

Start with free-running RTP using the same payload conventions as the existing [V2 Python generator](../simulator/src/README.md). Target the AES67 baseline profile rather than inventing a second audio wire format.

| Parameter | Proposed setting |
| --- | --- |
| Channels | 1 (mono) |
| Sample rate | 48 kHz |
| Encoding | Signed linear PCM, L16 initially; L24 next |
| Byte order | Big-endian, two's complement |
| Packet time | 1 ms |
| Samples per packet | 48 |
| Audio payload | 96 bytes (L16) / 144 bytes (L24) |
| UDP payload incl. 12-byte RTP header | 108 / 156 bytes |
| Audio-only data rate | 0.768 / 1.152 Mbit/s |
| Packet rate | 1,000 packets/s |
| RTP fields | Version 2, configurable dynamic payload type (96 in current generator), sequence number, media timestamp and SSRC |
| Timing | Free-running initially; PTPv2 and media clock synchronization to be investigated |

The audio-only bitrate excludes transport headers and wireless airtime. In particular, small packets at 1,000 packets/s can impose significant Wi-Fi overhead. Benchmark UDP unicast first, then multicast with explicit IGMP membership and a dedicated AP. ESP-NOW may be evaluated separately, but native ESP-NOW frames are not IP or AES67; it is not the baseline for this experiment.

RTP/L16/L24 with these parameters does not, by itself, constitute a compliant AES67 endpoint. SDP clock signaling, the relevant PTP profile, media synchronization and independent interoperability tests are required. See [AES67 overview](protocols/AES67.md).

## Hardware: two approaches

| | Modular M5Stack | Custom assembly |
| --- | --- | --- |
| Controller | CoreS3 SE (ESP32-S3) | ESP32-S3 or an ESP32-C5 board for experimental 5 GHz |
| Audio input/output | M144 ES8388 audio module: external TRS mic input and TRRS headset interface | WM8960 Audio Board or ES8388 breakout with verified external microphone input; PCM5102A DAC for a receive-only prototype |
| Power | Bottom3 battery / charging base (500 mAh nominal) | Protected rechargeable cell, correctly rated charger and regulator; capacity selected after current measurement |
| Mechanical | Existing stackable cases; model a removable belt clip | Custom enclosure, potentially smaller, with strain relief |
| Trade-off | Rapid assembly, integrated screen and controls; M144 availability and complete stack compatibility must be checked | More wiring, analog/power design and mechanical work; flexible antenna placement and component selection |

The M144 has been marked end-of-life by its manufacturer; do not assume a reliable long-term supply. The M5Stack combination is a candidate, not a validated assembly. The Cardputer ADV is also a possible assembled receiver (headphone output only; not an external microphone input). For the WM8960, distinguish the external-headset-capable **Audio Board (15019)** from the Raspberry Pi **Audio HAT**, which does not expose a headset microphone input. The latter can still be used with its onboard microphone for bench validation.

Prototype first with hardware already available or ordered: ESP32-S3 boards, ESP32-A1S Audio Kit, WM8960 modules, PCM5102A/UDA1334A DACs and microphone preamps. An I2S DAC alone cannot capture microphone audio. Check actual board revisions, I2S pin assignments, shared clocks, analog gain and mic bias before connecting a headset.

## Implementation and test plan

1. Start with the existing Python sender; receive one channel on an ESP32 and play it through I2S. Use a known tone, silence or impulse.
2. Implement a hardware transmitter with ADC blocks from I2S DMA and a bounded transmit queue. Separate real-time audio processing from networking and diagnostics; avoid allocation or blocking in the audio path.
3. Reuse RTP parsing/packetization, sequence-gap/wrap handling, timestamps and stream metadata. Use a bounded jitter buffer and record loss, reordering, late packets, buffer occupancy and underruns/overruns.
4. Test the transmitter and receiver over a dedicated network. Compare wired baseline where Ethernet is available, ESP32-S3 2.4 GHz Wi-Fi, and ESP32-C5 5 GHz Wi-Fi with suitable hardware. Measure unicast versus multicast and disable Wi-Fi power saving for latency experiments; re-evaluate its impact on battery life.
5. Verify recorder/playback clocks over long runs. Investigate drift correction (e.g. adaptive resampling) before claiming continuous stable audio. Software PTP timestamps over Wi-Fi do not guarantee precise clock synchronization; measure offset and media-clock stability separately.
6. Measure actual analog-to-analog latency using a shared oscilloscope or audio interface and a known impulse; report median, tail latency, worst observed latency and dropouts. Test with movement, body shadowing and representative interference.
7. Implement and test required AES67 timing, SDP and interoperability functions against independently implemented endpoints before making compliance claims.
8. Only after electrical/RF validation, compare modular and custom hardware, measure operating current and runtime, and design a removable belt mount with access to charging, connectors and antenna clearance. Publish the validated BOM and mechanical sources (STEP/STL or parametric CAD).

### Example bench command

Run from `simulator/src` using the actual local interface IPv4 address instead of the example address:

```sh
python3 OpenStageMix.py --ip 192.168.1.20 --channels 1 --bits 16 --packet-us 1000 --seconds 30
```

Use `--bits 24` for the L24 test. The default multicast group for this single flow is 239.69.0.1, UDP port 5004. The existing Python checker verifies generator transport, not physical audio latency. On Windows use `py -3` instead of `python3`.

## Research targets (not results)

- Initial end-to-end latency: 5–10 ms; stretch goal under 5 ms, subject to measured reliability.
- Range: investigate up to 30 m under realistic indoor conditions.
- Runtime: target four hours or more; select battery based on measured average and peak current.
- Stable audio across a full rehearsal-length run with documented loss, drift and dropout metrics.

No prototype should be relied upon for a live performance until reliability, electrical safety and fallback procedures are validated. Use conservative playback levels and a tested limiter for earphones. Future work may combine the microphone uplink with a personal IEM downlink in one bodypack; duplex RF airtime and monitoring latency must be evaluated separately.

## References

- [M5Stack M144 audio module](https://docs.m5stack.com/en/module/Module_Audio)
- [M5Stack Bottom3](https://docs.m5stack.com/en/base/Base_M5GO_Bottom3)
- [M5Stack Cardputer ADV](https://docs.m5stack.com/en/core/Cardputer-Adv)
- [Waveshare WM8960 Audio Board](https://www.waveshare.com/wm8960-audio-board.htm)
- [Waveshare WM8960 Audio HAT](https://www.waveshare.com/wiki/WM8960_Audio_HAT)
- [RFC 3550 (RTP)](https://www.rfc-editor.org/rfc/rfc3550.html)
- [RFC 3190 (L24)](https://www.rfc-editor.org/rfc/rfc3190.html)
- [Existing OpenStageMix AES67 notes](protocols/AES67.md)
