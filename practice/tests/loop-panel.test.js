// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';
import assert from 'node:assert/strict';
import {mountLoopPanel} from '../src/loop-panel.js';

test('score gestures move B, remove marks and respect song boundaries',()=>{
  const controls=new Map();
  function get(id) {
    if(!controls.has(id))controls.set(id,{setAttribute(){},value:'',
      get valueAsNumber(){return this.value==='' ? NaN : Number(this.value);}});
    return controls.get(id);
  }
  const engine={snapshot:()=>({duration:20}),setLoop(range){this.loop=range;return Promise.resolve();}};
  const panel=mountLoopPanel(get,()=>engine,()=>{});
  panel.render({state:'ready'},false,true,'one');
  assert.ok(get('loop-tools').hidden && get('loop-panel').hidden);
  function tap(t,a,b=NaN) {
    panel.mark(t,false);
    assert.deepEqual(panel.marks(),[a,b]);
    assert.deepEqual(engine.loop,Number.isFinite(b)?{a,b}:null);
  }
  tap(3,3);tap(7,3,7);tap(5,3,5);tap(3.1,3,5);
  tap(5,3);tap(6,3,6);tap(2,2);tap(2,NaN);
  tap(0,0);tap(4,0,4);tap(0,NaN);tap(3,3);
  panel.render({state:'ready'},false,false,'two');
  assert.deepEqual(panel.marks(),[NaN,NaN]);
  assert.ok(get('loop-tools').hidden && get('loop-panel').hidden);
  const numeric=mountLoopPanel(get,()=>engine,()=>{},true);
  numeric.render({state:'ready'},false,false,'test');
  assert.equal(get('loop-panel').hidden,false);
});
