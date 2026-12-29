import test from 'node:test';
import assert from 'node:assert/strict';
import {RecoveryBudget} from '../src/recovery-budget.js';

test('two attempts per incident; rearm after three scheduled audio seconds only',()=>{
  const b=new RecoveryBudget({now:()=>0});
  assert.equal(b.take().attempt,1);
  assert.equal(b.take().attempt,2);
  assert.equal(b.take().allowed,false);
  b.playbackStarted(10);
  assert.equal(b.observe(12.99,20),false);
  // Delayed watchdog cannot count clock time beyond the scheduled grid.
  assert.equal(b.observe(20,12.99),false);
  assert.equal(b.remaining().incident,0);
  assert.equal(b.observe(13,20),true);
  assert.equal(b.rearms,1);
  assert.deepEqual(b.remaining(),{incident:2,window:4});
  assert.equal(b.take().attempt,1);
});

test('seek/rebuild and HTTP retry restart stability rather than refund attempts',()=>{
  const b=new RecoveryBudget({now:()=>0});
  b.take();b.playbackStarted(10);b.observe(12,20);
  b.interrupted();
  assert.equal(b.observe(90,100),false);
  b.playbackStarted(100);
  b.httpRetry(102);
  assert.equal(b.observe(104,110),false);
  assert.equal(b.observe(105,110),true);
  assert.equal(b.remaining().incident,2);
});

test('sliding wall-clock ceiling survives rearms and expires exactly at 60 seconds',()=>{
  let now=0; const b=new RecoveryBudget({now:()=>now});
  for(let i=0;i<6;i++){
    now=i*1000;
    assert.equal(b.take().allowed,true);
    b.playbackStarted(i*5);assert.equal(b.observe(i*5+3,i*5+5),true);
  }
  now=59999;
  assert.equal(b.take().reason,'rolling 60-second attempt limit');
  assert.equal(b.remaining().window,0);
  now=60000;
  assert.equal(b.remaining().window,1);
  assert.equal(b.take().allowed,true);
  assert.equal(b.remaining().window,0);
  b.reset();
  assert.deepEqual(b.remaining(),{incident:2,window:6});
});
