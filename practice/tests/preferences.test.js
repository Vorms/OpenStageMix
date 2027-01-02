import test from 'node:test';
import assert from 'node:assert/strict';
import {settings} from '../src/preferences.js';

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
