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
test('independent gains, mute and solo', () => {
  assert.deepEqual(effectiveGains([1,.5],[false,false],[false,false]),[10**.3,1]);
  assert.deepEqual(effectiveGains([1,1],[true,false],[true,true]),[0,10**.3]);
  assert.deepEqual(effectiveGains([1,1],[false,false],[true,false]),[10**.3,0]);
});
test('independent controls and input validation', () => {
  const {context}=fakeContext(); const e=new PracticeEngine(context,buffers);
  e.setLevel(3,1); assert.equal(e.gains[3].gain.value,10**.3);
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

test('engine diagnostics tap does not modify original routing or scheduling', () => {
  const {context,scheduled,created}=fakeContext();
  context.state = 'running';
  const connections = [], disconnections = [], logs = [];
  const analyser = {
    fftSize: 0, connect() {assert.fail('probe must not connect to output');},
    disconnect() {disconnections.push('probe');},
    getFloatTimeDomainData(data) {data.fill(0); data[10]=.25; data[20]=-.5;}
  };
  context.createAnalyser = () => analyser;
  context.createGain = () => ({gain:{value:0,setValueAtTime(v){this.value=v}},
    connect(target){connections.push(target);},disconnect(target){disconnections.push(target);}});
  const engine = new PracticeEngine(context,buffers.slice(0,2),context.destination,{log: s=>logs.push(s)});
  assert.deepEqual(connections,[context.destination,context.destination,analyser,analyser]);
  assert.equal(analyser.fftSize,32768);
  assert.equal(analyser.channelCount,1);
  assert.equal(engine.start(),10.1);
  assert.deepEqual(scheduled,[[10.1,0],[10.1,0]]);
  assert.equal(engine.gains[0].gain.value,1);
  assert.match(logs.find(s=>s.includes('Track 1:')), /start accepted/);
  const meter=engine.sampleOutput();
  assert.equal(meter.peak,.5);
  assert.equal(meter.nonzero,2);
  assert.equal(meter.frames,32768);
  assert.equal(meter.rms,Math.sqrt((.25**2+.5**2)/32768));
  assert.match(logs.at(-1), /Mix probe:.*nonzero=2\/32768/);
  engine.setMute(0,true);
  assert.match(logs.at(-1), /Effective gains: 0.00000, 1.00000/);
  created[0].onended();
  assert.match(logs.at(-1), /Track 1 ended.*remaining=1/);
  engine.dispose();
  assert.equal(engine.sampleOutput(),null);
  assert.ok(disconnections.includes('probe'));
  assert.ok(disconnections.includes(analyser));
  assert.equal(engine.sources.length,0);
});

test('missing analyser or throwing log callback does not prevent playback', () => {
  const {context,scheduled}=fakeContext();
  const engine=new PracticeEngine(context,buffers.slice(0,1),context.destination,{log(){throw new Error('logger failed');}});
  assert.equal(engine.sampleOutput(),null);
  assert.equal(engine.start(),10.1);
  assert.deepEqual(scheduled,[[10.1,0]]);
  engine.dispose();
});

test('failure connecting a diagnostic tap preserves destination connections', () => {
  const {context,scheduled}=fakeContext();
  const probe={disconnect() {}};
  context.createAnalyser=()=>probe;
  let connectedToDestination=0;
  context.createGain=()=>({gain:{value:0,setValueAtTime(v){this.value=v}},
    connect(target){if(target===context.destination) connectedToDestination++; else throw new Error('probe refused');},
    disconnect(target){assert.notEqual(target,context.destination);}});
  const log=[];
  const engine=new PracticeEngine(context,buffers.slice(0,2),context.destination,{log:s=>log.push(s)});
  assert.equal(connectedToDestination,2);
  assert.match(log[0],/Mix probe unavailable/);
  assert.equal(engine.sampleOutput(),null);
  engine.start();
  assert.equal(scheduled.length,2);
  engine.dispose();
});

test('slot count, cancellation and selecting a subset never renormalize active channels',()=>{
  for(const n of [1,11,16]){
    const levels=Array(n).fill(.5), muted=Array(n).fill(false), solo=Array(n).fill(false);
    const gains=effectiveGains(levels,muted,solo);
    assert.deepEqual(gains,Array(n).fill(1));
    if(n>1)assert.equal(gains[0]-gains[1],0);
    solo[0]=true;
    assert.deepEqual(effectiveGains(levels,muted,solo),[1,...Array(n-1).fill(0)]);
    muted[0]=true;
    assert.deepEqual(effectiveGains(levels,muted,solo),Array(n).fill(0));
  }
});
