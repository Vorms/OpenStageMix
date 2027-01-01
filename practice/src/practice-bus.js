// SPDX-License-Identifier: Apache-2.0
import {DELAY} from './stereo-shift.js';

const registered=new WeakSet();
export async function prepareBus(context,router,tempo,semitones) {
  if(!Number.isInteger(tempo)||tempo<50||tempo>125||
     !Number.isInteger(semitones)||Math.abs(semitones)>6)
    throw new RangeError('Invalid rehearsal settings');
  if(!context.audioWorklet || !router.merger)
    throw new Error('Experimental playback requires a secure context and stereo output.');
  if(!registered.has(context)) {
    await context.audioWorklet.addModule(new URL('./shift-worklet.js',import.meta.url));
    registered.add(context);
  }
  const rate=tempo/100;
  const ratio=2**(semitones/12)/rate;
  return {
    rate, latency:DELAY/context.sampleRate,
    connect(onError) {
      const node=new AudioWorkletNode(context,'practice-shift',{
        channelCount:2,channelCountMode:'explicit',outputChannelCount:[2],
        processorOptions:{ratio}
      });
      node.onprocessorerror=onError;
      const merger=router.merger;
      const destination=router.destination;
      const release=()=>{
        node.onprocessorerror=null;
        node.port.postMessage('dispose');
        node.port.close();
        node.disconnect();
        merger.disconnect();
        merger.connect(destination);
      };
      try {
        merger.disconnect(destination);
        merger.connect(node);
        node.connect(destination);
      } catch(error) {release();throw error;}
      return release;
    }
  };
}
