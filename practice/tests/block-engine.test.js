import test from 'node:test';
import assert from 'node:assert/strict';
import {BlockEngine, loopRange, BLOCK_RATE, BLOCK_SECONDS} from '../src/block-engine.js';
import {loadWavBlock} from '../src/block-loader.js';

function fakeContext() {
  const sources = [];
  const context = {sampleRate: BLOCK_RATE, state:'running', currentTime: 0, destination: {channelCount:2},
    resume: async()=>{},
    createGain:()=>({gain:{value:0,setValueAtTime(v){this.value=v},cancelScheduledValues(){},setTargetAtTime(v){this.value=v}},connect(){},disconnect(){}}),
    createChannelMerger:()=>({connect(){},disconnect(){}}),
    createBufferSource:()=>{
      const s={start(when,offset=0){this.when=when;this.offset=offset},stop(at){this.cutoff=at;this.stopped=true},playbackRate:{value:1},connect(){},disconnect(){this.disconnected=true}};
      sources.push(s); return s;
    }};
  return {context,sources};
}
const fakeBlock = tracks => Array.from({length:tracks},()=>({sampleRate:BLOCK_RATE,length:BLOCK_RATE*BLOCK_SECONDS,numberOfChannels:1}));
async function settle(engine) {while(engine.pending) await engine.pending;}
function endBlock(sources,index,tracks) {
  for (const source of sources.slice(index*tracks,(index+1)*tracks)) source.onended?.();
}

test('60 blocks share one frame-aligned timeline and reserve at most two blocks',async()=>{
  const {context,sources}=fakeContext(), requests=[], log=[];
  const engine=new BlockEngine(context,{tracks:16,totalBlocks:60,loadBlock:async(index)=>{requests.push(index);return fakeBlock(16)},log:m=>log.push(m)});
  await engine.start();
  assert.deepEqual(requests,[0,1]);
  assert.equal(engine.snapshot().residentBlocks,2);
  const origin=sources[0].when;
  for(let i=0;i<60;i++){
    const block=sources.slice(i*16,(i+1)*16);
    assert.equal(block.length,16);
    assert.ok(block.every(s=>s.when===origin+i*BLOCK_SECONDS));
    context.currentTime=origin+(i+1)*BLOCK_SECONDS;
    endBlock(sources,i,16);
    await settle(engine);
    assert.ok(engine.snapshot().residentBlocks<=2);
  }
  assert.equal(engine.state,'ended');
  assert.equal(engine.snapshot().completed,60);
  assert.equal(engine.snapshot().underruns,0);
  assert.equal(engine.snapshot().peakPcmBytes,2*16*48000*5*4);
  assert.equal(engine.snapshot().reservedPcmBytes,0);
  assert.equal(requests.length,60);
  assert.ok(sources.every(s=>s.disconnected));
  assert.match(log.at(-1),/Test complete/);
});

test('late block is reported as underrun and stops all queued nodes',async()=>{
  const {context,sources}=fakeContext();
  let release;
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:3,loadBlock:async(index)=>index===2 ?
    new Promise(resolve=>release=resolve):fakeBlock(2)});
  await engine.start();
  context.currentTime=sources[0].when+5;
  endBlock(sources,0,2);
  await Promise.resolve();
  context.currentTime=sources[0].when+10;
  engine.check();
  assert.equal(engine.state,'error');
  assert.equal(engine.snapshot().underruns,1);
  assert.match(engine.snapshot().error,/Lead=0.0 ms; minimum=50 ms/);
  assert.ok(sources.slice(2).every(s=>s.stopped));
  release(fakeBlock(2));
  await settle(engine);
  assert.equal(sources.length,4);
});

test('stop during prebuffer cancels run and blocks restart until outstanding decode settles',async()=>{
  const {context,sources}=fakeContext();
  let release, signal, delayed=true;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:2,loadBlock:async(index,s)=>{
    signal=s;
    if(delayed){delayed=false; return new Promise(resolve=>release=resolve);}
    return fakeBlock(1);
  }});
  const pending=engine.start();
  await Promise.resolve(); await Promise.resolve();
  engine.stop();
  assert.equal(signal.aborted,true);
  assert.throws(()=>engine.start(),/wait/);
  release(fakeBlock(1));
  await pending;
  assert.equal(sources.length,0);
  await engine.start();
  assert.equal(engine.state,'playing');
  engine.dispose();
  assert.equal(engine.state,'disposed');
  assert.ok(sources.every(s=>s.stopped));
});

test('wrong decoded block fails before scheduling; gain controls persist across blocks',async()=>{
  const {context,sources}=fakeContext();
  const invalid=new BlockEngine(context,{tracks:1,totalBlocks:2,loadBlock:async()=>[]});
  await invalid.start();
  assert.equal(invalid.state,'error');
  assert.equal(sources.length,0);
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:3,loadBlock:async()=>fakeBlock(2)});
  engine.setTrack(0,'level',1); engine.setTrack(1,'mute',true);
  await engine.start();
  assert.equal(engine.gains[0].gain.value,10**.3);
  assert.equal(engine.gains[1].gain.value,0);
  engine.setTrack(0,'solo',true);
  assert.equal(engine.gains[0].gain.value,10**.3);
  engine.dispose();
});

test('loader requests one block sequentially and validates decoded format',async()=>{
  const urls=[], signal=new AbortController().signal;
  const context={decodeAudioData:async()=>fakeBlock(1)[0]};
  const decoded=await loadWavBlock(context,3,2,signal,async(url,options)=>{
    urls.push(url); assert.equal(options.signal,signal); assert.equal(options.cache,'no-store');
    return new Response(new Uint8Array(44+48000*5*2));
  });
  assert.equal(decoded.length,2);
  assert.deepEqual(urls,['./fixtures/blocks/block-003/track-01.wav','./fixtures/blocks/block-003/track-02.wav']);
  await assert.rejects(loadWavBlock(context,0,1,signal,async()=>new Response('bad')),/Wrong WAV size/);
  await assert.rejects(loadWavBlock(context,0,1,signal,async()=>new Response(null,{status:404})),/HTTP 404/);
});

test('loader aborts without requesting another track',async()=>{
  const controller=new AbortController(); let fetches=0;
  const context={decodeAudioData:async()=>{controller.abort();return fakeBlock(1)[0]}};
  await assert.rejects(loadWavBlock(context,0,2,controller.signal,async()=>{
    fetches++; return new Response(new Uint8Array(44+48000*5*2));
  }),{name:'AbortError'});
  assert.equal(fetches,1);
});

test('block that completes with only 29 ms lead reports the missed 50 ms deadline',async()=>{
  const {context,sources}=fakeContext();
  let release;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:3,loadBlock:async index=>index===2 ?
    new Promise(resolve=>release=resolve):fakeBlock(1)});
  await engine.start();
  const origin=sources[0].when;
  context.currentTime=origin+5;
  endBlock(sources,0,1);
  await Promise.resolve();
  context.currentTime=origin+10-.029;
  release(fakeBlock(1));
  await settle(engine);
  assert.equal(engine.state,'error');
  assert.equal(engine.snapshot().underruns,1);
  assert.match(engine.snapshot().error,/Lead=29.0 ms; minimum=50 ms/);
  assert.equal(engine.snapshot().reservedPcmBytes,0);
  assert.equal(sources[2].when,undefined);
});

test('adaptive four-block prebuffer remains bounded through a complete run',async()=>{
  const {context,sources}=fakeContext(), requests=[];
  const engine=new BlockEngine(context,{tracks:16,totalBlocks:12,initialTarget:()=>4,
    loadBlock:async index=>{requests.push(index);return fakeBlock(16);}});
  await engine.start();
  assert.deepEqual(requests,[0,1,2,3]);
  assert.equal(engine.snapshot().capacity,4);
  const origin=sources[0].when;
  for(let i=0;i<12;i++){
    context.currentTime=origin+(i+1)*BLOCK_SECONDS;
    endBlock(sources,i,16);
    await settle(engine);
    assert.ok(engine.snapshot().residentBlocks<=4);
  }
  assert.equal(engine.state,'ended');
  assert.equal(engine.snapshot().underruns,0);
  assert.equal(engine.snapshot().peakPcmBytes,4*16*48000*5*4);
});
test('adaptive target cannot exceed song length or hard capacity',async()=>{
  const {context}=fakeContext();
  const make=(target)=>new BlockEngine(context,{tracks:1,totalBlocks:2,initialTarget:()=>target,
    loadBlock:async()=>fakeBlock(1)});
  const engine=make(4);await engine.start();assert.equal(engine.snapshot().capacity,2);engine.dispose();
  const bad=make(5);await bad.start();assert.equal(bad.state,'error');assert.equal(bad.snapshot().residentBlocks,0);
});


test('seek rebuilds the common grid, preserves mix and does not claim skipped blocks', async()=>{
  const {context,sources}=fakeContext(), requests=[];
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:6,initialTarget:()=>3,
    loadBlock:async index=>{requests.push(index);return fakeBlock(2)}});
  await engine.start();
  engine.setTrack(0,'mute',true);
  engine.setTrack(0,'route','left');engine.setTrack(1,'route','right');
  const router=engine.outputRouter;
  const old=sources.slice();
  context.currentTime=1;
  await engine.seek(17.25);
  assert.ok(old.every(s=>s.stopped && s.disconnected));
  assert.deepEqual(requests,[0,1,2,3,4,5]);
  assert.equal(engine.snapshot().elapsed,17.25);
  assert.equal(engine.snapshot().seekCount,1);
  assert.equal(engine.outputRouter,router);
  assert.deepEqual(engine.snapshot().trackRoutes,['left','right']);
  assert.equal(engine.gains[0].gain.value,0);
  const segment=sources.slice(old.length);
  assert.ok(segment.slice(0,2).every(s=>s.offset===2.25 && Math.abs(s.when-1.15)<1e-9));
  assert.ok(segment.slice(2,4).every(s=>s.offset===0 && Math.abs(s.when-3.9)<1e-9));
  assert.ok(segment.slice(4).every(s=>Math.abs(s.when-8.9)<1e-9));
  for (let i=0;i<3;i++) {
    context.currentTime=segment[i*2].when+5-segment[i*2].offset;
    for(const source of segment.slice(i*2,i*2+2)) source.onended?.();
    await settle(engine);
  }
  assert.equal(engine.state,'ended');
  assert.equal(engine.snapshot().elapsed,30);
  assert.equal(engine.snapshot().completed,2);
  assert.equal(engine.snapshot().peakPcmBytes,3*2*240000*4);
});

test('rapid seek aborts stale decode, waits for settlement and uses latest position',async()=>{
  const {context,sources}=fakeContext(); let release, entered;
  const wait=new Promise(r=>{entered=r}); const requests=[]; let firstSignal;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:10,loadBlock:async(index,signal)=>{
    requests.push(index);
    if(index===3){firstSignal=signal;entered();return new Promise(r=>{release=r;});}
    return fakeBlock(1);
  }});
  await engine.start();
  const first=engine.seek(16);
  await wait;
  const second=engine.seek(27);
  const third=engine.seek(41);
  assert.equal(firstSignal.aborted,true);
  assert.deepEqual(requests,[0,1,3]);
  release(fakeBlock(1));
  await Promise.all([first,second,third]);
  assert.deepEqual(requests,[0,1,3,8,9]);
  assert.equal(engine.snapshot().elapsed,41);
  assert.equal(engine.snapshot().seekCount,3);
  assert.equal(sources.length,4);
  assert.equal(sources[2].offset,1);
});

test('seek during suspension preserves paused clock, stop during rebuilding wins',async()=>{
  const {context,sources}=fakeContext(); let resumeCalls=0;
  context.resume=async()=>{resumeCalls++;context.state='running'};
  let release, entered; const wait=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:6,loadBlock:async index=>{
    if(index===4){entered(); return new Promise(r=>{release=r})}
    return fakeBlock(1);
  }});
  await engine.start(); context.state='suspended'; context.currentTime=1;
  assert.throws(()=>engine.seek(NaN),/Invalid seek/);
  assert.throws(()=>engine.seek(-1),/Invalid seek/);
  assert.throws(()=>engine.seek(31),/Invalid seek/);
  await engine.seek(7);
  assert.equal(context.state,'suspended'); assert.equal(resumeCalls,1);
  assert.equal(engine.snapshot().elapsed,7);
  const pending=engine.seek(21);
  await wait; engine.stop(); release(fakeBlock(1)); await pending;
  assert.equal(engine.state,'stopped'); assert.equal(engine.snapshot().elapsed,21);
  assert.equal(engine.snapshot().residentBlocks,0);
  assert.ok(sources.every(s=>s.stopped));
});

test('seek to final partial block or exact end does not allocate excess PCM',async()=>{
  const {context,sources}=fakeContext(), requests=[];
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:6,initialTarget:()=>4,
    loadBlock:async index=>{requests.push(index);return fakeBlock(1)}});
  await engine.start(); await engine.seek(29.5);
  assert.deepEqual(requests,[0,1,2,3,5]);
  assert.equal(sources.at(-1).offset,4.5);
  assert.equal(engine.snapshot().residentBlocks,1);
  await engine.seek(30);
  assert.equal(engine.state,'ended'); assert.equal(engine.snapshot().elapsed,30);
  assert.equal(engine.snapshot().completed,0);
  assert.equal(engine.snapshot().residentBlocks,0);
});

test('recover a late watchdog without skipping unheard audio or overlapping old decode', async()=>{
  const {context,sources}=fakeContext(),requests=[];
  let release,entered;
  const wait=new Promise(r=>{entered=r;});
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:6,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async(index,signal)=>{
      requests.push(index);
      if(index===2 && requests.filter(x=>x===2).length===1){
        entered();return new Promise(r=>{release=r;});
      }
      return fakeBlock(2);
    }});
  engine.setTrack(1,'mute',true);engine.setTrack(0,'route','right');await engine.start();
  const origin=sources[0].when;
  context.currentTime=origin+5;endBlock(sources,0,2);await wait;
  context.currentTime=origin+10.25;
  engine.check();
  assert.equal(engine.state,'buffering');
  assert.equal(engine.snapshot().rebuilding,'recovery');
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().underruns,1);
  assert.equal(engine.snapshot().recoveryAttempts,1);
  assert.deepEqual(requests,[0,1,2]); // old decode still outstanding
  assert.ok(sources.slice(2).every(s=>s.stopped));
  release(fakeBlock(2));await settle(engine);
  assert.equal(engine.state,'playing');assert.equal(engine.snapshot().recoveries,1);
  assert.deepEqual(requests,[0,1,2,2,3]);
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.gains[1].gain.value,0);
  assert.deepEqual(engine.snapshot().trackRoutes,['right','centre']);
  assert.ok(sources.slice(4,6).every(s=>s.offset===0 && Math.abs(s.when-(context.currentTime+.15))<1e-8));
  assert.equal(engine.snapshot().peakPcmBytes,2*2*240000*4);
});

test('recovery attempts are bounded; invalid format does not recover',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:6,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async i=>{if(i>=2)throw new TransientHttpError('offline');return fakeBlock(1)}});
  await engine.start();context.currentTime=sources[0].when+5.1;endBlock(sources,0,1);
  await settle(engine);
  assert.equal(engine.state,'error');
  assert.equal(engine.snapshot().recoveryAttempts,2);
  assert.equal(engine.snapshot().recoveries,0);
  assert.equal(engine.snapshot().reservedPcmBytes,0);
  assert.equal(engine.snapshot().error,'offline');
  const invalid=new BlockEngine(context,{tracks:1,totalBlocks:4,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async i=>i===2?[]:fakeBlock(1)});
  await invalid.start();context.currentTime=sources.at(-2).when+5; sources.at(-2).onended?.();
  await settle(invalid);assert.equal(invalid.state,'error');assert.equal(invalid.snapshot().recoveryAttempts,0);
});

test('Stop during delayed recovery wins; paused recovery never resumes the context',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let calls=0, resumeCalls=0;
  context.resume=async()=>{resumeCalls++};
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:5,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async i=>{if(i===2 && ++calls===1)throw new TransientHttpError('offline');return fakeBlock(1)}});
  await engine.start();context.currentTime=sources[0].when+5.25; context.state='suspended';
  endBlock(sources,0,1);await settle(engine);
  assert.equal(engine.snapshot().recoveries,1);
  assert.equal(context.state,'suspended');assert.equal(resumeCalls,1);
  assert.ok(Math.abs(sources[2].offset-.25)<1/48000);
  const next=new BlockEngine(context,{tracks:1,totalBlocks:5,maxRecoveries:2,recoveryDelayMs:200,
    loadBlock:async i=>{if(i===2)throw new TransientHttpError('offline');return fakeBlock(1)}});
  await next.start();context.currentTime=sources.at(-2).when+5;sources.at(-2).onended?.();
  await new Promise(setImmediate);
  assert.equal(next.snapshot().rebuilding,'recovery');
  next.stop();await settle(next);assert.equal(next.state,'stopped');assert.equal(next.snapshot().recoveries,0);
});

test('two failed attempts consumed by first incident; second independent outage recovers',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let n2=0,n3=0;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:10,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async i=>{
      if(i===2 && ++n2<=2)throw new TransientHttpError('first outage');
      if(i===3 && ++n3===1)throw new TransientHttpError('second outage');
      return fakeBlock(1);
    }});
  await engine.start();context.currentTime=sources[0].when+5.1;endBlock(sources,0,1);
  await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(engine.snapshot().recoveryAttempts,2);
  assert.equal(engine.snapshot().recoveries,1);
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,0);
  // The restored segment starts at 5.1 seconds; actual audio clock must
  // advance by 3 seconds beyond its scheduled start (not the prebuffer).
  const first=sources[2];
  context.currentTime=first.when+2.9;engine.check();
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,0);
  context.currentTime=first.when+3.01;engine.check();
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,2);
  assert.equal(engine.snapshot().recoveryRearms,1);
  context.currentTime=first.when+5-first.offset;first.onended?.();
  await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(engine.snapshot().recoveries,2);
  assert.equal(engine.snapshot().recoveryAttempts,3);
  assert.equal(engine.snapshot().recoveryIncidentAttempts,1);
  assert.equal(engine.snapshot().recoveryWindowRemaining,3);
  assert.equal(engine.snapshot().underruns,0);
});

test('pause and seek cannot immediately rearm a partially used recovery budget',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let n=0;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:10,maxRecoveries:2,recoveryDelayMs:0,
    loadBlock:async i=>{if(i===2 && ++n===1)throw new TransientHttpError('offline');return fakeBlock(1);}});
  await engine.start();context.currentTime=sources[0].when+5.1;endBlock(sources,0,1);await settle(engine);
  const first=sources[2];context.currentTime=first.when+1;engine.check();
  context.state='suspended';
  for(let i=0;i<100;i++)engine.check(); // frozen audio clock
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,1);
  await engine.seek(30);
  assert.equal(context.state,'suspended');
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,1);
  context.state='running';
  const seekStart=sources.at(-2).when;
  context.currentTime=seekStart+2.95;engine.check();
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,1);
  context.currentTime=seekStart+3.1;engine.check();
  assert.equal(engine.snapshot().recoveryAttemptsRemaining,2);
  assert.equal(engine.snapshot().recoveryRearms,1);
});

test('network outage retains scheduled audio and refills missing block seamlessly',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let offline=true,probes=0,release,entered;
  const enteredProbe=new Promise(r=>{entered=r});
  const requests=[];
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:8,initialTarget:()=>3,maxRecoveries:2,
    probeServer:async signal=>{probes++;entered();await new Promise(r=>{release=r;});signal.throwIfAborted();return !offline;},
    networkTimeoutMs:1000,probeIntervalMs:1,
    loadBlock:async i=>{requests.push(i);if(i===3&&offline)throw new TransientHttpError('offline');return fakeBlock(2);}});
  await engine.start();const origin=sources[0].when;
  context.currentTime=origin+5.2;endBlock(sources,0,2);await enteredProbe;
  assert.equal(engine.state,'playing');assert.equal(engine.snapshot().networkWaiting,true);
  assert.ok(Math.abs(engine.snapshot().remainingAudio-9.8)<1e-8);
  assert.ok(sources.slice(2).every(s=>!s.stopped));
  assert.deepEqual(requests,[0,1,2,3]);assert.equal(probes,1);
  offline=false;context.currentTime=origin+7;release();await settle(engine);
  assert.equal(engine.state,'playing');assert.equal(engine.snapshot().networkSeamless,1);
  assert.equal(engine.snapshot().recoveryAttempts,0);
  assert.equal(engine.snapshot().networkDrains,0);
  assert.equal(sources[6].when,origin+15);
  assert.equal(sources[6].offset,0);
  assert.deepEqual(requests,[0,1,2,3,3]);
  assert.equal(engine.snapshot().peakPcmBytes,3*2*240000*4);
  engine.stop();
});

test('network drains to exact block boundary then resumes, no audio downloads while probe fails',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let offline=true,entered,release;
  const waiting=new Promise(r=>{entered=r});const requests=[];
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    networkTimeoutMs:1000,probeIntervalMs:1,probeServer:async signal=>{
      entered();await new Promise(r=>{release=r;});signal.throwIfAborted();return !offline;},
    loadBlock:async i=>{requests.push(i);if(i===2&&offline)throw new TransientHttpError('offline');return fakeBlock(1);}});
  await engine.start();const origin=sources[0].when;
  context.currentTime=origin+5.2;endBlock(sources,0,1);await waiting;
  context.currentTime=origin+10.2;endBlock(sources,1,1);engine.check();
  assert.equal(engine.state,'buffering');assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().networkDrains,1);assert.equal(engine.snapshot().recoveryAttempts,0);
  assert.deepEqual(requests,[0,1,2]);
  offline=false;release();await settle(engine);
  assert.equal(engine.state,'playing');assert.equal(engine.snapshot().recoveries,1);
  assert.equal(engine.snapshot().elapsed,10);assert.equal(engine.snapshot().networkWaiting,false);
  assert.equal(sources[2].offset,0);assert.deepEqual(requests,[0,1,2,2,3]);
  assert.equal(engine.snapshot().peakPcmBytes,2*240000*4);
  engine.stop();
});

test('network deadline expires without consuming reconstruction attempts; Stop cancels probe',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  for(const stop of [false,true]){
    const {context,sources}=fakeContext();let entered,requests=0;
    const waiting=new Promise(r=>{entered=r});
    const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
      networkTimeoutMs:40,probeIntervalMs:2,probeServer:async()=>{entered();return false;},
      loadBlock:async i=>{requests++;if(i>=2)throw new TransientHttpError('offline');return fakeBlock(1);}});
    await engine.start();context.currentTime=sources[0].when+5;endBlock(sources,0,1);await waiting;
    if(stop)engine.stop();
    await settle(engine);
    assert.equal(engine.state,stop?'stopped':'error');
    if(!stop)assert.match(engine.snapshot().error,/Network recovery timed out/);
    assert.equal(engine.snapshot().recoveryAttempts,0);
    assert.equal(requests,3);
    assert.equal(engine.snapshot().networkWaiting,false);
    assert.equal(engine.snapshot().reservedPcmBytes,0);
  }
});

test('watchdog aborts late in-flight load before rebuilding, preserves exact position',async()=>{
  const {context,sources}=fakeContext();let release,entered,oldSignal,n=0;
  const waiting=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    networkTimeoutMs:1000,probeIntervalMs:1,probeServer:async()=>true,
    loadBlock:async(i,signal)=>{
      if(i===2&&++n===1){oldSignal=signal;entered();return new Promise(r=>{release=r;});}
      return fakeBlock(1);
    }});
  await engine.start();const origin=sources[0].when;
  context.currentTime=origin+5;endBlock(sources,0,1);await waiting;
  context.currentTime=origin+10.2;engine.check();
  assert.equal(oldSignal.aborted,true);
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().recoveryAttempts,0);
  assert.equal(n,1);
  release(fakeBlock(1));await settle(engine);
  assert.equal(engine.snapshot().recoveries,1);
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(n,2);
  engine.stop();
});

test('manual reconnect after timeout resumes exact drained position with unchanged gains',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let offline=true,entered;
  const waiting=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    networkTimeoutMs:40,probeIntervalMs:2,probeServer:async()=>{entered();return !offline;},
    loadBlock:async i=>{if(i>=2&&offline)throw new TransientHttpError('offline');return fakeBlock(1);}});
  await engine.start();
  engine.gains[0].gain.value=.37;
  engine.setTrack(0,'route','right');
  const origin=sources[0].when;
  context.currentTime=origin+5.2;endBlock(sources,0,1);await waiting;
  context.currentTime=origin+10.2;endBlock(sources,1,1);engine.check();
  await settle(engine);
  assert.equal(engine.state,'error');
  assert.equal(engine.snapshot().manualReconnectAvailable,true);
  assert.equal(engine.snapshot().elapsed,10);
  offline=false;
  engine.reconnect();
  await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().manualReconnects,1);
  assert.equal(engine.snapshot().manualReconnectAvailable,false);
  assert.equal(engine.gains[0].gain.value,.37);
  assert.deepEqual(engine.snapshot().trackRoutes,['right']);
  engine.stop();
  assert.throws(()=>engine.reconnect());
});

test('late server return allows reconstruction across discovery deadline',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();
  let offline=true,entered;
  const waiting=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    networkTimeoutMs:250,networkRebuildMs:450,probeIntervalMs:2,
    probeServer:async()=>{entered();return !offline;},
    loadBlock:async i=>{
      if(i>=2&&offline)throw new TransientHttpError('offline');
      if(i>=2)await new Promise(r=>setTimeout(r,125));
      return fakeBlock(1);
    }});
  await engine.start();engine.setTrack(0,'route','left');
  const origin=sources[0].when;
  context.currentTime=origin+5.2;endBlock(sources,0,1);await waiting;
  context.currentTime=origin+10.2;endBlock(sources,1,1);engine.check();
  await new Promise(r=>setTimeout(r,160));offline=false;
  await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().recoveries,1);
  assert.deepEqual(engine.snapshot().trackRoutes,['left']);
  engine.stop();
});

test('rebuild timeout retains position and manual reconnect option',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();
  let calls=0,entered;
  const waiting=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    networkTimeoutMs:100,networkRebuildMs:30,probeIntervalMs:1,
    probeServer:async()=>{entered();return true;},
    loadBlock:async i=>{
      if(i===2&&++calls===1)throw new TransientHttpError('offline');
      if(i>=2)await new Promise(r=>setTimeout(r,45));
      return fakeBlock(1);
    }});
  await engine.start();
  const origin=sources[0].when;
  context.currentTime=origin+10.2;endBlock(sources,0,1);await waiting;
  endBlock(sources,1,1);engine.check();
  await settle(engine);
  assert.equal(engine.state,'error');
  assert.match(engine.snapshot().error,/reconstruction/);
  assert.equal(engine.snapshot().networkRebuildTimeouts,1);
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().manualReconnectAvailable,true);
  assert.equal(engine.snapshot().reservedPcmBytes,0);
});

test('preload is silent and bounded, Play reuses decoded data without extra fetch',async()=>{
  const {context,sources}=fakeContext();context.state='suspended';
  let resumes=0,requests=[];
  context.resume=async()=>{resumes++;context.state='running';};
  const engine=new BlockEngine(context,{tracks:2,totalBlocks:10,initialTarget:()=>3,
    loadBlock:async i=>{requests.push(i);return fakeBlock(2);}});
  await engine.prepare();
  assert.equal(engine.state,'ready');
  assert.equal(engine.snapshot().preparedBlocks,3);
  assert.equal(engine.snapshot().preparedBeforePlay,true);
  assert.ok(engine.snapshot().preparationMs>=0);
  assert.equal(engine.snapshot().elapsed,0);
  assert.equal(engine.snapshot().reservedPcmBytes,3*2*240000*4);
  assert.equal(context.state,'suspended');
  assert.equal(resumes,0);
  assert.equal(sources.length,0);
  engine.setTrack(0,'level',.25);
  await engine.playPrepared();
  assert.equal(engine.state,'playing');
  assert.equal(resumes,1);
  assert.equal(sources.length,6);
  assert.deepEqual(requests,[0,1,2]);
  assert.equal(engine.levels[0],.25);
  engine.stop();
  await engine.prepare();
  engine.stop();
  assert.equal(engine.snapshot().reservedPcmBytes,0);
  assert.throws(()=>engine.playPrepared());
});

test('network reconstruction with paused short tail preserves unplayed position and suspension',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();
  let failed=false;
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,maxRecoveries:2,
    probeServer:async()=>true,networkTimeoutMs:1000,networkRebuildMs:1000,
    loadBlock:async i=>{
      if(i===2&&!failed){failed=true;throw new TransientHttpError('offline');}
      return fakeBlock(1);
    }});
  await engine.start();
  const origin=sources[0].when;
  context.currentTime=origin+9.98;context.state='suspended';
  endBlock(sources,0,1);
  await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(context.state,'suspended');
  assert.ok(Math.abs(engine.snapshot().elapsed-9.98)<1/48000+1e-9);
  assert.equal(engine.snapshot().recoveries,1);
  engine.stop();
});

test('adaptive growth and natural shrink preserve one grid through 120 blocks and never evict a scheduled source',async()=>{
  const {context,sources}=fakeContext();let wall=0;const requests=[];
  const engine=new BlockEngine(context,{tracks:16,totalBlocks:120,adaptiveBuffer:true,
    loadNow:()=>wall,loadBlock:async i=>{requests.push(i);wall+=i===2||i===3?3400:900;return fakeBlock(16);}});
  await engine.start();
  const origin=sources[0].when;
  assert.equal(engine.snapshot().bufferTarget,2);
  context.currentTime=origin+5;endBlock(sources,0,16);await settle(engine);
  assert.equal(engine.snapshot().bufferTarget,4);
  assert.deepEqual(requests,[0,1,2,3,4]);
  assert.equal(engine.snapshot().peakPcmBytes,4*16*240000*4);
  let shrank=false,skippedRefill=false;
  for(let i=1;i<120;i++){
    const block=sources.slice(i*16,(i+1)*16);
    assert.equal(block.length,16);
    assert.ok(block.every(s=>Math.abs(s.when-(origin+i*5))<1e-8&&!s.stopped));
    const before=engine.snapshot(), count=requests.length;
    context.currentTime=origin+(i+1)*5;
    endBlock(sources,i,16);await settle(engine);
    const after=engine.snapshot();
    assert.ok(after.residentBlocks<=after.capacity&&after.capacity<=4);
    if(after.bufferTarget<before.bufferTarget) {
      shrank=true;
      assert.ok(after.residentBlocks>=after.bufferTarget||after.state==='ended');
      assert.equal(after.bufferShrinks,before.bufferShrinks+1);
    }
    if(before.bufferTarget<before.capacity&&after.state==='playing'&&requests.length===count)skippedRefill=true;
  }
  assert.equal(shrank,true);assert.equal(skippedRefill,true);
  assert.equal(engine.state,'ended');
  assert.equal(engine.snapshot().completed,120);
  assert.equal(engine.snapshot().reservedPcmBytes,0);
  assert.equal(engine.snapshot().bufferTarget,2);
  assert.equal(engine.snapshot().bufferGrows,2);
  assert.equal(engine.snapshot().bufferShrinks,2);
  assert.equal(engine.snapshot().underruns,0);
  assert.deepEqual(requests,Array.from({length:120},(_,i)=>i));
  assert.ok(sources.every(s=>!s.stopped));
});

test('adaptive network recovery increases target once and preserves exact position and routing',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  const {context,sources}=fakeContext();let offline=true,entered;
  const waiting=new Promise(r=>{entered=r});
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:8,adaptiveBuffer:true,maxRecoveries:2,
    networkTimeoutMs:1000,probeIntervalMs:1,probeServer:async()=>{entered();return !offline;},
    loadBlock:async i=>{if(i>=2&&offline)throw new TransientHttpError('offline');return fakeBlock(1);}});
  await engine.start();engine.setTrack(0,'route','right');
  const origin=sources[0].when;
  context.currentTime=origin+5.2;endBlock(sources,0,1);await waiting;
  assert.equal(engine.snapshot().bufferTarget,3);
  context.currentTime=origin+10.2;endBlock(sources,1,1);engine.check();
  offline=false;await settle(engine);
  assert.equal(engine.state,'playing');
  assert.equal(engine.snapshot().elapsed,10);
  assert.equal(engine.snapshot().bufferTarget,3);
  assert.equal(engine.snapshot().bufferGrows,1);
  assert.equal(engine.snapshot().bufferChanges[0].reason,'network-incident');
  assert.deepEqual(engine.snapshot().trackRoutes,['right']);
  assert.equal(engine.snapshot().peakPcmBytes,3*240000*4);
  engine.stop();
});

test('loop marks validate on the source grid including song end',()=>{
  for (const pair of [[null,1],[0,undefined],[NaN,1],[0,Infinity],[-1,1],[3,3],[4,2],[0,10.1],[0,.18]])
    assert.throws(()=>loopRange(...pair,10),RangeError);
  assert.deepEqual(loopRange(.000022,10,10),{a:1/48000,b:10});
  assert.equal(loopRange(0,.1875,10).b,.1875);
});

test('loop arms silently, repeats across blocks, cancels stale callbacks and stops',async()=>{
  const {context,sources}=fakeContext();
  const e=new BlockEngine(context,{totalBlocks:3,loadBlock:async()=>fakeBlock(16)});
  await e.prepare();
  await e.setLoop({a:4,b:5.5});
  assert.equal(sources.length,0);
  await e.playPrepared();
  for(let i=0;i<4;i++){
    const batch=sources.slice(i*32);
    assert.equal(batch.length,32);
    const start=batch[0].when;
    assert.ok(batch.slice(0,16).every(s=>s.offset===4 && s.when===start));
    assert.ok(batch.slice(16).every(s=>Math.abs(s.cutoff-start-1.5)<1e-8));
    context.currentTime=start+1;
    endBlock(batch,0,16);
    context.currentTime=start+1.501;
    assert.equal(e.check().elapsed,5.5);
    endBlock(batch,1,16);
    await settle(e);
    assert.equal(e.snapshot().elapsed,4);
    assert.equal(e.snapshot().residentBlocks,2);
    assert.equal(e.snapshot().completed,0);
  }
  const stale=sources.at(-1).onended;
  context.state='suspended';
  await e.seek(4.5);
  assert.equal(e.loop.a,4);
  context.state='running';
  await e.seek(5.5);
  assert.equal(e.loop,null);
  stale();
  assert.equal(e.snapshot().elapsed,5.5);
  const count=sources.length;
  e.setLoop({a:1,b:2});
  e.setLoop(null);
  e.setLoop({a:5,b:15});
  e.stop();
  await settle(e);
  assert.equal(e.loop,null);
  assert.equal(e.snapshot().reservedPcmBytes,0);
  assert.equal(sources.length,count);
});

test('loop uses output seconds for cutoff and latency compensation, including B at end',async()=>{
  const {context,sources}=fakeContext();
  const e=new BlockEngine(context,{totalBlocks:2,tracks:1,loadBlock:async()=>fakeBlock(1)});
  await e.start();
  e.bus={rate:1.25,latency:2560/48000,connect:()=>()=>{}};
  await e.setLoop({a:8,b:10});
  const last=sources.at(-1);
  assert.ok(Math.abs(last.cutoff-last.when-1.6)<1e-8);
  context.currentTime=last.when+.8+e.bus.latency;
  assert.ok(Math.abs(e.check().elapsed-9)<1e-8);
  context.currentTime=last.cutoff+e.bus.latency+.001;
  last.onended();
  await settle(e);
  assert.equal(e.snapshot().elapsed,8);
  e.stop();
});

test('loop recovery rebuilds at A, cancellation aborts the incident without restarting',async()=>{
  const {TransientHttpError}=await import('../src/http-recovery.js');
  for(const cancel of [false,true]) {
    const {context,sources}=fakeContext();
    let offline=false,entered;
    const waiting=new Promise(resolve=>{entered=resolve;});
    const engine=new BlockEngine(context,{totalBlocks:5,tracks:1,maxRecoveries:2,
      networkTimeoutMs:2000,probeIntervalMs:5,
      probeServer:async()=>{entered();return !offline;},
      loadBlock:async()=>{if(offline)throw new TransientHttpError('offline');return fakeBlock(1);}});
    await engine.prepare();
    await engine.setLoop({a:1,b:5});
    await engine.playPrepared();
    offline=true;
    context.currentTime=sources[0].cutoff+.001;
    sources[0].onended();
    await waiting;
    assert.equal(engine.snapshot().networkWaiting,true);
    if(cancel)engine.stop();
    offline=false;
    await settle(engine);
    assert.equal(engine.state,cancel?'stopped':'playing');
    assert.equal(sources.length,cancel?1:2);
    if(!cancel) {
      assert.equal(sources[1].offset,1);
      assert.equal(engine.loop.b,5);
      assert.equal(engine.recoveries,1);
    }
    engine.stop();
  }
});

test('prepared start inside a later block plays once to the end',async()=>{
  const {context,sources}=fakeContext();
  const engine=new BlockEngine(context,{tracks:1,totalBlocks:3,loadBlock:async()=>fakeBlock(1)});
  await engine.prepare();
  for(const invalid of [-1,NaN,Infinity,15])
    assert.throws(()=>engine.playPrepared(100,0,invalid),RangeError);
  assert.equal(sources.length,0);
  await engine.playPrepared(100,0,6.25);
  assert.equal(engine.loop,null);
  assert.equal(sources[0].offset,1.25);
  endBlock(sources,0,1);
  await settle(engine);
  endBlock(sources,1,1);
  assert.equal(engine.state,'ended');
  assert.equal(sources.length,2);
});

test('group preparation bounds position, absolute deadline and cancellation',async()=>{
  const {context,sources}=fakeContext(),loads=[];
  const e=new BlockEngine(context,{tracks:1,totalBlocks:6,loadBlock:async i=>{
    loads.push(i);return fakeBlock(1);
  }});
  await e.prepare();
  for(const f of [-1,0.1,30*BLOCK_RATE])assert.throws(()=>e.prepareGroup(f,100,0));
  await e.prepareGroup(6.25*BLOCK_RATE,100,0);
  assert.deepEqual(loads,[0,1,1,2]);
  assert.equal(sources.length,0);
  assert.equal(e.bus,null);
  for(const t of [NaN,Infinity,0.01])assert.throws(()=>e.startGroupAt(t));
  context.state='suspended';
  assert.throws(()=>e.startGroupAt(2));
  context.state='running';
  e.startGroupAt(2);
  assert.equal(sources[0].when,2);
  assert.equal(sources[0].offset,1.25);
  assert.equal(sources[1].when,5.75);
  assert.throws(()=>e.startGroupAt(3));
  e.stop();
  assert.ok(sources.every(s=>s.stopped && s.disconnected));
  assert.equal(e.run,null);
});

test('disarm during group preload invalidates unfinished work',async()=>{
  const {context,sources}=fakeContext();
  let resolve;
  const e=new BlockEngine(context,{tracks:1,totalBlocks:6,loadBlock:async i=>
    i<2?fakeBlock(1):new Promise(done=>{resolve=done})});
  await e.prepare();
  const pending=e.prepareGroup(12*BLOCK_RATE,100,0);
  await Promise.resolve();
  e.stop();
  resolve(fakeBlock(1));
  await pending;
  assert.equal(e.state,'stopped');
  assert.equal(sources.length,0);
  assert.throws(()=>e.startGroupAt(2));
});

// Stand-in node only observes ownership. Browser trials use the real worklet.
test('one early group bus released on disarm, stop, setup failure and cancellation',async t=>{
  const original=globalThis.AudioWorkletNode;
  t.after(()=>{if(original)globalThis.AudioWorkletNode=original;else delete globalThis.AudioWorkletNode;});
  for(const mode of ['disarm','stop','failure','cancel']) {
    const {context,sources}=fakeContext();
    let made=0,closed=0,disconnected=0;
    context.audioWorklet={addModule:async()=>{if(mode==='cancel')e.stop();}};
    globalThis.AudioWorkletNode=class {
      constructor(){
        made++;
        this.port={postMessage(){},close(){closed++;}};
      }
      connect(){if(mode==='failure')throw new Error('failed node');}
      disconnect(){disconnected++;}
    };
    const e=new BlockEngine(context,{tracks:1,totalBlocks:6,loadBlock:async()=>fakeBlock(1)});
    await e.prepare();
    await e.prepareGroup(0,90,2);
    assert.equal(made,mode==='cancel'?0:1);
    if(mode==='failure')assert.equal(e.state,'error');
    if(mode==='stop')e.startGroupAt(3);
    else assert.equal(sources.length,0);
    e.stop();
    e.stop();
    assert.equal(made,mode==='cancel'?0:1);
    assert.equal(closed,made);
    assert.equal(disconnected,made);
    assert.equal(e.snapshot().reservedPcmBytes,0);
  }
});
