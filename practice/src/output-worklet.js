// SPDX-License-Identifier: Apache-2.0
import {SampleGuard} from './sample-guard.js';

class ProtectedOutput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.guard = new SampleGuard(sampleRate);
    this.packet = {};
    this.done = false;
    this.port.onmessage = () => { this.done = true; };
    this.port.postMessage('ready');
  }
  process(inputs, outputs) {
    if (this.done) return false;
    const g = this.guard;
    g.render(inputs[0], outputs[0]);
    if (g.fault) {
      this.port.postMessage('fault');
      return false;
    }
    if (g.frames >= sampleRate / 20) {
      const m = this.packet;
      m.time = currentTime;
      m.left = g.left;
      m.right = g.right;
      m.demand = g.demand;
      m.minimum = g.minimum;
      m.intervened = g.intervened;
      m.frames = g.frames;
      m.sumL = g.sumL;
      m.sumR = g.sumR;
      this.port.postMessage(m);
      g.clearMeters();
    }
    return true;
  }
}
registerProcessor('practice-output', ProtectedOutput);
