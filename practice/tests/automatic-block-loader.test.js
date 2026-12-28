import test from 'node:test';
import assert from 'node:assert/strict';
import {AutomaticBlockLoader, availableFormats, initialBlockTarget} from '../src/automatic-block-loader.js';
const signal=()=>new AbortController().signal;
function setup(wavTime,aacTime,failAAC=false,failWAV=false) {
  let now=0;const calls=[];
  const loader = new AutomaticBlockLoader({formats:['wav','m4a'],now:()=>now,loaders:{
    wav:async i=>{calls.push(['wav',i]);now+=wavTime;if(failWAV)throw Error('wav failed');return ['wav'];},
    m4a:async i=>{calls.push(['m4a',i]);now+=aacTime;if(failAAC)throw Error('aac failed');return ['aac'];}
  }});
  return {loader,calls};
}
test('fast WAV is reused, no AAC download, no later format switch',async()=>{
  const {loader,calls}=setup(1000,200);
  assert.deepEqual(await loader.load(0,signal()),['wav']);
  await loader.load(1,signal());assert.deepEqual(calls,[['wav',0],['wav',1]]);
  assert.equal(loader.target,2);
});
test('slow WAV selects calibrated AAC and uses selected measured target',async()=>{
  const {loader,calls}=setup(4280,3000);
  assert.deepEqual(await loader.load(0,signal()),['aac']);
  await loader.load(1,signal());assert.deepEqual(calls,[['wav',0],['m4a',0],['m4a',1]]);
  assert.equal(loader.target,3);
});
test('failed AAC falls back to WAV without retaining both blocks',async()=>{
  const {loader,calls}=setup(5000,10,true);
  assert.deepEqual(await loader.load(0,signal()),['wav']);
  assert.deepEqual(calls,[['wav',0],['m4a',0],['wav',0]]);
  assert.equal(loader.target,4);
});
test('failed WAV selects AAC and cancellation prevents fallback',async()=>{
  const {loader}=setup(100,100,false,true);
  assert.deepEqual(await loader.load(0,signal()),['aac']);
  const {loader:cancelled,calls}=setup(100,100);
  const c=new AbortController();c.abort();
  await assert.rejects(cancelled.load(0,c.signal));
  assert.equal(calls.length,0);
});
test('only matching manifests can be paired; initial target is bounded',()=>{
  const a={bundleKey:'A'},b={bundleKey:'B'};
  assert.deepEqual(availableFormats(a,a),['wav','m4a']);
  assert.deepEqual(availableFormats(a,b),['wav']);
  assert.deepEqual(availableFormats(null,b),['m4a']);
  assert.deepEqual(availableFormats(null,null),[]);
  assert.deepEqual([0,2500,2501,4000,4001,20000].map(initialBlockTarget),[2,2,3,3,4,4]);
  assert.throws(()=>initialBlockTarget(NaN));
});
