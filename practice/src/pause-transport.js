// SPDX-License-Identifier: Apache-2.0
/** Freeze the shared audio clock, preserving all scheduled sources and gains. */
export class PauseTransport {
  constructor(context, log = () => {}) {
    this.context = context;
    this.log = log;
    this.paused = false;
    this.pending = false;
  }
  async toggle() {
    if (this.pending) return;
    this.pending = true;
    const pause = !this.paused;
    try {
      // Invoke resume directly from the user gesture.
      await (pause ? this.context.suspend() : this.context.resume());
      if (this.context.state !== (pause ? 'suspended' : 'running'))
        throw new Error('AudioContext did not enter requested state.');
      this.paused = pause;
      this.log(`${pause ? 'Paused' : 'Resumed'} at audio clock ${this.context.currentTime.toFixed(3)} s.`);
    } finally {
      this.pending = false;
    }
  }
}
