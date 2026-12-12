# Hardware candidates

Available or planned parts for early evaluation:

- ESP32-P4 Ethernet board, with companion 5 GHz radio if supported.
- ESP32-S3 and ESP32-C5 development boards.
- PCM5102A I2S line-output DAC; requires a suitable headphone amplifier for IEM use.
- WM8960 or ES8388 codec board as alternative, subject to board-specific driver and output checks.
- Dedicated wired switch and 5 GHz access point.
- Linux PC and multichannel USB audio mixer/interface.
- Test earphones, dummy loads and oscilloscope/audio loopback measurement equipment.

Verify pinout, voltage levels, power supply, I2S clocking, I2C configuration and amplifier output limits against actual board documentation before wiring. Do not connect earphones directly to an unverified line output. Start using a dummy load at low level and provide controlled mute and maximum output limiting.

No schematic or PCB is released yet. Record the exact board revision and tested wiring before proposing a reference design. Hardware design files, when created, will receive a dedicated licensing review.
