// SPDX-License-Identifier: Apache-2.0
import {StereoShift} from './stereo-shift.js';

class PracticeShift extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.shift=new StereoShift(options.processorOptions.ratio);
    this.port.onmessage=()=>{this.shift=null;};
  }
  process(inputs,outputs) {
    if(!this.shift) return false;
    this.shift.process(inputs[0][0],inputs[0][1],outputs[0][0],outputs[0][1]);
    return true;
  }
}
registerProcessor('practice-shift',PracticeShift);
