# Server module — Linux audio gateway

Follow root AGENTS.md; no new implementation during consolidation.
For approved work: keep capture, packetization, transmission and control
interfaces separate. Use bounded buffers, explicit PCM formats, monotonic/media
clocks and reproducible timing measurements. Separate hardware I/O from
unit-testable pure logic. Document actual ALSA settings, device/OS versions,
XRUNs, loss and latency. Preserve transport interoperability and existing
protocol contracts. Do not add a new transport or dependency without approval.
