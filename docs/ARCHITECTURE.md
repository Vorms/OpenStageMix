# Architecture

## Three complementary modules

- **Personal monitoring:** Linux gateway distributes real instrument inputs to individual ESP32 receivers for local stereo IEM mixing.
- **OpenStageMic:** independent mono wireless microphone uplink to the mixer; see [design](OPENSTAGEMIC.md).
- **OpenStagePractice:** static web client, browser-local audio engine and private content library; see [design](OPENSTAGEPRACTICE.md).

Common contracts can describe track IDs, song timing, channel metadata and test signals. Browser Web Audio scheduling is not the same as RTP media-clock synchronization. The practice module does not need the stage network, mixer or ESP32 for individual rehearsal. Later interoperability is planned, not implemented.

## Personal monitoring

### Linux gateway

A fanless Linux PC captures separate PCM channels using ALSA (USB Audio initially). Keep capture and packet transmission off the web/control thread. Use bounded buffers, monotonic timestamps, preallocated memory, and track XRUNs. Compare period sizes such as 48, 96 and 128 frames at 48 kHz; verify actual device constraints rather than assuming the requested period is accepted. Avoid resampling initially. Start with ordinary Linux and measure before considering real-time scheduling or PREEMPT_RT.

Normalize capture into interleaved signed PCM16 at 48 kHz. Packetize and send over UDP; sequence and sample counters expose loss and discontinuities. Start with unicast to one wired receiver. Evaluate multicast for wired fan-out and compare Wi-Fi multicast against unicast under real load.

### Personal receiver

Candidate platforms: ESP32-P4 with Ethernet hardware for wired experiments; ESP32-S3 or ESP32-C5 with suitable board/network and audio interfaces. C5 is attractive for 5 GHz experiments; exact SDK, I2S, memory and throughput capabilities must be verified on each selected board. P4 wireless experiments may use a companion radio if supported. Do not assume all development boards expose the same interfaces.

Use ESP-IDF/FreeRTOS initially, optionally integrated with PlatformIO after toolchain verification. Separate network ingest, jitter buffering, mixer, I2S/DMA output and control. No allocation, blocking network I/O, or flash writing in the audio processing path.

For each audio frame:
1. Convert each channel to wider internal representation.
2. Apply smoothed channel gain and pan.
3. Accumulate left/right with sufficient headroom.
4. Apply master gain and limiter; saturate before integer output.
5. Send stereo PCM to an I2S DAC and suitable headphone amplifier.

Use a small adaptive jitter buffer and monitor fill level. Independently clocked capture and playback will drift: prototype a controlled adaptive resampler or clock correction, measure artifacts and avoid unplanned sample slips. On packet loss use a bounded concealment strategy; on prolonged outage ramp to mute. Reconnect with a controlled fade-in. No replay of stale audio.

### Control

Each receiver serves a small local browser UI: channel labels, gain, mute, pan, master, presets and status. Web control is independent of UDP audio and commits parameters atomically at block boundaries. Authenticate write access or use per-device pairing; isolate the stage network, disable internet exposure by default. Consider centralized device discovery later.

### Interfaces and compatibility

- USB Audio: first target, with XR18 as a candidate. Verify direct per-channel routing, sample rate, Linux support and USB buffering.
- ADAT: needs an appropriate host interface or purpose-built hardware; not a direct I2S connection.
- AES67: future interoperable gateway input requiring RTP, discovery/session configuration, compatible payload formats and clock handling. An arbitrary UDP PCM stream is not AES67.
- Network: start with wired Ethernet. Dedicated access point, survey radio conditions, test multicast reliability, rate selection, power save and roaming before approving wireless use.

### Open decisions

- Receiver platform and DAC/headphone amplifier.
- Gateway capture period and buffer depth.
- Unicast vs multicast per environment.
- Clock drift correction and packet-loss concealment.
- Discovery, control authentication and receiver pairing.
- Whether to add direct standards-based reception on receivers later.
