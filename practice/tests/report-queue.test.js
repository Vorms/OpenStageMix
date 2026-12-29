import test from 'node:test';
import assert from 'node:assert/strict';
import {ReportQueue,getClientId} from '../src/report-queue.js';
function setup() {
  const entries=new Map();let counter=0,now=0;
  const storage={getItem:k=>entries.get(k),setItem:(k,v)=>entries.set(k,v)};
  return {storage,create:()=>String(++counter).padStart(32,'0'),now:()=>now,advance:()=>{now+=15001}};
}
const report=(runId,reportKind='final')=>({runId,reportKind,log:'test'});
test('persistent client ID, retries preserve receipt identity across reload',async()=>{
  const opts=setup();let fail=true;const sent=[];
  assert.equal(getClientId(opts.storage,opts.create),getClientId(opts.storage,opts.create));
  const send=async r=>{sent.push(r);if(fail)throw Error('offline');return 'receipt'};
  const queue=new ReportQueue({...opts,send});
  const item=queue.enqueue(report('a'));
  assert.match((await queue.flushOne()).error,/offline/);
  assert.equal(await queue.flushOne(),null);
  const restored=new ReportQueue({...opts,send});
  fail=false;
  assert.deepEqual(await restored.flushOne(),{id:'receipt'});
  assert.equal(sent[1].reportId,item.reportId);
  assert.equal(restored.items.length,0);
});
test('checkpoints coalesce, final replaces unsent checkpoint, queue bounded',()=>{
  const queue=new ReportQueue(setup());
  queue.enqueue(report('a','start'));queue.enqueue(report('a','checkpoint'));
  assert.equal(queue.items.length,1);
  queue.enqueue(report('a'));
  assert.equal(queue.items.length,1);
  assert.equal(queue.items[0].reportKind,'final');
  for(let i=0;i<10;i++)queue.enqueue(report('z'+i));
  assert.equal(queue.items.length,4);
});


test('manual reopen supersedes only unsent reports of the same cumulative run',()=>{
  const queue=new ReportQueue(setup());
  queue.enqueue(report('other'));queue.enqueue(report('same'));
  queue.reopen('same');
  assert.deepEqual(queue.items.map(x=>x.runId),['other']);
  queue.enqueue(report('same','checkpoint'));
  assert.equal(queue.items.at(-1).reportKind,'checkpoint');
});
