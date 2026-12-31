import test from 'node:test';
import assert from 'node:assert/strict';
import {sample,estimate,deadline} from '../src/group-clock.js';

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
