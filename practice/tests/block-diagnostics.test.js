import test from 'node:test';
import assert from 'node:assert/strict';
import {BlockAudioDiagnostics, contextDetails, pcmLevels} from '../src/block-diagnostics.js';
import {BlockEngine} from '../src/block-engine.js';

test('full PCM statistics detect silent, signed and nonfinite samples',()=>{
  assert.deepEqual(pcmLevels([0,-1,1,0]), {peak:1,rms:Math.sqrt(.5),nonzero:2,invalid:0,frames:4});
  assert.deepEqual(pcmLevels([0,NaN,Infinity]), {peak:0,rms:0,nonzero:0,invalid:2,frames:3});
  assert.equal(pcmLevels([]).rms,0);
});

test('observer preserves gain routing and values, returns same PCM, polls and disposes',()=>{
  const log=[], destination={channelCount:2,maxChannelCount:2};
  let time=0, reads=0;
  const analyser={fftSize:0, getFloatTimeDomainData(samples){reads++;samples.fill(.25)},disconnect(){this.closed=true}};
  const context={sampleRate:48000,state:'running',currentTime:0,destination,
    createAnalyser:()=>analyser,
    createChannelMerger:()=>({connect(){},disconnect(){}}),
    createGain:()=>({targets:[], gain:{value:0,setValueAtTime(v){this.value=v},cancelScheduledValues(){},setTargetAtTime(v){this.value=v}},
      connect(t){this.targets.push(t)},disconnect(t){this.targets=this.targets.filter(x=>x!==t)}})};
  const e=new BlockEngine(context,{tracks:2,totalBlocks:2,loadBlock:async()=>[]});
  const d=new BlockAudioDiagnostics(e,m=>log.push(m),()=>time);
  assert.deepEqual(e.gains[0].targets,[e.outputRouter.branches[0].left,e.outputRouter.branches[0].right,analyser]);
  assert.equal(e.gains[0].gain.value,.25);
  const buffers=[{getChannelData:()=>new Float32Array([0,.5,-.5,0])}];
  assert.equal(d.decoded(0,buffers),buffers);
  assert.ok(log.some(x=>x.includes('T1: peak=0.500000 RMS=0.353553')));
  e.setTrack(0,'mute',true); d.gains('mute');
  assert.ok(log.some(x=>x.includes('targets=[0.00000, 0.25000]')));
  d.poll(); d.poll(); time=1000; d.poll();
  assert.equal(reads,2);
  d.dispose(); d.dispose();
  assert.deepEqual(e.gains[0].targets,[e.outputRouter.branches[0].left,e.outputRouter.branches[0].right]);
  assert.equal(e.gains[0].gain.value,0);
  assert.equal(contextDetails(context).baseLatency,'unavailable');
});

test('unavailable analyser or failed PCM observation does not throw',()=>{
  const log=[];
  const engine={context:{state:'running',sampleRate:48000,currentTime:0,destination:{}},
    levels:[.5],muted:[false],solo:[false],gains:[{gain:{value:.5}}]};
  const d=new BlockAudioDiagnostics(engine,m=>log.push(m));
  const invalid=[{}];
  assert.equal(d.decoded(0,invalid),invalid);
  assert.ok(log.some(x=>x.includes('decoded observation failed')||x.includes('Decoded observation failed')));
  assert.ok(log.some(x=>x.includes('Mix probe unavailable')));
  d.dispose();
});

