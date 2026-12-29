import test from 'node:test';
import assert from 'node:assert/strict';
import {PauseTransport} from '../src/pause-transport.js';
import {BlockEngine} from '../src/block-engine.js';

test('pause preserves scheduled sources, gains, clock and bounded buffers across a block edge', async()=>{
  let clock = 0;
  const sources = [];
  const context = {sampleRate:48000,state:'running',destination:{channelCount:2},
    get currentTime(){return clock;},
    tick(seconds){if(this.state==='running')clock+=seconds;},
    async suspend(){this.state='suspended';},async resume(){this.state='running';},
    createGain(){return {gain:{value:0,setValueAtTime(v){this.value=v;},cancelScheduledValues(){},setTargetAtTime(v){this.value=v}},connect(){},disconnect(){}};},
    createChannelMerger(){return {connect(){},disconnect(){}};},
    createBufferSource(){const s={start(t){this.startTime=t;sources.push(this);},stop(){},connect(){},disconnect(){}};return s;}
  };
  const engine = new BlockEngine(context,{tracks:1,totalBlocks:37,
    loadBlock:async()=>[{sampleRate:48000,length:240000,numberOfChannels:1}]});
  const transport = new PauseTransport(context);
  await engine.start();
  engine.setTrack(0,'level',.23);
  engine.setTrack(0,'route','right');
  context.tick(4.9);
  const before = engine.snapshot();
  await transport.toggle();
  context.tick(100);
  assert.equal(engine.check().elapsed,before.elapsed);
  assert.equal(sources.length,2);
  assert.equal(engine.levels[0],.23);
  assert.deepEqual(engine.snapshot().trackRoutes,['right']);
  await transport.toggle();
  context.tick(.3);
  sources[0].onended();
  await engine.pending;
  assert.equal(sources[2].startTime,sources[0].startTime+10);
  assert.equal(engine.check().underruns,0);
  assert.equal(engine.snapshot().residentBlocks,2);
  engine.dispose();
});

test('failed and overlapping transitions cannot falsely change pause state',async()=>{
  let finish;
  const context={state:'running',currentTime:0,suspend:()=>new Promise(r=>{finish=r;})};
  const transport=new PauseTransport(context);
  const first=transport.toggle();
  await transport.toggle();
  assert.equal(transport.pending,true);
  finish();
  await assert.rejects(first,/requested state/);
  assert.equal(transport.paused,false);
  assert.equal(transport.pending,false);
});

