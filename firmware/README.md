# ESP32 receiver

Reserved for the ESP-IDF/FreeRTOS C/C++ receiver. Planned components: UDP input, validated packet decoder, jitter buffer, mixer, I2S output, control web server and diagnostics. Board-specific configuration and build instructions will be added with the first verified implementation.

## Available programs

- [`aes67-receiver/`](aes67-receiver/README.md): ESP32-S3 bench receiver for the PC simulator (RTP L16/L24 decoding, jitter buffer, statistics; no DAC and no PTP yet). Unit-tested on a PC and compiled for the ESP32-S3; not yet run on a board.
