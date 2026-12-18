# Audiocom A264 / B-series as a potential AES67 hardware source

**Status: vendor-document review only; not purchased, tested or endorsed.**  
Reviewed: 2026-12-17.

## Motivation

A small venue may already have an analog mixer and be unable to justify a digital console. OpenStageMix could use a passive microphone split and separate preamps, or buffered pre-fader channel taps (only after inspecting the mixer), followed by multichannel ADCs and a dedicated Audio-over-IP transmitter. The house mix must remain operational independently of the experimental monitoring system.

A dedicated AES67 source would also provide an independent test peer for the ESP32 receivers and Python RTP generator, potentially removing the Linux gateway from this particular signal path. It does not change the current project milestones or establish AES67 interoperability.

## A264 hardware findings

Source: Audiocom *A264 Hardware Manual*, rev. 1.0, dated 2026-07-30, especially sections III–IX; see the official product page below for the English PDF.

| Item | Vendor documentation |
| --- | --- |
| Digital channels | 64 input / 64 output (channel count at each rate needs confirmation) |
| Sample rates | 48 and 96 kHz |
| Sample representation | 24-bit PCM; 32-bit serial slots; documented support for 16/24-bit serial samples |
| Serial formats | I2S, TDM4/8/16 |
| Serial data | Eight SDIN and eight SDOUT lines |
| Clocking | Onboard VCXO; module-generated MCLK, SCLK and LRCLK; external clock options |
| Network | Gigabit-capable RGMII/MII interface; external Ethernet hardware required for the bare module |
| Protocol | Vendor claims XDante and AES67, including multicast |
| Control interfaces | UART, SPI, I2C; web configuration advertised |
| Supply / logic | Main 3.3 V supply; nominal 3.3 V serial logic |
| Mixing | No integrated mixer per hardware manual |
| Latency | Vendor lists 0.25/0.5/1/2/5 ms settings; not measured end-to-end latency |

The 124-contact edge connector uses vendor-specific assignments; it must not be plugged into a conventional computer Mini-PCI slot.

Selected pin references (verify against the manual and actual PCB revision before wiring):

| Signal | Pin(s) |
| --- | --- |
| MCLK | 76 |
| SCLK | 70 |
| LRCLK / LRCLK_IN | 82 / 80 |
| SDIN0–3 | 105, 107, 109, 111 |
| SDIN4–7 | 115, 117, 119, 121 |
| SDOUT0–3 | 85, 87, 89, 91 |
| SDOUT4–7 | 95, 97, 99, 101 |
| MUTE (clock sync status) | 65 |
| I2C SDA / SCL | 50 / 52 |

Do not treat this subset as a complete wiring guide. Confirm the power current, required grounds, logic levels, clock configuration and network reference design with the vendor.

## Six-channel proof of concept

Proposed topology (not tested):

```mermaid
flowchart LR
    A[Six analog channel signals] --> B[Three stereo PCM1808 ADCs]
    B -->|Three I2S data lines| C[A264]
    C -->|Common audio clocks| B
    C --> D[Ethernet PHY or reference carrier]
    D --> E[Wired network]
    E --> F[ESP32 personal monitor receivers]
```

For 48 kHz, stereo I2S with 32-bit slots, the expected bit clock is 3.072 MHz (64 × Fs), and a 256 × Fs master clock is 12.288 MHz. Texas Instruments documents 24-bit I2S slave operation for PCM1808 at 64 bit clocks per frame and support for 256 × Fs system clock. A shared clock source should prevent independent ADC sample-rate drift.

Candidate mapping: ADC 1–3 data outputs to SDIN0–2 respectively; distribute MCLK, SCLK and LRCLK from the module to all ADCs configured as slaves. Confirm that the firmware supports concurrent stereo inputs, channel-to-network mapping, I2S bit alignment, and the clock direction/configuration. Off-the-shelf PCM1808 boards may require changes to use external clocks. Validate analog input conditioning, clock fan-out, grounding, and power integrity.

The module does not replace microphone preamplifiers, high-impedance instrument DI inputs, ADCs, or the house mixer. This is an alternative architecture, not an implemented system.

## Other Audiocom candidates

| Model | Vendor-listed features | Relevance |
| --- | --- | --- |
| A408 | 8 × 8; 100 Mbit/s; XDante/AES67 | Suitable channel count for a small source prototype |
| B204 | 32 × 32; Gigabit; VCXO; AES67 | Alternative native AES67 candidate; carrier required |
| B217 | 32 × 32; integrated Gigabit RJ45; AES67 | Promising simpler network integration; analog/digital interface manual still needs review |

The B-series advertised minimum latency of 80 µs is a vendor setting/claim, not established application latency. The A264 listing observed at CAD 157.99 plus shipping is indicative only; obtain quotations for modules, carrier boards and ADC solutions. No vendor firmware should be assumed open-source.

## Validation checklist

- [ ] Obtain prices, full carrier/reference schematics, firmware documentation and configuration tools.
- [ ] Confirm channel counts at each sample rate and available I2S/TDM modes on each hardware revision.
- [ ] Confirm PTPv2 profile, domain, master/slave roles and audio clock recovery; test clock drift and loss of sync.
- [ ] Verify RTP L24/L16 format, network byte order, channel order, packet duration, multicast addresses/ports, and SDP/SAP or another documented discovery mechanism.
- [ ] Demonstrate configuration and interoperability without requiring proprietary Dante transport or licensing for the AES67 path.
- [ ] Capture packets using Wireshark; compare against the project generator and independent AES67 equipment.
- [ ] Test six independently identifiable audio channels at 48 kHz and measure analog-input-to-receiver-output latency, jitter, packet loss and long-duration stability.
- [ ] Validate startup/reconnect/mute behavior; use a wired baseline before any Wi-Fi experiment.
- [ ] Keep house sound and a safe fallback monitoring path independent of prototype failures.

## References

- [Audiocom A264 product page and English hardware manual link](https://www.audiocom.cn/ProductDetails?product_id=73)
- [Audiocom A408](https://www.audiocom.cn/ProductDetails?product_id=71)
- [Audiocom B204](https://www.audiocom.cn/ProductDetails?product_id=68)
- [Audiocom B217](https://www.audiocom.cn/ProductDetails?product_id=67)
- [Audiocom development carrier](https://www.audiocom.cn/ProductDetails?product_id=77)
- [Audiocom software and downloads](https://www.audiocom.cn/Download)
- [Texas Instruments PCM1808 datasheet](https://www.ti.com/lit/ds/symlink/pcm1808.pdf)
- [OpenStageMix AES67 project status](protocols/AES67.md)

The A264 manual is linked from the product page; direct PDF access may be restricted by the vendor's hosting server. This document paraphrases technical findings rather than redistributing the manual.
