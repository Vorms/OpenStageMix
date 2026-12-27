# Architecture

Phase 0 runs inside a browser served by a static HTTP server.
Local File -> decodeAudioData -> synchronized AudioBufferSourceNode ->
per-track GainNode -> shared output. Start uses one AudioContext timestamp
and offset for all tracks. Gains are divided by track count for conservative
headroom; solo does not amplify. Stop/restart creates fresh sources.

Full decoding provides a reference for later chunked playback. Float32
PCM memory is frames × channels × 4 bytes plus decoder/browser overhead.
A temporary validation button fetches the three bundled M4A fixtures over HTTP
from the same static server and passes them through the regular File/decode path.
Two temporary device-load buttons use the same path for generated WAV fixtures.
The loader reports elapsed acquisition/decode time; the memory guardrails
and audio engine scheduling/gain policy are unchanged. A bounded local log and
read-only playback monitor observe decoded metadata, context state and source
lifetime. Optional engine diagnostics attach a parallel mono analyser to the
post-gain signals; the existing gain-to-destination connections are preserved.
The analyser output is not connected, so it does not feed the speakers.
No Nextcloud credentials, live network audio, scores, or server state in this phase.
Later phases may share song metadata, timing maps, channel IDs, test data
and protocol definitions with OpenStageMix live monitoring, NOT necessarily
the same real-time audio engine (browser vs Linux/ESP32).
