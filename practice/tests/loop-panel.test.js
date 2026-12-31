// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';
import assert from 'node:assert/strict';
import {mountLoopPanel} from '../src/loop-panel.js';

test('draft marks are local and song changes discard both marks and selection',()=>{
  const controls=new Map();
  function get(id) {
    if (!controls.has(id)) controls.set(id,{setAttribute(){},value:''});
    return controls.get(id);
  }
  const panel=mountLoopPanel(get,()=>null,()=>{});
  get('loop-panel').open=true;
  const ready={state:'ready'};
  panel.render(ready,false,true,'first');
  get('loop-a-note').onclick();
  assert.ok(panel.selecting());
  panel.mark(3);
  assert.equal(get('loop-a').value,'3');
  get('loop-b-note').onclick();
  panel.mark(7);
  panel.render({state:'stopped'},false,true,'first');
  assert.equal(get('loop-b').value,'7');
  panel.render(ready,false,true,'first');
  get('loop-a-note').onclick();
  panel.render(ready,false,false,'second');
  assert.equal(panel.selecting(),false);
  assert.equal(get('loop-a').value,'');
  assert.equal(get('loop-b').value,'');
  assert.equal(get('loop-a-note').hidden,true);
});
