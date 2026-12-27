# Firmware module — ESP32

Follow root AGENTS.md; no new implementation during consolidation.
For approved work: use documented C/C++ interfaces and explicit ownership.
Separate network ingest, packet decoding, jitter buffering, mixing, I2S/DMA,
diagnostics and control. Keep real-time paths bounded, allocation-free after
initialization and free of blocking I/O; document scheduling and sample units.
Test portable logic on host where possible and record exact board, SDK and
firmware versions for hardware validation. Validate clipping, quiet startup,
loss handling and reconnect behavior. Do not change hardware configuration or
claim latency, safety or AES67 compliance without measured evidence.
