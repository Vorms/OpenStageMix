import test from 'node:test';
import assert from 'node:assert/strict';
import {SampleGuard, CEILING} from '../src/sample-guard.js';
import {fader, setSmooth, masterGain, LEGACY_DB} from '../src/mixer-law.js';

test('detent, endpoints and monotone taper',()=>{
  assert.equal(fader(0),0);
  assert.equal(fader(.5),1);
  assert.equal(fader(1),10**.3);
  for(let i=1;i<=100;i++)assert.ok(fader(i/100)>fader((i-1)/100));
  assert.equal(masterGain(0),1);
  assert.equal(masterGain(-Infinity),0);
  assert.ok(masterGain(LEGACY_DB)<.032);
});

test('scheduled changes hold instantaneous value, unchanged channels do not ramp',()=>{
  const calls=[];
  const p={setValueAtTime:v=>calls.push(v),cancelAndHoldAtTime:t=>calls.push(t),
    linearRampToValueAtTime:(v,t)=>calls.push([v,t])};
  const context={state:'running',currentTime:1};
  for (const v of [1,1,0,.25]) setSmooth(p,v,context);
  assert.deepEqual(calls,[1,1,[0,1.005],1,[.25,1.005]]);
});

test('below ceiling samples pass exactly, including seams, silence and both layouts',()=>{
  for(const channels of [1,2]){
    const g=new SampleGuard(48000);
    for(const frames of [1,128,257,64]){
      const input=Array.from({length:channels},(_,k)=>Float32Array.from(
        {length:frames},(_,i)=>.7*Math.sin(i+.3*k)));
      const out=input.map(a=>new Float32Array(a.length));
      g.render(input,out);
      assert.deepEqual(out,input);
      g.render([],out);
      assert.ok(out.every(a=>a.every(v=>v===0)));
    }
    assert.equal(g.minimum,1);assert.equal(g.intervened,false);
  }
});

test('linked overload control catches first and last frames, hold and release use sample time',()=>{
  for(const rate of [44100,48000]){
    const g=new SampleGuard(rate);
    for(const n of [1,11,16]){
      const a=Float32Array.from({length:128},(_,i)=>i===0||i===127?n*fader(1):.1);
      const right=a.map(x=>-.25*x);
      g.render([a,right],[a,right]);
      assert.ok(a.every((x,i)=>Math.abs(x)<=CEILING+1e-6&&Math.abs(right[i]+x/4)<1e-6));
      assert.ok(Math.abs(a[127]-CEILING)<1e-6);
    }
    assert.equal(g.intervened,true);
    const low=g.gain;
    g.clearMeters();
    g.render([],[new Float32Array(rate/100)]);
    assert.equal(g.gain,low);
    g.render([],[new Float32Array(rate/10)]);
    assert.ok(Math.abs(g.gain-(1-(1-low)/Math.E))<1e-7);
  }
});

test('non-finite input silences both channels and latches the fault',()=>{
  const g=new SampleGuard(48000);
  const a=new Float32Array([1,NaN,1]),b=new Float32Array([.1,.1,.1]);
  g.render([a,b],[a,b]);
  assert.ok(g.fault && !a[1] && !b[1] && !a[2] && !b[2]);
});
