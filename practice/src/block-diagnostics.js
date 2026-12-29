// SPDX-License-Identifier: Apache-2.0
import {EngineDiagnostics} from './engine-diagnostics.js';
import {effectiveGains} from './engine.js';

/** Full decoded mono buffer statistics; does not copy or retain PCM. */
export function pcmLevels(data) {
  let peak = 0, squared = 0, nonzero = 0, invalid = 0;
  for (const value of data) {
    if (!Number.isFinite(value)) { invalid++; continue; }
    peak = Math.max(peak, Math.abs(value));
    squared += value * value;
    if (value !== 0) nonzero++;
  }
  return {peak, rms: data.length > invalid ? Math.sqrt(squared / (data.length - invalid)) : 0,
    nonzero, invalid, frames: data.length};
}

function durationValue(value) {
  return Number.isFinite(value) ? value.toFixed(6) : 'unavailable';
}

/** Private diagnostic metadata; no URL, source names or device IDs. */
export function contextDetails(context) {
  return {
    state: context.state, sampleRate: context.sampleRate,
    currentTime: durationValue(context.currentTime),
    baseLatency: durationValue(context.baseLatency),
    outputLatency: durationValue(context.outputLatency),
    destinationChannels: context.destination.channelCount,
    maxDestinationChannels: context.destination.maxChannelCount
  };
}

/** Optional observer owned by the UI, never schedules or changes gains.
 * Decoded scan is synchronous and can affect wall-clock acquisition time.
 */
export class BlockAudioDiagnostics {
  constructor(engine, log, now = () => performance.now()) {
    this.engine = engine;
    this.log = log;
    this.now = now;
    this.lastPoll = -Infinity;
    this.probe = new EngineDiagnostics(engine.context, engine.gains, log);
    this.write('Context: ' + JSON.stringify(contextDetails(engine.context)));
    this.gains('initial');
    if(engine.outputRouter)this.write('Mix probe is pre-routing mono; channel isolation requires stereo output test.');
  }
  write(message) { try { this.log('[audio] ' + message); } catch { /* observation only */ } }
  decoded(index, buffers) {
    try {
      const started = this.now();
      const parts = buffers.map((buffer, i) => {
        const s = pcmLevels(buffer.getChannelData(0));
        return `T${i+1}: peak=${s.peak.toFixed(6)} RMS=${s.rms.toFixed(6)} nonzero=${s.nonzero}/${s.frames} invalid=${s.invalid}`;
      });
      this.write(`Block ${index+1} decoded PCM: ${parts.join(' | ')}; scan=${(this.now()-started).toFixed(1)} ms.`);
    } catch (error) { this.write('Decoded observation failed: ' + (error.message ?? error)); }
    return buffers;
  }
  gains(reason) {
    try {
      const e = this.engine;
      const target = effectiveGains(e.levels, e.muted, e.solo);
      this.write(`Gains (${reason}): targets=[${target.map(v=>v.toFixed(5)).join(', ')}]; observed=[${e.gains.map(g=>g.gain.value.toFixed(5)).join(', ')}]`);
    } catch (error) { this.write('Gain observation failed: ' + (error.message ?? error)); }
  }
  poll() {
    if (this.now() - this.lastPoll < 1000) return;
    this.lastPoll = this.now();
    this.probe.sample();
  }
  dispose() { this.probe.dispose(); }
}

