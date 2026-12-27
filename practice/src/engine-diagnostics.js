// SPDX-License-Identifier: Apache-2.0
const PROBE_FRAMES = 32768;

/**
 * Optional diagnostic sink and parallel, unconnected mono analyser.
 * The original gain-to-destination path is left intact. The analyser's
 * output is never connected to the destination, so the tap cannot double
 * the audible signal. No timer is owned here; the UI polls while playing.
 */
export class EngineDiagnostics {
  constructor(context, gains, log) {
    this.log = log;
    this.gains = gains;
    this.context = context;
    this.tap = undefined;
    this.samples = undefined;
    try {
      const tap = context.createAnalyser();
      this.tap = tap;
      tap.fftSize = PROBE_FRAMES;
      // Monitor the mono downmix of the sum of post-gain signals.
      tap.channelCount = 1;
      tap.channelCountMode = 'explicit';
      this.samples = new Float32Array(tap.fftSize);
      for (const gain of gains) {
        gain.connect(tap);
      }
      this.write(`Mix probe attached: ${tap.fftSize} frames, mono, no connection to audio output.`);
    } catch (error) {
      // Diagnostics must not prevent normal playback on an unsupported device.
      this.dispose();
      this.write(`Mix probe unavailable: ${error.message ?? error}`);
    }
  }
  write(message) {
    try { this.log(`[engine] ${message}`); } catch { /* logging must not affect playback */ }
  }
  /** Read a sliding time-domain window; levels are linear full-scale PCM. */
  sample() {
    if (!this.tap) return null;
    try {
      this.tap.getFloatTimeDomainData(this.samples);
      let peak = 0, squared = 0, nonzero = 0;
      for (const sample of this.samples) {
        peak = Math.max(peak, Math.abs(sample));
        squared += sample * sample;
        if (sample !== 0) nonzero++;
      }
      const result = {peak, rms: Math.sqrt(squared / this.samples.length), nonzero,
        frames: this.samples.length};
      this.write(`Mix probe: clock=${this.context.currentTime.toFixed(3)} s; peak=${result.peak.toFixed(7)}; RMS=${result.rms.toFixed(7)}; nonzero=${nonzero}/${result.frames}; gain AudioParam.value=[${this.gains.map(g => g.gain.value.toFixed(5)).join(', ')}]`);
      return result;
    } catch (error) {
      this.write(`Mix probe read failed: ${error.message ?? error}`);
      this.dispose();
      return null;
    }
  }
  dispose() {
    if (this.tap) {
      for (const gain of this.gains) {
        try { gain.disconnect(this.tap); } catch { /* already disconnected */ }
      }
      try { this.tap.disconnect(); } catch { /* no output was connected */ }
    }
    this.tap = undefined;
    this.samples = undefined;
  }
}
