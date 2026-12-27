// SPDX-License-Identifier: Apache-2.0
/** Bounded, in-memory diagnostic log; never sends entries to a server. */
export class DiagnosticLog {
  constructor(render, limit = 200, now = () => new Date()) {
    this.render = render;
    this.limit = limit;
    this.now = now;
    this.lines = [];
  }
  write(message) {
    this.lines.push(`[${this.now().toISOString().slice(11, 23)} UTC] ${message}`);
    if (this.lines.length > this.limit) this.lines.shift();
    this.render(this.lines.join('\n'));
  }
  clear() {
    this.lines = [];
    this.render('');
  }
}

/** Peak and RMS over at most the first second of decoded PCM across channels. */
export function firstSecondLevels(buffer) {
  const frames = Math.min(buffer.length, buffer.sampleRate);
  let peak = 0, squared = 0;
  for (let channel = 0; channel < buffer.numberOfChannels; channel++) {
    const data = buffer.getChannelData(channel);
    for (let i = 0; i < frames; i++) {
      const sample = data[i];
      peak = Math.max(peak, Math.abs(sample));
      squared += sample * sample;
    }
  }
  return {peak, rms: frames ? Math.sqrt(squared / (frames * buffer.numberOfChannels)) : 0};
}

/** Observe scheduled source lifetime without modifying the audio graph.
 * Snapshot times are AudioContext seconds, not wall-clock timestamps.
 */
export class PlaybackMonitor {
  constructor(log, render, timers = globalThis) {
    this.log = log;
    this.render = render;
    this.timers = timers;
    this.timer = undefined;
    this.read = undefined;
  }
  start(read) {
    this.stop();
    this.read = read;
    this.previous = undefined;
    this.ticks = 0;
    this.poll();
    if (this.read) this.timer = this.timers.setInterval(() => this.poll(), 500);
  }
  poll() {
    if (!this.read) return;
    const s = this.read();
    const elapsed = Math.min(s.duration, Math.max(0, s.currentTime - s.when));
    const details = `context=${s.contextState}; clock=${s.currentTime.toFixed(3)} s; elapsed=${elapsed.toFixed(2)}/${s.duration.toFixed(2)} s; sources=${s.sources}`;
    if (!s.sources) {
      this.log(`Playback sources ended: ${details}`);
      this.stop();
      return;
    }
    const state = s.contextState === 'running' ? 'active' : 'waiting';
    if (state !== this.previous || this.ticks % 10 === 0) this.log(`Playback monitor: ${details}`);
    if (state !== this.previous) this.render(state);
    this.previous = state;
    this.ticks++;
  }
  stop() {
    if (this.timer !== undefined) this.timers.clearInterval(this.timer);
    this.timer = undefined;
    this.read = undefined;
    this.render('idle');
  }
}
