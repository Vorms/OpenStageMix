# Behringer XR18 USB latency — vendor guidance

Status: vendor guidance received; measurement still required.

On 11 December 2026, Music Tribe Technical Support replied to an OpenStageMix inquiry about using the Behringer XR18 as a multichannel USB audio source for a low-latency personal monitoring system.

## What Behringer confirmed

- Behringer does **not publish a measured XLR-input-to-USB latency figure for the XR18**.
- As a reference only, the published internal latency for the X32 family is about **0.8 ms** from a local input, through channel and bus processing, to a local output. This must not be treated as an XR18 USB latency specification.
- In a Linux USB audio path, much of the total delay depends on the host computer and the ALSA/JACK buffer configuration, especially the period size and number of periods.
- Linux is not officially supported for Behringer USB interfaces, although many users operate them through class-compliant ALSA/JACK configurations.
- A wired system using small buffers may be able to meet a **10 ms round-trip target**, but this is not a guarantee. USB capture, host DSP, transport and receiver playback each add buffering.
- For a wireless receiver, the radio link is expected to be the largest single source of delay.

## Recommended measurement

Behringer recommended measuring the complete round trip on the actual XR18 and Linux computer:

1. Connect a mixer output to a mixer input using a short cable.
2. Route that input to USB.
3. Route the USB return back to the selected mixer output.
4. Run `jack_iodelay` on Linux.
5. Record the sample rate, JACK period size, number of periods, XR18 routing and measured round-trip latency.

The round-trip result is the relevant system figure because the musician hears the signal only after capture, computer processing, transport and playback.

## Interface constraints relevant to OpenStageMix

- The XR18 Ethernet connector carries remote-control traffic, not multichannel audio.
- Ultranet transports audio over RJ45, but its protocol is proprietary and Behringer does not publish its specification or support third-party implementations.
- Behringer suggested POWERPLAY P16 as a commercial comparison point: it provides 16-channel personal mixes and is specified by the vendor at under 1 ms system latency.
- An ESP32-S3 USB full-speed interface (12 Mbit/s) is insufficient for 16 channels at 24-bit/48 kHz, whose raw audio payload alone is about 18.4 Mbit/s.
- The ESP32-P4 high-speed USB host is the more appropriate ESP32 candidate for direct multichannel USB experiments.

## OpenStageMix implications

1. Do not claim an XR18 USB latency value until it has been measured.
2. Use `jack_iodelay` round-trip results as the baseline for the Linux gateway.
3. Test several ALSA/JACK buffer configurations and document xruns as well as latency.
4. Keep wired Ethernet as the reference transport before evaluating Wi-Fi.
5. Treat Ultranet as a closed interoperability target, not as the OpenStageMix transport protocol.
6. Compare the complete prototype against the P16 on latency, channel count, flexibility and cost.

## Follow-up

The project has asked Music Tribe for the XR18 remote-control protocol documentation. Any document received should be reviewed for redistribution terms before being committed to this repository.

## Source

Music Tribe Technical Support, support case #155854, response dated 11 December 2026. This page summarizes the technical guidance; it does not reproduce the private email or imply endorsement of OpenStageMix by Behringer or Music Tribe.
