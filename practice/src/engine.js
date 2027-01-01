// SPDX-License-Identifier: Apache-2.0
// Phase 0: decoded-buffer reference implementation, not a streaming engine.
import {fader,setSmooth} from './mixer-law.js';
import {EngineDiagnostics} from './engine-diagnostics.js';
export const MAX_TRACKS = 16;

export function validateBuffers(buffers) {
  if (!Array.isArray(buffers) || !buffers.length || buffers.length > MAX_TRACKS)
    throw new RangeError("Expected 1–16 tracks");
  const first = buffers[0];
  if (!first || !Number.isFinite(first.sampleRate) || first.sampleRate <= 0 ||
      !Number.isInteger(first.length) || first.length <= 0)
    throw new RangeError("Invalid audio buffer");
  for (const b of buffers) {
    if (!b || b.sampleRate !== first.sampleRate || b.length !== first.length)
      throw new RangeError("Tracks must have the same decoded sample rate and length");
  }
  return first.length / first.sampleRate;
}

export function effectiveGains(levels, muted, solo) {
  const anySolo = solo.some(Boolean);
  return levels.map((v, i) => (muted[i] || (anySolo && !solo[i])) ? 0 : fader(v));
}

/**
 * All source nodes are started against one AudioContext clock.
 * Optional fourth argument {log} enables diagnostic messages and a mix tap.
 * Supply a protected master input. Without a sink the graph stays disconnected.
 */
export class PracticeEngine {
  constructor(context, buffers, destination = context.createGain(), {log} = {}) {
    this.duration = validateBuffers(buffers);
    if (buffers.some(b=>b.numberOfChannels>2)) throw new Error('Only mono or stereo files are supported');
    this.context = context;
    this.buffers = [...buffers];
    this.levels = buffers.map(() => 0.5);
    this.muted = buffers.map(() => false);
    this.solo = buffers.map(() => false);
    this.gains = buffers.map(() => {
      const gain = context.createGain();
      gain.connect(destination);
      return gain;
    });
    this.sources = [];
    this.generation = 0;
    this.diagnostics = typeof log === 'function' ? new EngineDiagnostics(context, this.gains, log) : undefined;
    this.diagnostics?.write(`Created ${this.gains.length} channel gains feeding the mix bus; context=${context.state}; duration=${this.duration.toFixed(2)} s.`);
    this.updateGains();
  }
  updateGains() {
    const values = effectiveGains(this.levels, this.muted, this.solo);
    const now=this.context.currentTime;
    values.forEach((v, i) => {
      setSmooth(this.gains[i].gain,v,this.context,now);
    });
    this.diagnostics?.write(`Effective gains: ${values.map(v => v.toFixed(5)).join(', ')}`);
  }
  setLevel(i, value) {
    this.checkIndex(i);
    if (!Number.isFinite(value) || value < 0 || value > 1) throw new RangeError("Level must be 0–1");
    this.levels[i] = value;
    this.updateGains();
  }
  setMute(i, value) { this.checkIndex(i); this.muted[i] = Boolean(value); this.updateGains(); }
  setSolo(i, value) { this.checkIndex(i); this.solo[i] = Boolean(value); this.updateGains(); }
  checkIndex(i) {
    if (!Number.isInteger(i) || i < 0 || i >= this.buffers.length) throw new RangeError("Invalid track index");
  }
  start(offset = 0, leadTime = 0.1) {
    if (!Number.isFinite(offset) || offset < 0 || offset >= this.duration)
      throw new RangeError("Invalid playback offset");
    if (!Number.isFinite(leadTime) || leadTime < 0) throw new RangeError("Invalid scheduling lead");
    this.stop();
    const generation = ++this.generation;
    const when = this.context.currentTime + leadTime;
    this.sources = this.buffers.map((buffer, i) => {
      const source = this.context.createBufferSource();
      source.buffer = buffer;
      source.connect(this.gains[i]);
      source.onended = () => {
        source.disconnect();
        if (this.generation === generation) {
          this.sources = this.sources.filter(s => s !== source);
          this.diagnostics?.write(`Track ${i+1} ended at ${this.context.currentTime.toFixed(3)} s; remaining=${this.sources.length}`);
        }
      };
      return source;
    });
    try {
      for (const source of this.sources) source.start(when, offset);
    } catch (err) {
      this.diagnostics?.write(`Source start failed: ${err.message ?? err}`);
      this.stop(); throw err;
    }
    // Emit after all start calls so logging does not delay sibling scheduling.
    this.diagnostics?.write(`start(): generation=${generation}; scheduled=${when.toFixed(3)} s; offset=${offset.toFixed(3)} s; clock after start calls=${this.context.currentTime.toFixed(3)} s; context=${this.context.state}`);
    if (this.diagnostics) {
      const targets = effectiveGains(this.levels, this.muted, this.solo);
      this.buffers.forEach((buffer, i) => {
        this.diagnostics.write(`Track ${i+1}: source connected to gain; start accepted; frames=${buffer.length}; rate=${buffer.sampleRate}; gain target=${targets[i].toFixed(5)}; AudioParam.value=${this.gains[i].gain.value.toFixed(5)}`);
      });
    }
    return when;
  }
  /** Diagnostic only: read the post-gain mono mix, or null when unavailable. */
  sampleOutput() { return this.diagnostics?.sample() ?? null; }
  stop() {
    const count = this.sources.length;
    this.generation++;
    for (const source of this.sources) {
      try { source.stop(); } catch { /* already ended or not started */ }
      source.disconnect();
    }
    this.sources = [];
    if (count) this.diagnostics?.write(`Stopped/disconnected ${count} sources at ${this.context.currentTime.toFixed(3)} s`);
  }
  dispose() {
    this.stop();
    this.diagnostics?.dispose();
    this.gains.forEach(g => g.disconnect());
    this.diagnostics?.write('Disposed gain nodes and mix probe.');
  }
}
