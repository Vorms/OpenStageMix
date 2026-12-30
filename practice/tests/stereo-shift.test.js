import test from 'node:test';
import assert from 'node:assert/strict';
import {StereoShift,DELAY} from '../src/stereo-shift.js';

for(const [tempo,semi] of [[50,0],[125,0],[100,-6],[100,6],[50,6],[125,-6]]) {
  test('linked stereo correction at '+tempo+'% / '+semi+' st',()=>{
    const target=2**(semi/12), rate=tempo/100;
    const dsp=new StereoShift(target/rate);
    const l=new Float32Array(128),r=l.slice(),a=l.slice(),b=l.slice();
    let crossings=0,prev=0,maxJump=0;
    for(let start=0;start<48000*6;start+=128) {
      for(let i=0;i<128;i++) {
        l[i]=Math.sin(2*Math.PI*440*rate*(i+start)/48000);
        r[i]=-l[i];
      }
      dsp.process(l,r,a,b);
      for(let i=0;i<128;i++) {
        assert.ok(Math.abs(a[i]+b[i])<1e-6);
        if(start+i<DELAY) assert.equal(a[i],0);
        if(start+i>=48000) {
          if(prev<=0 && a[i]>0) crossings++;
          maxJump=Math.max(maxJump,Math.abs(a[i]-prev));
        }
        prev=a[i];
      }
    }
    assert.ok(Math.abs(crossings/5-440*target)<1.5,'frequency '+crossings/5);
    assert.ok(maxJump<0.1,'jump '+maxJump);
    dsp.reset();
    dsp.process(null,null,a,b);
    assert.ok(a.every(x=>x===0)&&b.every(x=>x===0));
  });
}
test('reject unsafe read distances',()=>{
  for(const r of [0,NaN,3,Infinity]) assert.throws(()=>new StereoShift(r),RangeError);
});
