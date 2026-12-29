import test from 'node:test';
import assert from 'node:assert/strict';
import {withHttpRetry, TransientHttpError} from '../src/http-recovery.js';
import {loadWavBlock} from '../src/block-loader.js';

const signal = () => new AbortController().signal;
const stopOnAbort = s => new Promise((resolve,reject)=>{
  s.addEventListener('abort',()=>reject(s.reason),{once:true});
});
const valid = () => new Response(new Uint8Array(480044));
const context = {decodeAudioData:async()=>({sampleRate:48000,length:240000,numberOfChannels:1})};
const quick = {timeoutMs:25,delayMs:0};

test('stalled headers abort and retry once, with no overlapping request',async()=>{
  let calls=0, aborted=0, retry=0;
  const result=await withHttpRetry(async s=>{
    calls++;
    if(calls===1) {
      try { await stopOnAbort(s); } finally {aborted++;}
    }
    assert.equal(aborted,1); return 'received';
  },signal(),{...quick,onRetry:()=>retry++});
  assert.equal(result,'received'); assert.equal(calls,2); assert.equal(retry,1);
});

test('stalled body releases reader before retry; decoded only once',async()=>{
  let calls=0, canceled=0, decoded=0;
  const c={decodeAudioData:async()=>{decoded++;return context.decodeAudioData();}};
  const result=await loadWavBlock(c,0,1,signal(),async (path,{signal:s})=>{
    calls++;
    if(calls===1) return {ok:true,headers:new Headers(),body:{getReader:()=>({
      read:()=>stopOnAbort(s),cancel:async()=>{canceled++;},releaseLock(){}
    })}};
    assert.equal(canceled,1);
    return valid();
  },{httpRetry:quick});
  assert.equal(result.length,1);assert.equal(calls,2);assert.equal(decoded,1);
});

test('retry only transient HTTP status; permanent missing/invalid audio fails once',async()=>{
  let calls=0;
  const got=await loadWavBlock(context,0,1,signal(),async()=>{
    calls++; return calls===1 ? new Response(null,{status:503}) : valid();
  },{httpRetry:quick});
  assert.equal(got.length,1);assert.equal(calls,2);
  calls=0;
  await assert.rejects(loadWavBlock(context,0,1,signal(),async()=>{
    calls++;return new Response(null,{status:404});
  },{httpRetry:quick}),/HTTP 404/);
  assert.equal(calls,1);
  calls=0;
  await assert.rejects(loadWavBlock(context,0,1,signal(),async()=>{
    calls++;return new Response(new Uint8Array(4));
  },{httpRetry:quick}),/Wrong WAV size/);
  assert.equal(calls,1);
  calls=0;
  await assert.rejects(loadWavBlock({decodeAudioData:async()=>{throw new Error('invalid codec');}},0,1,signal(),
    async()=>{calls++;return valid();},{httpRetry:quick}),/invalid codec/);
  assert.equal(calls,1);
});

test('abort and exhaustion are bounded; no retry after parent cancellation',async()=>{
  let calls=0;
  await assert.rejects(withHttpRetry(async()=>{calls++;throw new TransientHttpError('offline');},signal(),quick),
    {name:'TransientHttpError'});
  assert.equal(calls,2);
  const controller=new AbortController();calls=0;
  await assert.rejects(withHttpRetry(async()=>{calls++;throw new TransientHttpError('offline');},controller.signal,
    {...quick,onRetry:()=>controller.abort()}),{name:'AbortError'});
  assert.equal(calls,1);
});

test('parallel transient retry does not decode twice or exceed batch size',async()=>{
  const counts=new Map(); let active=0,peak=0,decoded=0;
  const c={decodeAudioData:async()=>{decoded++;return context.decodeAudioData();}};
  await loadWavBlock(c,0,4,signal(),async path=>{
    active++;peak=Math.max(active,peak);
    const count=(counts.get(path)??0)+1;counts.set(path,count);
    await new Promise(r=>setTimeout(r,1));active--;
    return path.includes('track-02') && count===1 ? new Response(null,{status:502}) : valid();
  },{parallel:2,httpRetry:quick});
  assert.equal(decoded,4);assert.ok(peak<=2);
  assert.deepEqual([...counts.values()],[1,2,1,1]);
});
