# Practice 0.0.26 · DSP audit and deployment proposal (#9)

## Existing signal path

Read against 3f32851. Only version metadata changes in the application.
The JavaScript in src/{block-engine,practice-bus,shift-worklet,stereo-shift}.js
is project code under Apache-2.0. It uses Web Audio with no extra runtime
library, WASM, native plug-in or assumed hardware acceleration. Rehearsal
settings are chosen before playback. Neutral (100%, 0 st) retains direct
routing with no worklet registration required, processor or added delay.
Reset restores these values. A module already registered on a reused context
can remain cached in that context.

For 16 time-aligned sources, native playbackRate t = tempo / 100 changes
duration and frequency together. The mixer's independent gains and routing
feed a single stereo merger. For a non-neutral rehearsal on a supported
secure stereo context one AudioWorklet after that merger reads at correction
ratio r = 2^(semitones / 12) / t. The resulting nominal pitch factor is t*r.
The supported 50–125% and ±6 st span about 0.566–2.828. Time and pitch
settings apply to clicks and drums too.

StereoShift is waveform-similarity overlap-add with linear interpolation.
At 48 kHz a steady-state grain contributes for two 1024-frame hops
(2048 frames, 42.67 ms, 50% overlap). Each hop crossfades two cursors with
complementary weights using (1−cos(πi/1024))/2. The new cursor targets
n−2560+round((1−r)×1024) each hop, preventing cumulative lag drift.
Both channels share one offset minimizing summed squared differences
against the rounded outgoing cursor, with a tiny distance penalty and
early exit. Compare 24 points spaced eight frames apart, scan ±320 in
steps of eight then ±7 around the winner in single frames (81+15 trials).
These comparison points differ from the grain duration and host render quantum.
Two 8192-frame Float32 rings plus 1024 fade coefficients use 69,632 bytes
(68 KiB) per active processor, excluding objects, Web Audio and decoded PCM.
Reset clears rings and cursors. Ordinary five-second source blocks share
one continuous state across render calls.

## Clock and limits

The first 2560 output frames are zero. 2560 / 48000 = 53.33 ms is the
algorithmic alignment delay in output time. Local waveform matches can
move individual attacks. Source blocks occupy 5/t context seconds.
The score uses (context time − run start − bus latency) × t clamped to
the requested position and scheduled extent. The launch lead and seek
offset are in the start mapping. Drain includes latency plus 50 ms margin.
Pause suspends context time. Buffered recovery can continue the same run.
A seek or rebuild after exhaustion releases the old bus, closes its port,
restores direct routing and starts fresh at the source position.
The engine cannot compensate unknown OS, DAC, speaker, wireless output
or display delays with that constant alone.

Possible risks include transient doubling, softened attacks, high-frequency
interpolation loss and unstable matches on dense mixes. A future unpitched
percussion path would need the same tempo, synchronized source starts,
matched delay and joint reset/recovery, with new CPU and listening tests.
No second path is authorized. Later compare neutral, 75%/0, 100%/+3 and
both range extremes using aligned public clicks and tones. Record a visible
beat and acoustic click on one calibrated timebase, report offset distribution
and drift across boundaries, seek and reconnect. Record hardware, browser,
output route and network separately. Listen for attack, stereo and timbre
changes. Offline accuracy cannot determine device latency or quality.

## Private HTTPS design and test matrix

[AudioWorklet](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet)
requires a [secure context](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts).
Windows loopback may qualify over HTTP. A tablet visiting a LAN IP over
HTTP cannot rely on this exception. Check isSecureContext, audioWorklet,
module loading and stereo capability independently.

Proposed only. Terminate TLS at a private authenticated gateway with an
explicit DNS name and port, a matching certificate chain already trusted
by each client and access checks for every asset, report and retry.
Restrict static resources to approved public application files and authorized
music. Keep reports outside the web root. Enforce canonical authority and
Origin before forwarding uploads, strip client proxy headers, preserve
validated Host/Origin and isolate the backend from direct clients. Use
a dedicated future HTTPS-aware handler behind that boundary. Origin alone
cannot authenticate a client. The existing HTTP handler will reject an
unchanged HTTPS Origin. Never translate an untrusted request into a trusted one.

| Synthetic request | Expected result |
|---|---|
| Existing HTTP store, matching http:// + nonempty Host, valid JSON | 201 |
| Existing HTTP, absent, empty, malformed or foreign Origin or HTTPS against normal Host | 403 |
| Proof, exactly configured HTTPS Origin and matching Host including nondefault port | 204 |
| Proof, missing, empty, null, malformed, duplicate or wildcard Origin | 403 |
| Proof, absent, duplicate, empty, foreign Host, paired foreign values, wrong scheme or port | 403 |
| Proof, Forwarded or X-Forwarded-* even alongside valid values | 403 |

The HTTP service uses request Host dynamically and ignores proxy hints.
It has no configured hostname allowlist. The separate OriginProof accepts
one conservative ASCII DNS configuration and rejects explicit default
port 443. Only a test handler calls it over cleartext loopback. No production
switch, listener, certificate, authentication or TLS handshake is supplied.

Keep relative ./api/diagnostics JSON uploads on the page origin, reject
redirects, preserve response ID validation and 15 s timeout. Retain the
bounded four-item local queue with final-report preference and retry backoff.
HTTP and HTTPS storage are distinct. Drain old pending reports on their
original service before migration. With the maintainer present, verify
trusted and refused certificates, unauthenticated rejection, authenticated
201, outage/retry, quota, refresh and logout on the actual Wi-Fi devices.
Do not enable this deployment on the evidence of the header simulation.
