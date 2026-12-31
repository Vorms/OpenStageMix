import test from 'node:test';
import assert from 'node:assert/strict';
import {sample,estimate,deadline,stableMapping,projectionValid} from '../src/group-clock.js';

test('positive server offset, processing time and clients with independent epochs',()=>{
  for(const skew of [-8000,1500]) {
    const samples=[2,3,4,75].map(d=>sample(10,10+skew+d,110+skew+d,110+2*d));
    assert.deepEqual(estimate(samples,300),{offset:skew,rtt:4,uncertainty:8});
    assert.equal(deadline(samples,2300+skew,300,17).when,19);
    assert.throws(()=>deadline(samples,350+skew,300,17));
    assert.throws(()=>deadline(samples,Infinity,300,17));
    assert.throws(()=>estimate(samples,4000));
  }
});
test('reject malformed or uncertain clock samples',()=>{
  assert.throws(()=>sample(0,2,1,4));
  assert.throws(()=>sample(0,2,3,NaN));
  assert.throws(()=>sample(0,0,1,202));
  assert.throws(()=>estimate([1,2,60].map(x=>sample(0,x,x,4)),10));
  assert.throws(()=>estimate([1,2,3].map(x=>sample(0,x,x,50)),60));
});

test('render clock stalls prevent readiness and invalidate planned starts',()=>{
  const points=Array.from({length:8},(_,i)=>({at:i*100,audio:i/10}));
  assert.equal(stableMapping(points.slice(0,3)),false);
  assert.equal(stableMapping(points),true);
  points[7].audio-=.0145; // phase range within 15 ms, slope exceeds 2%
  assert.equal(stableMapping(points),false);
  points[7].audio-=.08;
  assert.equal(stableMapping(points),false);
  const plan={target:5000,offset:2000,when:4};
  assert.equal(projectionValid(plan,1000,2),true);
  assert.equal(projectionValid(plan,1000,1.95),false);
});

test('diagnostics distinguish short windows, slope alone and phase steps',async()=>{
  const {describeMapping}=await import('../src/group-clock.js');
  assert.deepEqual(describeMapping([]).reasons,['coverage']);
  const points=Array.from({length:7},(_,i)=>({at:i*100,audio:i/10}));
  assert.deepEqual(describeMapping(points).reasons,[]);
  points[6].audio=.587;
  assert.deepEqual(describeMapping(points).reasons,['slope']);
  points[6].audio=.6;
  points[3].audio=.26;
  const info=describeMapping(points);
  assert.deepEqual(info.reasons,['phase']);
  assert.equal(info.maxGap,100);
  assert.ok(info.phaseStep>39);
  assert.equal(stableMapping(points),false);
});
