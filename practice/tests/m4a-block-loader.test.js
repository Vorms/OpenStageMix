import test from 'node:test';
import assert from 'node:assert/strict';
import {createM4aLoader, validateM4aProbe} from '../src/m4a-block-loader.js';

const frames = 240640, rate = 48000;
function probe(offset = 0, length = frames) {
  const data = new Float32Array(length);
  for (const center of [48000,192000])
    for (let j=-2048; j<=2048; j++)
      data[center+j+offset] = .5*(1+Math.cos(Math.PI*j/2048))/2*Math.sin(2*Math.PI*997*j/rate);
  return {length, sampleRate:rate, numberOfChannels:1, getChannelData:()=>data};
}
function fixture() {
  const paths=[], logs=[];
  const source = probe(), data = new Float32Array(frames);
  data[0]=.25; data[239999]=-.125; data[240000]=.75;
  let count=0;
  const context = {
    decodeAudioData:async()=>++count===1 ? source : {length:frames, sampleRate:rate, numberOfChannels:1,getChannelData:()=>data},
    createBuffer:(channels,length,sampleRate)=>{
      const pcm=new Float32Array(length);
      return {length,sampleRate,numberOfChannels:channels,copyToChannel:source=>pcm.set(source),getChannelData:()=>pcm};
    }};
  const fetcher=async(path,opts)=>{
    paths.push(path); assert.equal(opts.cache,'no-store');
    return new Response(new Uint8Array(path.endsWith('probe.m4a') ? 1000 : 81000));
  };
  return {context,fetcher,paths,logs};
}
test('calibrated M4A loader preflights once, discards only explicit tail, logs actual bytes',async()=>{
  const f=fixture(), signal=new AbortController().signal;
  const load=createM4aLoader(f.context,2,f.fetcher,{log:s=>f.logs.push(s)});
  const b=await load(0,signal);
  assert.equal(b.length,2);
  assert.equal(b[0].length,240000);
  assert.equal(b[0].getChannelData(0)[0],.25);
  assert.equal(b[0].getChannelData(0)[239999],-.125);
  assert.match(f.logs[1],/alignment probe passed/);
  assert.match(f.logs.at(-1),/bytes=162000/);
  await load(1,signal);
  assert.deepEqual(f.paths,[
    './fixtures/blocks-m4a/probe.m4a',
    './fixtures/blocks-m4a/block-000/track-01.m4a',
    './fixtures/blocks-m4a/block-000/track-02.m4a',
    './fixtures/blocks-m4a/block-001/track-01.m4a',
    './fixtures/blocks-m4a/block-001/track-02.m4a']);
});
test('probe rejects unknown priming, absent markers, or wrong decoded length',()=>{
  assert.ok(validateM4aProbe(probe()).every(x=>Math.abs(x)<1));
  assert.throws(()=>validateM4aProbe(probe(1024)),/alignment probe marker/);
  assert.throws(()=>validateM4aProbe({...probe(),getChannelData:()=>new Float32Array(frames)}),/alignment probe marker/);
  assert.throws(()=>validateM4aProbe(probe(0,240000)),/expected 240640/);
});
test('failed probe never requests playback tracks',async()=>{
  const f=fixture();f.context.decodeAudioData=async()=>probe(1024);
  const load=createM4aLoader(f.context,16,f.fetcher);
  await assert.rejects(load(0,new AbortController().signal),/M4A alignment probe failed/);
  assert.equal(f.paths.length,1);
});
test('M4A rejects unexpectedly decoded length and oversized encoded body',async()=>{
  const f=fixture();let n=0;
  f.context.decodeAudioData=async()=>++n===1?probe():probe(0,240000);
  await assert.rejects(createM4aLoader(f.context,1,f.fetcher)(0,new AbortController().signal),/got 240000 frames/);
  const g=fixture();
  const f2=async path=>path.endsWith('probe.m4a')?g.fetcher(path,{cache:'no-store'}):new Response(new Uint8Array(262145));
  await assert.rejects(createM4aLoader(g.context,1,f2)(0,new AbortController().signal),/Wrong M4A size/);
});
test('M4A HTTP and cancellation failures do not continue to subsequent tracks',async()=>{
  const f=fixture(), controller=new AbortController();
  const loader=createM4aLoader(f.context,2,async(path,opts)=>{
    if(path.endsWith('probe.m4a'))return f.fetcher(path,opts);
    return new Response(null,{status:404});
  });
  await assert.rejects(loader(0,controller.signal),/HTTP 404/);
  const g=fixture(), ctrl=new AbortController();
  const l=createM4aLoader(g.context,2,async(path,opts)=>{
    if(!path.endsWith('probe.m4a'))ctrl.abort();
    return g.fetcher(path,opts);
  });
  await assert.rejects(l(0,ctrl.signal),{name:'AbortError'});
  assert.equal(g.paths.length,2);
});

test('parallel M4A retains separate normalized tracks and single sequential probe',async()=>{
  const f=fixture(), signal=new AbortController().signal;
  const load=createM4aLoader(f.context,4,f.fetcher,{parallel:4,log:s=>f.logs.push(s)});
  const buffers=await load(0,signal);
  assert.equal(buffers.length,4);
  assert.ok(buffers.every(b=>b.length===240000 && b.getChannelData(0)[239999]===-.125));
  assert.equal(f.paths[0],'./fixtures/blocks-m4a/probe.m4a');
  assert.equal(f.paths.filter(p=>p.endsWith('probe.m4a')).length,1);
  assert.match(f.logs.at(-1),/http_wall=.*; parallel=4; peak_encoded_bytes=324000/);
});
