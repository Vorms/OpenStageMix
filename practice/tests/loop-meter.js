// SPDX-License-Identifier: Apache-2.0
// Test-only silent sink. Send frame numbers, never samples, to the harness.
class LoopMeter extends AudioWorkletProcessor {
  constructor() {
    super();
    this.last=-sampleRate;
  }
  process(inputs) {
    const samples=inputs[0][0];
    if(samples) {
      for(let i=0;i<samples.length;i++) {
        if(Math.abs(samples[i])<0.0001)continue;
        const frame=currentFrame+i;
        if(frame-this.last>0.03*sampleRate)
          this.port.postMessage({first:frame,previous:this.last});
        this.last=frame;
      }
    }
    return true;
  }
}
registerProcessor('loop-meter',LoopMeter);
