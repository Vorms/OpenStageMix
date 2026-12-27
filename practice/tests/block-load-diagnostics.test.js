import test from 'node:test';
import assert from 'node:assert/strict';
import {loadWavBlock} from '../src/block-loader.js';

const WAV_BYTES = 44 + 48000 * 5 * 2;
const decoded = {length: 240000, sampleRate: 48000, numberOfChannels: 1};

function fixture() {
  let clock = 0;
  const log = [], requests = [];
  const tick = ms => { clock += ms; };
  const context = {decodeAudioData: async () => { tick(40); return decoded; }};
  const fetcher = async (url, options) => {
    requests.push({url, options});
    tick(100);
    return {ok: true, headers: new Headers({'Content-Length': String(WAV_BYTES)}),
      arrayBuffer: async () => { tick(200); return new ArrayBuffer(WAV_BYTES); }};
  };
  return {context, fetcher, log, requests, tick, now: () => clock};
}

test('per-track and block timings separate HTTP, body and decode, with payload rate', async () => {
  const f = fixture(), controller = new AbortController();
  const buffers = await loadWavBlock(f.context, 0, 2, controller.signal, f.fetcher,
    {log: s => f.log.push(s), now: f.now});
  assert.deepEqual(buffers, [decoded, decoded]);
  assert.equal(f.requests.length, 2);
  assert.ok(f.requests.every(r => r.options.signal === controller.signal && r.options.cache === 'no-store'));
  assert.match(f.log[0], /Block 1 track 1\/2: headers=100.0 ms; body=200.0 ms; fetch=300.0 ms; decode=40.0 ms; total=340.0 ms; bytes=480044; payload=12.80 Mbit\/s/);
  assert.match(f.log[1], /Block 1 track 2\/2/);
  assert.match(f.log[2], /Block 1 summary: 2\/2 tracks; bytes=960088; fetch=600.0 ms; decode=80.0 ms; total=680.0 ms; payload=12.80 Mbit\/s/);
  controller.abort(); // listener is removed on successful completion
  assert.equal(f.log.length, 3);
});

test('abort reports a pending body immediately, even if the body promise has not settled', async () => {
  const f = fixture(), controller = new AbortController();
  let release, bodyStarted;
  const started = new Promise(resolve => { bodyStarted = resolve; });
  const pending = loadWavBlock(f.context, 5, 2, controller.signal, async () => ({
    ok: true, headers: new Headers(), arrayBuffer: () => {
      bodyStarted();
      return new Promise(resolve => { release = resolve; });
    }}), {log: s => f.log.push(s), now: f.now});
  await started;
  f.tick(4990);
  controller.abort();
  assert.match(f.log[0], /Block 6 aborted: track 1\/2 phase=body for 4990.0 ms; completed=0\/2/);
  release(new ArrayBuffer(WAV_BYTES));
  await assert.rejects(pending, {name: 'AbortError'});
  assert.equal(f.log.length, 1);
});

test('abort reports in-flight decode once even though decoding cannot be cancelled', async () => {
  const f = fixture(), controller = new AbortController();
  let release, decodeStarted;
  const started = new Promise(resolve => { decodeStarted = resolve; });
  f.context.decodeAudioData = () => {
    decodeStarted();
    return new Promise(resolve => { release = resolve; });
  };
  const pending = loadWavBlock(f.context, 4, 2, controller.signal, f.fetcher,
    {log: s => f.log.push(s), now: f.now});
  await started;
  f.tick(4700);
  controller.abort();
  assert.match(f.log[0], /Block 5 aborted: track 1\/2 phase=decode for 4700.0 ms; completed=0\/2/);
  release(decoded);
  await assert.rejects(pending, {name: 'AbortError'});
  assert.equal(f.requests.length, 1);
  assert.equal(f.log.length, 1);
});

test('diagnostics preserve format/HTTP failures and stop sequential loading', async () => {
  const f = fixture(), signal = new AbortController().signal;
  let requests = 0;
  await assert.rejects(loadWavBlock(f.context, 0, 2, signal, async () => {
    requests++; return new Response(null, {status: 404});
  }, {log: s => f.log.push(s), now: f.now}), /HTTP 404/);
  assert.equal(requests, 1);
  assert.match(f.log[0], /failed: track 1\/2 phase=headers-validation/);
  f.log.length = 0;
  f.context.decodeAudioData = async () => ({...decoded, numberOfChannels: 2});
  await assert.rejects(loadWavBlock(f.context, 0, 2, signal, f.fetcher,
    {log: s => f.log.push(s), now: f.now}), /Wrong decoded format/);
  assert.equal(f.requests.length, 1);
  assert.match(f.log[0], /failed: track 1\/2 phase=decoded-validation/);
});

test('zero measured fetch time is unavailable, a throwing log cannot break playback', async () => {
  const f = fixture(), signal = new AbortController().signal;
  const buffers = await loadWavBlock(f.context, 0, 1, signal, f.fetcher,
    {log: s => f.log.push(s), now: () => 0});
  assert.deepEqual(buffers, [decoded]);
  assert.match(f.log[0], /payload=n\/a/);
  assert.match(f.log[1], /payload=n\/a/);
  assert.deepEqual(await loadWavBlock(f.context, 0, 1, signal, f.fetcher,
    {log: () => { throw new Error('log failed'); }, now: f.now}), [decoded]);
});
