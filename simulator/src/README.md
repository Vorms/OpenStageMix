# OpenStageMix V2 — configurable RTP/L16/L24 and experimental AES67 source

[Python source](OpenStageMix.py) · [Wire-format tests](test_OpenStageMix.py) · [Guide en français](#guide-en-français)

V2 (2026-12-15) extends the original free-running RTP test generator. It supports 1–32 channels, 1–8 per flow, 16/24-bit signed PCM in network byte order, 48 kHz, 125/250/500/1000 µs packets, optional SAP, editable DSCP and SDP clock descriptions. Both Linux and Windows can run the functional bench without additional Python packages. Experimental PTP operation requires Linux, an external PTP service and verified CLOCK_TAI synchronization. This is not a complete or certified AES67 implementation.

## Quick start

Python 3.9+; run from this directory. On Windows substitute `py -3` for `python3`.

Start the checker, then the transmitter in another terminal:

```sh
python3 OpenStageMix.py --ip 127.0.0.1 --channels 2 --bits 16 --check --seconds 15
python3 OpenStageMix.py --ip 127.0.0.1 --channels 2 --bits 16 --seconds 5
```

Use a real local IPv4 address (not the remote address) for a network bench. Join the multicast groups on the receiver with IGMP; listen on UDP 5004. Keep headphone volume at minimum before playback. Do not run this on an uncontrolled production network.

## Configuration matrix

| Target / test | Suggested arguments | Audio payload rate |
|---|---|---:|
| ESP32-S3 baseline | `--channels 1 --bits 16` | 0.768 Mb/s |
| ESP32-S3 stereo | `--channels 2 --bits 16` | 1.536 Mb/s |
| ESP32-S3 stress | `--channels 4 --bits 16` | 3.072 Mb/s |
| ESP32-S3 / C5 | `--channels 8 --bits 24` | 9.216 Mb/s |
| ESP32-C5 / P4 | `--channels 16 --bits 24` | 18.432 Mb/s |
| P4 wired stress | `--channels 32 --bits 24` | 36.864 Mb/s |

These are test scenarios, not validated board throughput. Test wired first, then a dedicated Wi-Fi AP; S3 supports 2.4 GHz only. With 1 ms packets, each flow emits 1,000 packets/s. Headers, Wi-Fi airtime and PTP add overhead.

| Argument | Default | Purpose |
|---|---|---|
| --ip | required | Local IPv4 interface |
| --channels | 16 | 1–32 independent source channels |
| --flow-channels | 8 | Max channels per multicast flow (1–8) |
| --bits | 24 | L16 or L24 |
| --packet-us | 1000 | 125, 250, 500, 1000 µs; baseline AES67 interoperability uses 1 ms |
| --port | 5004 | UDP port |
| --unicast DEST_IPV4 | off | Experimental single-flow free-running mode (no SAP/PTP) |
| --dscp | 34 | RTP priority marking (network may ignore it) |
| --mode | tone | tone or silence |
| --db | -30 | Peak dBFS per channel (-90 to -12) |
| --solo | 0 | 0 = all; otherwise only selected channel active |
| --seconds | 0 | 0 = until Ctrl+C |
| --drop | 0 | Omit one scheduled slot in N (N ≥ 2) |
| --jitter-us | 0 | Inject bounded random sending delay, ≤ half a packet interval |
| --drift-ppm | 0 | Simulate source frequency error (±2000 ppm) |
| --seed | 0 | Repeatable jitter |
| --sap | off | Advertise SDP on 239.255.255.255:9875 (local bench) |
| --sap-interval | 300 | Periodic announcement interval in seconds (≥300) |
| --sdp-dir | . | Output directory of generated SDP files |
| --ptp-gm | off | Actual PTP grandmaster clock identity, e.g. 00-11-22-FF-FE-33-44-55 (example only) |
| --ptp-domain | 0 | Clock domain |
| --check | off | Receive-only checker for this generator |

Use matching channel, flow, sample size and packet parameters on the checker. It checks fixed generator SSRCs, lengths, header, sequence gaps and timestamp continuity, and reports an RFC 3550-style interarrival jitter estimate (software timestamps). It is not a generic AES67 receiver, does not play audio or measure the jitter buffer, clock lock, or physical latency. Restart between tests. The sender skips overdue slots instead of deliberately catching up in bursts.

## Wire format

RTP v2, payload type 96, 12-byte header, no extensions. Sequence numbers (16 bits) and timestamp (32 bits) wrap. SSRC = 0x4F530001 + zero-based flow index. Default groups are 239.69.0.1 onward; each contains up to eight channels. RTP timestamp increases by frames/packet, shared across groups. All multibyte fields are big-endian. PCM is signed two's complement, interleaved by sample time: byte offset = 12 + (frame * channels_in_flow + local_channel) * (bits/8). No padding between samples. For 8 channels, L24, 1 ms, the UDP payload is 1164 bytes. For 2 channels, L16, 1 ms, it is 204 bytes.

Free-running SDP describes the actual format and identifies a local sender clock. SAPv1 announces this SDP on the dedicated local IPv4 administrative scope with TTL 1; no authentication, no automatic session withdrawal (listeners may retain stale sessions until timeout). Do not run multiple independent instances with the same group/SSRC. Announcements are optional, not a universal discovery mechanism. RTCP is not implemented.

## Experimental PTP mode (Linux only)

The generator does **not** implement IEEE 1588 itself. It reads Linux CLOCK_TAI, generates media timestamps from elapsed TAI at 48 kHz with one random offset per run, and declares the actual grandmaster and offset using RFC 7273 clock attributes. It does not establish, monitor or guarantee PTP lock. Do not use this mode unless the clock is synchronized and stable; stop transmission if clock lock or grandmaster changes. The operator must supply the real identity and domain, not the example value.

On a dedicated wired network, use LinuxPTP (`ptp4l` and `phc2sys`) or a working equivalent configured for the AES67 timing profile: UDPv4 multicast, E2E delay, domain 0 by default, PTP timescale, matching announce/sync intervals, hardware timestamping if NIC supports it. Verify NIC support with `ethtool -T <interface>`. The host system clock must follow the PTP clock with the correct UTC/TAI offset; coordinate any existing time synchronization services to avoid conflicting clock adjustments. With an existing grandmaster and hardware-timestamped PTP follower, `ptp4l` disciplines the NIC PHC and `phc2sys -a -r` can discipline the system clock. Exact service configuration depends on NIC and topology; do not run as a master on an existing production system. Verify port state, offset, grandmaster identity, domain, and UTC offset with LinuxPTP management tools (e.g. `pmc -u -b 0 'GET TIME_STATUS_NP'`, `GET TIME_PROPERTIES_DATA_SET`). LinuxPTP commands that set clocks may require administrative access.

Example, replacing the example IP and grandmaster with actual values:

```sh
python3 OpenStageMix.py --ip 192.168.1.20 --channels 16 --bits 24 --sap --ptp-gm 00-11-22-FF-FE-33-44-55 --ptp-domain 0
```

No drift/loss/jitter injection is allowed in this mode. The default packet time of 1 ms is the recommended first interoperability test. PTP mode has not yet been exercised on real synchronized hardware. Python scheduling can cause jitter or skipped slots; no end-to-end latency or AES67 interoperability guarantee is made. RTCP, automatic lock monitoring, a general-purpose receiver, and independent third-party AES67 tests remain future work.

Sources: [RFC 3550 RTP](https://www.rfc-editor.org/rfc/rfc3550.html), [RFC 3190 L24](https://www.rfc-editor.org/rfc/rfc3190.html), [RFC 3551 L16](https://www.rfc-editor.org/rfc/rfc3551.html), [RFC 7273 clock signaling](https://www.rfc-editor.org/rfc/rfc7273.html), [RFC 2974 SAP](https://www.rfc-editor.org/rfc/rfc2974.html), [LinuxPTP documentation](https://www.linuxptp.org/documentation/).

## Tests

```sh
python3 -m unittest -v test_OpenStageMix
```

Six unit tests cover group sizes, both PCM widths, all packet times, signed/interleaved audio, RTP byte order/wrap, SDP/SAP and synthetic PTP clock conversion. Local Linux multicast tests: 2-channel L16, 1 ms (1962/2000 sent/received, 38 slots skipped by scheduling); 16-channel L24, two flows, 1 ms with injected 1% loss (1977/2000 received per flow, 20 intentional drops and 3 scheduling skips). Both recorded zero timestamp or packet-format errors. These measurements reflect a shared software execution environment, not hardware performance.

## Guide en français

Le simulateur V2 permet de choisir le nombre de canaux (1 à 32), la résolution PCM (16 ou 24 bits), le nombre de canaux par flux (1 à 8), la durée du paquet et les paramètres de défaut réseau. Les formats restent big-endian. La version Windows peut fonctionner hors ligne, sans PTP; le mode PTP expérimental nécessite Linux et un service PTP externe correctement configuré. SAP est facultatif et le SDP est généré automatiquement.

Pour l'ESP32-S3, commencer par un canal, puis 2, 4, 8, en 16 bits à 48 kHz. Ne pas présumer que le Wi-Fi transporte tous les canaux sans coupure. Tester ensuite en 24 bits, sur le C5 en 5 GHz puis sur le P4 en Ethernet. Exemples (remplacer l'IP par celle du PC; sous Linux utiliser python3):

```powershell
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 1 --bits 16
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 2 --bits 16 --solo 1
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 4 --bits 16 --jitter-us 200 --drop 100
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 16 --bits 24 --flow-channels 8 --sap
```

Option `--drift-ppm 50` pour simuler une horloge source plus rapide; `--unicast 192.168.1.21` pour comparer un seul flux de 8 canaux maximum en unicast. L'ESP32 doit rejoindre chaque groupe concerné par IGMP pour le multicast; l'unicast n'en a pas besoin. Le contrôleur Python affiche les pertes, erreurs de timestamps et le jitter logiciel. La latence physique et la stabilité audio sur le récepteur doivent être mesurées séparément.

**Important :** PTP n'est pas simulé artificiellement. LinuxPTP doit assurer la synchronisation réelle avant le mode `--ptp-gm`. Cette intégration demeure expérimentale; aucune conformité AES67 complète n'est revendiquée.
