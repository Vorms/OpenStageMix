// Synthetic stereo sine, fixed 60-second workload. Not an audio driver benchmark.
import {StereoShift,DELAY} from '../src/stereo-shift.js';
import {cpuUsage} from 'node:process';

for(const buses of [1,2,16]) {
  const nodes=Array.from({length:buses},()=>new StereoShift(1.5));
  const tone=Float32Array.from({length:128},(_,i)=>Math.sin(2*Math.PI*i/32));
  const a=tone.slice(), b=tone.slice();
  const start=cpuUsage();
  for(let i=0;i<48000*60;i+=128) for(const node of nodes) node.process(tone,tone,a,b);
  const {user,system}=cpuUsage(start);
  const bytes=nodes.reduce((n,s)=>n+s.left.byteLength+s.right.byteLength+s.fade.byteLength,0);
  console.log({buses,bytes,delayMs:DELAY/48,cpuMs:(user+system)/1000});
}
