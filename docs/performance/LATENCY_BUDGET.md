# Latency budget

OpenStageMix has an ambitious research target of less than 5 ms end to end. This is not yet a measured result or a promise. The target must be decomposed and tested on real hardware under realistic load.

## Measurement boundary

The primary end-to-end measurement is:

> analog signal at the gateway input to analog signal at the receiver headphone output

That boundary includes conversion, host buffering, packetization, network transit, receiver buffering, mixing and output conversion. Software timestamps alone cannot establish the complete audio latency.

## Initial engineering budget

| Stage | Aspirational budget | Main variables |
|---|---:|---|
| Input ADC and source interface | 0.5–1.5 ms | Converter, USB/ADAT/AES67 source and source buffering |
| Linux capture and scheduling | 0.5–1.5 ms | ALSA period, USB transactions, XRUN avoidance and scheduler jitter |
| Packetization | 0.5–1.0 ms | Frames per packet and alignment to capture periods |
| Wired network transit | <0.5 ms | Switches, queueing, multicast configuration and load |
| Receiver jitter buffer | 1.0–3.0 ms | Packet jitter, clock drift, desired dropout resistance |
| Mix, I2S/DMA and output DAC | 0.5–1.5 ms | DSP block size, DMA depth and converter filters |

These ranges overlap and do not add up to a guaranteed design. A robust implementation may require more than 5 ms, particularly over Wi-Fi. Reliability and clean recovery take priority over meeting a headline number.

## Why packet duration matters

At 48 kHz:

- 48 frames represent 1 ms;
- 24 frames represent 0.5 ms;
- 96 frames represent 2 ms.

Short packets reduce packetization delay but increase packet rate, interrupts, headers and scheduling pressure. The best value must be measured on both Linux and the selected ESP32 receiver.

The Python RTP/L16/L24 V2 generator defaults to 48 frames per packet (1 ms) and supports shorter packet times. User-space scheduling can skip overdue slots or add jitter; use the generator for functional tests, not authoritative physical-latency measurements.

## Jitter, loss and reliability

A jitter buffer trades latency for resilience. A one-packet buffer cannot absorb a packet that arrives more than one packet interval late. A deeper buffer tolerates more variation but directly increases monitoring delay.

Each test should record at least:

- packets received, lost, duplicated, late and reordered;
- inter-arrival time distribution and worst observed gap;
- jitter-buffer minimum, maximum and average fill;
- underflow, overflow and resynchronization events;
- ALSA XRUNs and task deadline misses;
- clock-correction activity;
- audible mute, concealment and recovery behavior.

Packet retransmission is generally not useful inside a very small live-audio latency budget because a resent packet may arrive after its playback deadline.

## Clock drift

Two nominal 48 kHz oscillators will differ slightly. A fixed-size receiver buffer therefore changes fill level over time even on a perfect network. Long-duration testing must distinguish network jitter from sample-clock drift.

Candidate strategies include:

- use a shared synchronized media clock;
- discipline the receiver audio clock from PTP;
- apply a controlled asynchronous sample-rate correction;
- use bounded correction for prototypes and document its artifacts.

Dropping or duplicating samples without smoothing is not an acceptable final strategy for musician monitoring.

## Test phases

1. **Loopback validation:** verify packet structure and counters on one PC.
2. **Wired digital path:** generator to receiver with timestamps and GPIO markers.
3. **Analog loop measurement:** feed a pulse or coded signal through input and output converters and measure with a two-channel oscilloscope or audio interface.
4. **Load test:** run all channels and multiple receivers for several hours.
5. **Fault test:** introduce packet loss, reordering, congestion, cable interruption and source restart.
6. **Wireless feasibility:** repeat separately on a dedicated 5 GHz network if suitable hardware is available.

## Reporting results

Every published latency result should include:

- exact source, gateway, switch, receiver, DAC and firmware versions;
- sample format, sample rate, channel count and packet duration;
- unicast or multicast mode;
- buffer and DMA settings;
- measurement boundary and instrument;
- minimum, median, 95th/99th percentile and maximum where applicable;
- packet-loss and recovery observations;
- raw data or capture files when practical.

Until such a report exists, the repository should continue to describe sub-5-ms latency as a research target only.
