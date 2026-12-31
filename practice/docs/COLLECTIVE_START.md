# Collective start prototype (0.0.33)

Run from practice/ on a trusted PC with Python, FFmpeg and Chrome. No installation, physical-device configuration or network exposure is needed.

```
python tools/group_server.py --size 2 --format wav --frame 300000 --tempo 90 --pitch 2
```

Use the printed URL in separate browser profiles on the same machine. The server creates fresh synthetic fixtures in a temporary directory. Give each musician their own one-time role key privately. Do not put keys in URLs or logs. Wait for audio preparation, select the requested tempo and pitch (100% and 0 by default), enter the key, Join, then Arm locally. Each member may set an independent mix, output routing and zoom. The controller also plays. Start group becomes available only when the fixed roster is ready. Stop group or disarm locally to end the generation. A fresh trial requires a new server and fresh keys. A session expires after 15 minutes. Close with Ctrl+C.

This is a single-use laboratory prototype with a 30 s synthetic 16-track song. No physical synchronization, shared production credentials, TLS, LAN or deployment claim. The score view is independent and the synthetic tones have no linked score. Individual playback still uses the ordinary page. Do not use the diagnostic server as a group server.

## Protocol and ownership

- Only the explicit group query on IPv4 loopback with a test format loads the adapter. No standalone group fetch. The dedicated process allows only known assets, generated audio and a same-origin JSON POST endpoint with Host and Origin checks. It serves no private fixtures. The server holds a fixed roster of 2?8 ephemeral capabilities. The first is controller. A client nonce binds each joined slot. Anyone with an unused key can claim its slot. Local processes and authenticated members must be trusted. This is not production access control.
- Each request contains v, key, client, generation, seq, type and data. The initial join uses a null generation. Each new process chooses an opaque generation. One outstanding poll per client, 120 ms server wait, 700 ms client timeout, 900 ms local watchdog, 1200 ms member expiry. The server stores only a current snapshot and per-member sequence state. No command queue. The latest identical retry returns current state, older commands are rejected. The prototype aborts on uncertain delivery instead of replaying launches.
- PREPARE binds format, digest of ordered paths and bytes, version, source frame, tempo and pitch. Only local Arm resumes the audio context. The existing format selection and AAC probe precede bounded position preparation. READY requires the active prepared buffer, stable clock and matching settings. Group mode pre-connects the existing worklet once during preparation (neutral settings bypass it). The run owns its release on cancellation, setup failure and stop. Before READY require at least five readings spanning 600 ms, render-clock slope within 2% of wall time and phase range at most 15 ms. Give up after 6 s of instability. Check rolling samples through scheduling and abort if projected error exceeds 18 ms before or at the first observation after T. These gates are independent of the network uncertainty estimate. Only the controller can launch or stop. START-AT selects a target 2500 ms ahead. Scheduling ACKs must arrive at least 1000 ms before the target. COMMIT confirms a complete roster and PLAYING indicates server time has reached the target. No late catch-up. Disarm, abort, unexpected state, lost heartbeat or missing commit releases all scheduled sources. A late undetected partition or suspended browser event loop can still prevent timely cancellation. There is no distributed atomicity or ongoing drift correction.
- t0/t3 are client performance.now timestamps, t1/t2 server perf_counter timestamps, all in ms. Server minus client offset is ((t1-t0)+(t2-t3))/2. RTT removes server processing. Of at most 12 recent samples use three within 3 s with lowest RTT. Use the best offset and bound estimated uncertainty by the largest half RTT plus relative offset deviation among those three, plus 4 ms. Reject estimates above 20 ms. This is an estimate and does not include speaker latency.
- Map the common server target to context.currentTime + (target - offset - clientNow)/1000 in seconds. Only Web Audio schedules sources. Timers observe clocks and veto unsafe starts. No group A/B, pause, live changes, external control or automatic joining. Source frames are at 48000 Hz. The existing stereo bus contributes 2560 frames (53.333 ms) when active. The common deadline targets first source, not physical speaker output.

## Validation

`python tests/run_group_browser.py` runs 12 muted Chrome trials, one per combination of 2, 5 or 8 independent browser contexts, WAV or AAC-LC/M4A, and 100%/0 or 90%/+2. Each trial uses a 6.25 s position and checks independent mute and route, local gesture, 16 equal scheduled deadlines per client and controller stop. Delay injection adds 0?3 ms each way to control requests and staggers local arm by 50 ms per slot. Negative cases delay a launch response, drop an ACK, close a scheduled page, expire the roster and disarm locally. In the last two cases the test verifies worklet release before any source start. The command with --loaded adds a 4 ms busy interval every 40 ms per page, with timer delivery dependent on Chromium. This synthetic load is local to the test harness. Keep all failed or aborted positive trials in the denominator. The summary is conditional on completed measurements and the test exits unsuccessfully on any missed trial. Also run the deterministic JS and Python tests.

The harness records actual AudioBufferSourceNode.start arguments. It projects the first deadline into server time, then samples the advancing context clock around T and after 1, 2 and 3 audio seconds. Each crossing estimate subtracts the measured audio overshoot from the observation timestamp. At rate r, estimated source progress is elapsed audio time times r, with the same fixed bus latency across a non-neutral roster. These measurements share the offset estimator and cannot establish absolute acoustic timing. Report spread as max minus min within one roster, then maximum, median and nearest-rank P95 across launches. The assertion remains at most 50 ms at every observation. Individual offline marker error remains strictly below 1 ms.

Mapping range is the observed peak-to-peak spread of (performance.now minus 1000 times context.currentTime) before scheduling. Network uncertainty includes the fixed 4 ms mapping allowance, not this empirical range. The 5 ms polling interval is measured separately as absolute timer-period error. getOutputTimestamp, where available, provides a separate browser clock correlation for comparison with the context readings. It can include output pipeline delay and still shares the estimated server offset. It is not microphone evidence.

No CI workflow was changed for this prototype. Existing CI exercises unit tests and individual playback. Run both group commands explicitly for collective evidence.

## Evidence on 18cc3a3b0c280a16a4dbf41f9df2b8905cd0a17a

Windows 11, Chrome 159.0.8154.113 headless muted on one PC. 23/24 successful launches. The isolated run exited 1 (11/12) because one 8-client AAC neutral trial aborted on an unstable clock before launch. The loaded run exited 0 (12/12). The five fault checks passed in each campaign. A server response write encountered a closed socket during the loaded harness, with no failed assertion there. One sample per configuration cannot establish reliability. Timing summaries are conditional on available observations, never assign zero to an abort.

| Format | Clients | Isolated 100%/0 | Isolated 90%/+2 | Loaded 100%/0 | Loaded 90%/+2 |
|---|---:|---:|---:|---:|---:|
| WAV | 2 | 4.700 | 8.167 | 8.567 | 7.367 |
| WAV | 5 | 9.167 | 11.867 | 10.300 | 7.633 |
| WAV | 8 | 9.800 | 8.300 | 9.067 | 11.367 |
| AAC | 2 | 3.467 | 2.833 | 4.633 | 4.800 |
| AAC | 5 | 11.667 | 9.900 | 6.000 | 11.300 |
| AAC | 8 | abort | 12.033 | 7.367 | 12.967 |

Cells show the largest measured inter-client spread in ms over scheduling and the four audio-clock observations. Loaded pages executed 208?292 work intervals each. The following summaries are max / median / P95 in ms (11 or 12 completed launches, 52 or 60 clients). Absolute values for single-client errors. Jitter is the per-client P95 absolute polling interval error.

| Metric | Isolated | Loaded |
|---|---|---|
| Scheduled spread | 10.467 / 0.300 / 10.467 | 10.667 / 0.250 / 10.667 |
| T crossing spread | 11.967 / 7.667 / 11.967 | 12.367 / 6.883 / 12.367 |
| +1 s spread | 11.867 / 7.867 / 11.867 | 12.167 / 6.650 / 12.167 |
| +2 s spread | 10.667 / 7.567 / 10.667 | 12.967 / 8.100 / 12.967 |
| +3 s spread | 12.033 / 8.267 / 12.033 | 11.567 / 6.033 / 11.567 |
| Individual schedule error | 9.667 / 0.600 / 1.567 | 9.667 / 0.600 / 1.000 |
| Individual T crossing error | 9.933 / 2.550 / 7.567 | 9.533 / 2.700 / 7.667 |
| Absolute drift T to +3 s | 5.200 / 0.400 / 4.400 | 5.800 / 0.600 / 4.800 |
| RTT | 10.781 / 5.826 / 10.177 | 12.477 / 5.730 / 10.378 |
| Estimated uncertainty | 11.558 / 8.024 / 10.545 | 12.829 / 8.063 / 11.488 |
| Mapping range | 11.900 / 9.067 / 11.067 | 11.600 / 9.083 / 10.633 |
| Jitter | 1.700 / 1.300 / 1.600 | 1.800 / 1.300 / 1.600 |
| Absolute output timestamp projection error | 66.421 / 46.639 / 57.547 | 67.765 / 47.714 / 54.721 |

The last row is an individual browser output-clock projection, not roster spread or a speaker measurement. Clock epochs are independent. Absolute offsets are arbitrary, with per-client estimates retained only for the active trial.

Earlier trials on bd6ac91 missed 50 ms in 3/12 and 4/12 cases respectively. Peak crossing spreads reached 240.067 and 481.000 ms. After early bus connection 43976ba passed 12/12 (peak 14.167 ms), before additional slope and telemetry checks. Keep the failed runs visible. Next capture phase and slope separately on rejection and investigate readiness stability without relaxing the threshold.

## Bounded AAC readiness investigation

Tested commit `0ffa665b83d9dd677a4362dcc11a38d88900d364`. Windows 11, Chrome 159.0.8154.113 headless muted. Run `python tests/run_group_readiness.py` from practice/. Exactly ten isolated trials followed by ten with 4 ms per page of competing work every 40 ms. Eight independent clients per launch, 16 tracks, synthetic AAC, 100%/0, start frame 300000. **20/20 passed, zero aborts, zero retries**. These trials do not erase the earlier 1/24 abort. No threshold, stabilization period, DSP or scheduling change. No longer-window comparison warranted by these data.

Values in ms, max / median / nearest-rank P95. Roster spreads use 10 trials per column (P95 equals the maximum). Other metrics use 80 client observations per column.

| Metric | Isolated | Loaded |
|---|---|---|
| Scheduled spread | 11.867 / 0.550 / 11.867 | 10.967 / 0.800 / 10.967 |
| T crossing spread | 9.833 / 7.283 / 9.833 | 13.500 / 10.100 / 13.500 |
| +1 s spread | 8.967 / 7.967 / 8.967 | 13.067 / 10.050 / 13.067 |
| +2 s spread | 11.033 / 7.833 / 11.033 | 13.167 / 10.233 / 13.167 |
| +3 s spread | 9.700 / 7.917 / 9.700 | 12.867 / 11.733 / 12.867 |
| Absolute client T error | 9.567 / 2.867 / 5.433 | 10.433 / 3.083 / 7.667 |
| Absolute drift T to +3 s | 6.700 / 0.500 / 5.300 | 5.400 / 0.500 / 4.700 |
| RTT | 12.877 / 8.368 / 11.673 | 15.566 / 7.528 / 10.875 |
| Estimated uncertainty | 14.305 / 9.587 / 11.769 | 18.323 / 9.283 / 11.030 |
| Mapping range | 12.100 / 9.167 / 11.300 | 11.900 / 8.750 / 11.100 |
| Largest phase step | 11.300 / 7.667 / 10.000 | 11.900 / 7.817 / 10.300 |
| Largest sample interval | 116.3 / 110.3 / 114.9 | 122.9 / 110.0 / 115.7 |
| Arm to buffer | 2987.3 / 453.1 / 2504.2 | 1528.1 / 514.6 / 1283.5 |
| Buffer to local readiness | 2570.5 / 631.15 / 653.9 | 654.8 / 632.6 / 652.8 |
| Ready to scheduling call | 2319.1 / 1190.65 / 2266.0 | 2397.6 / 1302.25 / 2101.9 |
| Maximum reply interval | 222.2 / 157.35 / 188.7 | 222.5 / 150.8 / 178.2 |
| Per-client P95 poll jitter | 2.8 / 1.4 / 2.6 | 2.0 / 1.5 / 1.9 |
| Absolute output timestamp estimate | 58.269 / 46.889 / 53.996 | 55.499 / 47.711 / 52.535 |

All 160 contexts were running at scheduling. Windows contained 11?12 points, spanning 901.3?1096.8 ms isolated and 916.3?1090.8 ms loaded. Slope ranges were 0.9930?1.0091 and 0.9907?1.0080. Maximum time since last reply at capture was 3.2 and 2.8 ms respectively. No overlapping long tasks were reported from Arm to scheduling. Three isolated clients took 1152.2, 1926.3 and 2570.5 ms to stabilize, within the unchanged 6 s budget.

Rejection evidence classifies insufficient coverage, slope and phase independently. The snapshot is taken at scheduling or rejection, not on every warm-up poll. All final windows passed. The historical abort cannot be attributed to any one cause from this run. Browser output timestamp estimates include pipeline delay and are not inter-client spread. No physical output or Wi-Fi claim.
