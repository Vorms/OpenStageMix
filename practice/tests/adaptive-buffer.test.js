import test from 'node:test';
import assert from 'node:assert/strict';
import {AdaptiveBuffer} from '../src/adaptive-buffer.js';
const observation=(audioTime,loadMs=1000,leadMs=4000)=>({audioTime,loadMs,leadMs});
test('slow load or low lead grows one block, maximum four, unstable links cannot grow endlessly',()=>{
  const p=new AdaptiveBuffer();
  assert.equal(p.observe(observation(5,3100)).reason,'slow-load');
  assert.equal(p.target,3);
  assert.equal(p.observe(observation(10,1000,1000)).reason,'low-lead');
  assert.equal(p.target,4);
  for(let i=0;i<20;i++)assert.equal(p.observe(observation(i*5,6000)),null);
  assert.equal(p.target,4);assert.equal(p.grows,2);
  const short=new AdaptiveBuffer(2);assert.equal(short.incident(),null);
});
test('shrink requires both elapsed audio time and consecutive good loads; seek/pause interrupts',()=>{
  const p=new AdaptiveBuffer();p.reset(4);
  for(let i=0;i<12;i++)assert.equal(p.observe(observation(i*5)),null);
  p.interrupt();
  for(let i=0;i<20;i++)assert.equal(p.observe(observation(60)),null);
  p.observe(observation(65,2500));
  for(let i=0;i<12;i++)assert.equal(p.observe(observation(70+i*5)),null);
  assert.equal(p.observe(observation(130)).reason,'stable-playback');
  assert.equal(p.target,3);
  p.incident();assert.equal(p.target,4);
  assert.equal(p.snapshot().bufferChanges.length,2);
  assert.equal(p.snapshot().bufferGrows,1);
  assert.equal(p.snapshot().bufferShrinks,1);
});
