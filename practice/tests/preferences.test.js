import test from 'node:test';
import assert from 'node:assert/strict';
import {settings,restoreMix} from '../src/preferences.js';

test('only stable identities survive revisions and solo is temporary',()=>{
  const mix={bundle:'old',master:-7,tracks:[
    {id:'a',level:2,pan:-200,mute:true,solo:true},{id:'slot-1',level:.9}]};
  assert.deepEqual(settings(mix,'new',[{id:'b'},{id:'a'},{}]),{master:0,tracks:[
    {id:'b',level:.5,pan:0,mute:false},{id:'a',level:1,pan:-100,mute:true},
    {id:'slot-2',level:.5,pan:0,mute:false}]});
  assert.equal(settings(mix,'old',[{},{}]).tracks[1].level,.9);
  assert.equal(settings(mix,'new',[{},{}]).tracks[1].level,.5);
  assert.equal(settings({tracks:'broken'},'new',[{id:'x'}]).tracks[0].level,.5);
});

test('mono centres saved pan, preserves it on edits and clears it on reset',t=>{
  const controls={'production-title':{dataset:{key:'song'},textContent:'Song'},
    'master-level':{oninput(){}},'reset-mix':{}};
  const level={oninput(){}}, mute={onchange(){}}, solo={onchange(){}};
  const pan={disabled:true,oninput(){if(this.disabled)assert.equal(this.value,'0');}};
  let raw=JSON.stringify({version:1,mixes:[{key:'song',bundle:'b',master:-6,
    tracks:[{id:'a',pan:37,level:.4,mute:true}]}]});
  const original=Object.getOwnPropertyDescriptor(globalThis,'localStorage');
  t.after(()=>{
    delete globalThis.document;
    if(original)Object.defineProperty(globalThis,'localStorage',original);
    else delete globalThis.localStorage;
  });
  Object.defineProperty(globalThis,'localStorage',{configurable:true,
    value:{getItem:()=>raw,setItem:(_,value)=>{raw=value;}}});
  globalThis.document={getElementById:id=>controls[id],
    querySelectorAll:()=>[{querySelectorAll:()=>[level,mute,solo,pan]}]};
  const restore=()=>restoreMix('b',[{id:'a'}]);
  const save=restore();
  assert.deepEqual([pan.value,level.value,mute.checked,controls['master-level'].value],['0','0.4',true,'-6']);
  level.value='0.2';
  save();
  pan.disabled=false;
  restore();
  assert.deepEqual([pan.value,level.value],['37','0.2']);
  pan.disabled=true;
  const saveMono=restore();
  controls['reset-mix'].onclick();
  saveMono();
  pan.disabled=false;
  restore();
  assert.deepEqual([pan.value,mute.checked],['0',false]);
});
