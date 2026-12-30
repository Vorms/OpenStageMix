import test from 'node:test';
import assert from 'node:assert/strict';
import {mountRehearsal} from '../src/rehearsal-panel.js';

function mount(supported=true) {
  const entries={};
  const panel={hidden:true,querySelector:key=>entries[key]??={options:[],add(o){this.options.push(o);}}};
  const tempos=[];
  const original=globalThis.Option;
  globalThis.Option=class {constructor(label,value){this.value=value;}};
  try {
    const controls=mountRehearsal(panel,n=>tempos.push(n),supported);
    return {entries,controls,tempos,panel};
  } finally {
    if(original===undefined)delete globalThis.Option;
    else globalThis.Option=original;
  }
}

test('panel shows neutral values and preserves signed selections without exposing writable state',()=>{
  const {entries:e,controls,tempos,panel}=mount();
  assert.equal(panel.hidden,false);
  assert.equal(e['#tempo-percent'].options.length,16);
  assert.equal(e['#pitch-steps'].options.length,13);
  for(const [percent,steps] of [[50,-6],[125,6]]) {
    e['#tempo-percent'].value=String(percent);
    e['#pitch-steps'].value=String(steps);
    e.fieldset.onchange();
    assert.deepEqual(controls.read(),{tempo:percent,pitch:steps});
    assert.ok(Object.isFrozen(controls.read()));
    assert.equal(e['#rehearsal-values'].textContent,percent+'% · '+(steps>0?'+':'')+steps+' st');
    controls.lock(true);
    assert.equal(e.fieldset.disabled,true);
    controls.lock(false);
    assert.equal(e.fieldset.disabled,false);
  }
  e['#normal-speed'].onclick();
  assert.deepEqual(tempos,[100,50,125,100]);
  assert.deepEqual(controls.read(),{tempo:100,pitch:0});
  assert.equal(e['#rehearsal-values'].textContent,'100% · 0 st');
});

test('unlocking transport cannot enable unsupported DSP',()=>{
  const {entries,controls}=mount(false);
  controls.lock(true);
  controls.lock(false);
  assert.equal(entries.fieldset.disabled,true);
  assert.match(entries['#rehearsal-info'].textContent,/HTTPS/);
});
