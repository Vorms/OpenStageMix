import test from 'node:test';
import assert from 'node:assert/strict';
import {NetworkWindow,probePracticeServer} from '../src/server-availability.js';

test('availability probe is one lightweight uncached same-origin HEAD, not an audio file',async()=>{
  const controller=new AbortController();let calls=0;
  const ok=await probePracticeServer(controller.signal,async(path,opts)=>{
    calls++;assert.equal(path,'./blocks.html');assert.equal(opts.method,'HEAD');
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
