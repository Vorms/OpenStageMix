import test from 'node:test';
import assert from 'node:assert/strict';
import {NetworkWindow,probePracticeServer,ConnectivityTrace} from '../src/server-availability.js';

test('availability probe is one lightweight uncached same-origin HEAD, not an audio file',async()=>{
  const controller=new AbortController();let calls=0;
  const ok=await probePracticeServer(controller.signal,async(path,opts)=>{
    calls++;assert.equal(path,'./connectivity.txt');assert.equal(opts.method,'HEAD');
    assert.equal(opts.cache,'no-store');assert.equal(opts.redirect,'error');
    return new Response(null,{status:200});
  });
  assert.equal(ok,true);assert.equal(calls,1);
  assert.equal(await probePracticeServer(controller.signal,async()=>new Response(null,{status:503})),false);
});
test('wait polls sequentially, parent cancellation and overall deadline stop probes',async()=>{
  const c=new AbortController();let calls=0;
  const network=new NetworkWindow({timeoutMs:1000,intervalMs:1});
  await network.waitForServer(async()=>++calls===3,c.signal);
  assert.equal(calls,3);assert.equal(network.probes,3);
  const blocked=new NetworkWindow({timeoutMs:30,intervalMs:2});
  await assert.rejects(blocked.waitForServer(async()=>false,c.signal),{name:'TimeoutError'});
  const canceled=new NetworkWindow({timeoutMs:1000,intervalMs:10});
  await assert.rejects(canceled.waitForServer(async()=>{c.abort();return false;},c.signal),{name:'AbortError'});
  assert.equal(canceled.probes,1);
});

test('trace alternates HEAD and GET, records safe outcomes and copies snapshots',async()=>{
  const trace=new ConnectivityTrace('a'.repeat(32),{online:()=>false});
  const signal=new AbortController().signal;
  trace.event('offline');
  assert.equal(await trace.probe(signal,async(path,opts)=>{
    assert.equal(path,'./connectivity.txt?run='+'a'.repeat(32)+'&probe=1');
    assert.equal(opts.method,'HEAD');return new Response(null,{status:503});}),false);
  assert.equal(await trace.probe(signal,async(path,opts)=>{
    assert.ok(path.endsWith('&probe=2'));assert.equal(opts.method,'GET');
    return new Response('ok\n');}),true);
  assert.equal(await trace.probe(signal,async()=>{throw Error('PRIVATE');}),false);
  assert.equal(await trace.probe(signal,async()=>new Response('bad')),false);
  const snapshot=trace.snapshot();
  assert.deepEqual(snapshot.probes.map(x=>x.outcome),['http-error','ok','network-error','invalid-body']);
  assert.equal(snapshot.events[0].online,false);
  assert.ok(!JSON.stringify(snapshot).includes('PRIVATE'));
  snapshot.probes[0].outcome='changed';
  assert.equal(trace.snapshot().probes[0].outcome,'http-error');
});
test('individual timeout is distinct from cancellation',async()=>{
  const rows=[], controller=new AbortController();
  const fetcher=async(_path,{signal})=>new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>resolve(new Response(null,{status:200})),100);
    signal.addEventListener('abort',()=>{clearTimeout(timer);reject(signal.reason);},{once:true});
  });
  assert.equal(await probePracticeServer(controller.signal,fetcher,{timeoutMs:10,onResult:r=>rows.push(r)}),false);
  assert.equal(rows[0].outcome,'timeout');
  const pending=probePracticeServer(controller.signal,fetcher,{onResult:r=>rows.push(r)});
  controller.abort();
  await assert.rejects(pending,{name:'AbortError'});
  assert.equal(rows[1].outcome,'cancelled');
});

test('late discovery grants one rebuild window, never renewed by another successful probe',async()=>{
  const c=new AbortController();
  const network=new NetworkWindow({timeoutMs:50,rebuildMs:70,intervalMs:0});
  await new Promise(r=>setTimeout(r,30));
  await network.waitForServer(async()=>true,c.signal);
  const first=network.signal;
  assert.equal(network.phase,'reconstruction');
  await new Promise(r=>setTimeout(r,30)); // past original 50ms discovery
  assert.equal(network.expired,false);
  await network.waitForServer(async()=>true,c.signal);
  assert.equal(network.signal,first);
  await new Promise(r=>setTimeout(r,50));
  assert.equal(network.expired,true);
});
