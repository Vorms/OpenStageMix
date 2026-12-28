import test from 'node:test';
import assert from 'node:assert/strict';
import {ReportLog, sendReport} from '../src/report-log.js';
import {PRACTICE_VERSION} from '../src/version.js';

test('archive is bounded and marks dropped lines; reset clears the run', () => {
  const log = new ReportLog(10);
  log.append('abc'); log.append('def'); log.append('ghi');
  assert.deepEqual(log.snapshot(), {log:'def\nghi', droppedLines:1});
  log.append('x'.repeat(11));
  assert.equal(log.snapshot().droppedLines,2);
  log.reset();
  assert.deepEqual(log.snapshot(), {log:'',droppedLines:0});
});

test('explicit report posts same-origin JSON and checks receipt', async () => {
  const id = 'a'.repeat(32);
  const report = {format:'wav',log:'sample'};
  assert.equal(await sendReport(report,async (path,opts)=>{
    assert.equal(path,'./api/diagnostics');
    assert.equal(opts.method,'POST');
    assert.equal(opts.headers['Content-Type'],'application/json');
    assert.equal(opts.redirect,'error');
    assert.deepEqual(JSON.parse(opts.body), {schema:1,version:PRACTICE_VERSION,...report});
    return new Response(JSON.stringify({id}),{status:201});
  }),id);
  assert.deepEqual(report,{format:'wav',log:'sample'});
});

test('failed, oversized or malformed receipt reports never claim success',async()=>{
  await assert.rejects(sendReport({},async()=>new Response('',{status:501})),/HTTP 501/);
  await assert.rejects(sendReport({},async()=>new Response('{"id":"bad"}')),/Invalid server receipt/);
  await assert.rejects(sendReport({log:'x'.repeat(1024*1024)},async()=>assert.fail('must not send')),/too large/);
  await assert.rejects(sendReport({},async()=>{throw Error('offline')}),/offline/);
});
