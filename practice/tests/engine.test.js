import test from 'node:test';
import assert from 'node:assert/strict';
import {PracticeEngine, validateBuffers, effectiveGains} from '../src/engine.js';

const buffers = Array.from({length:16}, () => ({length:48000,sampleRate:48000}));
function fakeContext() {
  const scheduled = [], created = [];
  const context = {currentTime: 10, destination: {},
    createGain: () => ({gain:{value:0,setValueAtTime(v){this.value=v}},connect(){},disconnect(){}}),
    createBufferSource: () => {
      const s = {start(...args){scheduled.push(args)},stop(){this.stopped=true},connect(){},disconnect(){}};
      created.push(s); return s;
    }};
  return {context,scheduled,created};
}
test('validates 16 same-grid tracks', () => assert.equal(validateBuffers(buffers),1));
test('rejects missing, excess, unequal and invalid buffers', () => {
  for (const b of [[], [...buffers,buffers[0]], [{length:0,sampleRate:48000}],
      [buffers[0],{length:44100,sampleRate:44100}]]) assert.throws(()=>validateBuffers(b),RangeError);
});
test('all 16 nodes receive the same timestamp and offset', () => {
  const {context,scheduled}=fakeContext(); const e=new PracticeEngine(context,buffers);
  assert.equal(e.start(.25,.125),10.125);
  assert.deepEqual(scheduled,Array.from({length:16},()=>[10.125,.25]));
});
test('gain normalization, mute and solo', () => {
  assert.deepEqual(effectiveGains([1,.5],[false,false],[false,false]),[.5,.25]);
  assert.deepEqual(effectiveGains([1,1],[true,false],[true,true]),[0,.5]);
  assert.deepEqual(effectiveGains([1,1],[false,false],[true,false]),[.5,0]);
});
test('independent controls and input validation', () => {
  const {context}=fakeContext(); const e=new PracticeEngine(context,buffers);
  e.setLevel(3,1); assert.equal(e.gains[3].gain.value,1/16);
  e.setSolo(3,true); assert.equal(e.gains[4].gain.value,0);
  e.setMute(3,true); assert.equal(e.gains[3].gain.value,0);
  assert.throws(()=>e.setLevel(16,1)); assert.throws(()=>e.setLevel(0,NaN));
  assert.throws(()=>e.start(1)); 
});
test('restart stops old nodes and disposal stops current nodes',()=>{
  const {context,created}=fakeContext(); const e=new PracticeEngine(context,buffers);
  e.start(); e.start(); assert.ok(created.slice(0,16).every(s=>s.stopped));
  e.dispose(); assert.ok(created.every(s=>s.stopped)); assert.equal(e.sources.length,0);
});
