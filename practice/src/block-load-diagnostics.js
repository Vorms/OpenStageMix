// SPDX-License-Identifier: Apache-2.0

function milliseconds(value) { return value.toFixed(1); }
function payloadRate(bytes, ms) {
  return ms > 0 ? (bytes * 8 / (ms * 1000)).toFixed(2) + ' Mbit/s' : 'n/a';
}

/** Optional wall-clock measurements of a block load. In parallel mode fetchMs is the sum of track
 * service times; httpWallMs is measured across bounded acquisition batches.
 * now() returns monotonic milliseconds; log() receives one diagnostic line.
 * Rates are application payload rates, not physical Wi-Fi link rates.
 * No audio data, file names or network addresses are retained.
 */
export class BlockLoadDiagnostics {
  constructor(index, tracks, log, now = () => performance.now(), parallel = 1) {
    this.block = index + 1;
    this.tracks = tracks;
    this.log = log;
    this.now = now;
    this.started = now();
    this.completed = 0;
    this.bytes = 0;
    this.fetchMs = 0;
    this.decodeMs = 0;
    this.active = new Map();
    this.parallel = parallel;
    this.httpWallMs = 0;
    this.peakEncodedBytes = 0;
    this.interrupted = false;
  }
  write(message) {
    try { this.log(message); } catch { /* logging must not fail playback */ }
  }
  beginTrack(track) {
    const at = this.now();
    this.active.set(track,{track, started: at, phase: 'headers', phaseStarted: at, times: {}});
  }
  /** Close the previous phase and begin the next at the same clock reading. */
  transition(track, phase) {
    const at = this.now(), t = this.active.get(track);
    t.times[t.phase] = at - t.phaseStarted;
    t.phase = phase;
    t.phaseStarted = at;
  }
  complete(track, bytes) {
    const t = this.active.get(track);
    const {headers, body, decode} = t.times;
    const fetchMs = headers + body;
    const elapsed = this.now() - t.started;
    this.completed++;
    this.bytes += bytes;
    this.fetchMs += fetchMs;
    this.decodeMs += decode;
    this.active.delete(track);
    this.write(`[load] Block ${this.block} track ${t.track}/${this.tracks}: headers=${milliseconds(headers)} ms; body=${milliseconds(body)} ms; fetch=${milliseconds(fetchMs)} ms; decode=${milliseconds(decode)} ms; total=${milliseconds(elapsed)} ms; bytes=${bytes}; payload=${payloadRate(bytes, fetchMs)}.`);
  }
  batch(elapsed, bytes) {
    this.httpWallMs += elapsed;
    this.peakEncodedBytes = Math.max(this.peakEncodedBytes,bytes);
  }
  finish() {
    const elapsed = this.now() - this.started;
    const extra = `; http_wall=${milliseconds(this.httpWallMs)} ms; parallel=${this.parallel}; peak_encoded_bytes=${this.peakEncodedBytes}`;
    this.write(`[load] Block ${this.block} summary: ${this.completed}/${this.tracks} tracks; bytes=${this.bytes}; fetch=${milliseconds(this.fetchMs)} ms; decode=${milliseconds(this.decodeMs)} ms; total=${milliseconds(elapsed)} ms; payload=${payloadRate(this.bytes, this.fetchMs)}${extra}.`);
  }
  /** Report an in-flight phase even when abort cannot interrupt decoding. */
  interrupt(reason) {
    if (this.interrupted) return;
    this.interrupted = true;
    const active = [...this.active.values()];
    // Prefer a request still in flight over a finished download waiting for decode.
    const t = active.find(x=>x.phase!=='queued') ?? active[0];
    const at = this.now();
    const phase = t ? `track ${t.track}/${this.tracks} phase=${t.phase} for ${milliseconds(at - t.phaseStarted)} ms` : 'between tracks';
    this.write(`[load] Block ${this.block} ${reason}: ${phase}; completed=${this.completed}/${this.tracks}; elapsed=${milliseconds(at - this.started)} ms.`);
  }
}
