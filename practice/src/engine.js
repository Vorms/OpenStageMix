// SPDX-License-Identifier: Apache-2.0
// Phase 0: decoded-buffer reference implementation, not a streaming engine.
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
  return levels.map((v, i) => (muted[i] || (anySolo && !solo[i])) ? 0 : v / levels.length);
}

/** All source nodes are started against one AudioContext clock. */
export class PracticeEngine {
  constructor(context, buffers, destination = context.destination) {
    this.duration = validateBuffers(buffers);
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
    this.updateGains();
  }
  updateGains() {
    effectiveGains(this.levels, this.muted, this.solo).forEach((v, i) => {
      this.gains[i].gain.setValueAtTime(v, this.context.currentTime);
    });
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
        if (this.generation === generation) this.sources = this.sources.filter(s => s !== source);
      };
      return source;
    });
    try {
      for (const source of this.sources) source.start(when, offset);
    } catch (err) { this.stop(); throw err; }
    return when;
  }
  stop() {
    this.generation++;
    for (const source of this.sources) {
      try { source.stop(); } catch { /* already ended or not started */ }
      source.disconnect();
    }
    this.sources = [];
  }
  dispose() { this.stop(); this.gains.forEach(g => g.disconnect()); }
}
