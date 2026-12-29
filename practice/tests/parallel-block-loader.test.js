import test from 'node:test';
import assert from 'node:assert/strict';
import {loadWavBlock} from '../src/block-loader.js';
import {parseTestConfig} from '../src/test-config.js';

const bytes=480044;
const decoded=id=>({id,length:240000,sampleRate:48000,numberOfChannels:1});
const wait=ms=>new Promise(r=>setTimeout(r,ms));

test('engineering parameters are bounded and ignored outside explicit test mode',()=>{
  assert.deepEqual(parseTestConfig(''),{format:null,buffer:null,parallel:1,debug:false});
  assert.deepEqual(parseTestConfig('?buffer=4&parallel=8'),{format:null,buffer:null,parallel:1,debug:false});
  assert.deepEqual(parseTestConfig('?test=m4a&buffer=auto&parallel=8'),{format:'m4a',buffer:null,parallel:8,debug:false});
  assert.deepEqual(parseTestConfig('?test=m4a&buffer=3&parallel=4'),{format:'m4a',buffer:3,parallel:4,debug:false});
  assert.deepEqual(parseTestConfig('?test=wav&buffer=999&parallel=16'),{format:'wav',buffer:2,parallel:1,debug:false});
  assert.deepEqual(parseTestConfig('?test=m4a&buffer=4&buffer=3&parallel=8&parallel=2'),{format:'m4a',buffer:2,parallel:1,debug:false});
});

for(const parallel of [1,2,4,8]) {
  test(`HTTP batch ${parallel} bounded; decode sequential in original track order`,async()=>{
    let active=0, peak=0, decoding=0, decodePeak=0;
    const log=[], progress=[], started=[];
    const fetcher=async path=>{
      const track=Number(path.match(/track-(\d+)\.wav$/)[1]);
      started.push(track);active++;peak=Math.max(peak,active);
      return {ok:true,headers:new Headers(),arrayBuffer:async()=>{
        await wait(1+(16-track)%3);
        const data=new ArrayBuffer(bytes);new Uint8Array(data)[0]=track;
        active--;return data;
      }};
    };
    const context={decodeAudioData:async data=>{
      decoding++;decodePeak=Math.max(decodePeak,decoding);
      const id=new Uint8Array(data)[0];await wait(1);decoding--;return decoded(id);
    }};
    const buffers=await loadWavBlock(context,0,16,new AbortController().signal,fetcher,
      {parallel,log:s=>log.push(s),progress:p=>progress.push(p.decoded)});
    assert.equal(peak,parallel);
    assert.equal(decodePeak,1);
    assert.deepEqual(buffers.map(b=>b.id),Array.from({length:16},(_,i)=>i+1));
    assert.deepEqual(started,buffers.map(b=>b.id));
    assert.deepEqual(progress,Array.from({length:17},(_,i)=>i));
    assert.match(log.at(-1),new RegExp('http_wall=.*; parallel='+parallel+'; peak_encoded_bytes='+parallel*bytes));
  });
}

test('parallel HTTP failure cancels siblings and awaits their settlement',async()=>{
  let aborted=0,decodes=0,requests=0;
  const context={decodeAudioData:async()=>{decodes++;return decoded(1);}};
  const fetcher=async(path,{signal})=>{
    requests++;
    if(path.endsWith('track-02.wav'))return new Response(null,{status:404});
    return new Promise((resolve,reject)=>{
      if(signal.aborted){aborted++;reject(signal.reason);return;}
      signal.addEventListener('abort',()=>{aborted++;reject(signal.reason);},{once:true});
    });
  };
  await assert.rejects(loadWavBlock(context,0,16,new AbortController().signal,fetcher,{parallel:4}),/HTTP 404/);
  assert.equal(requests,4);
  assert.equal(aborted,3);
  assert.equal(decodes,0);
});

test('parallel abort while decoding cannot start another decode or batch',async()=>{
  const controller=new AbortController();
  let requests=0,decodes=0,release,started;
  const entered=new Promise(r=>{started=r;});
  const context={decodeAudioData:()=>{decodes++;started();return new Promise(r=>{release=r;});}};
  const fetcher=async()=>{requests++;return new Response(new Uint8Array(bytes));};
  const pending=loadWavBlock(context,0,16,controller.signal,fetcher,{parallel:2});
  await entered;
  controller.abort();release(decoded(1));
  await assert.rejects(pending,{name:'AbortError'});
  assert.equal(requests,2);assert.equal(decodes,1);
});

test('parallel response stream rejects beyond size bound without decoding',async()=>{
  let decodes=0;
  const context={decodeAudioData:async()=>{decodes++;return decoded(1);}};
  await assert.rejects(loadWavBlock(context,0,2,new AbortController().signal,
    async()=>new Response(new Uint8Array(bytes+1)),{parallel:2}),/Encoded track exceeds size limit/);
  assert.equal(decodes,0);
});


test('diagnostics require an explicit test format and one debug=1 parameter',()=>{
  for(const search of ['', '?debug=1','?test=m4a','?test=wav&debug=0','?test=wav&debug=1&debug=1','?test=wav&test=m4a&debug=1']) assert.equal(parseTestConfig(search).debug,false);
  assert.equal(parseTestConfig('?test=m4a&buffer=auto&parallel=8&debug=1').debug,true);
});
