# Test plan

1. Node unit suite: validation, synchronized scheduling arguments, gain
   policy, independent controls, and cleanup. No real audio hardware.
2. Offline browser suite: WAV and M4A samples at 44.1/48 kHz, 16 marker
   tracks, 2 seconds, measure peak error to scheduled reference. Fail
   if >=1 ms or any marker missing. These are render tests, not output latency.
3. Physical devices: record OS/browser/device model, sample rate, number
   of tracks, duration, maximum marker deviation, CPU/memory, audible
   glitch count and playback interruptions. Repeat 10 min. If the PCM
   guard prevents loading, report the failure and implement bounded buffering
   before long-playback acceptance; do not increase the limit blindly.
4. Verify pause/seek, tempo, score and network only in their later phases.

No pass claimed until evidence is recorded. Do not use commercially licensed
music in CI. The public-domain example is for subjective listening only.
