import test from 'node:test';
import assert from 'node:assert/strict';
import {DiagnosticLog, PlaybackMonitor, firstSecondLevels} from '../src/diagnostics.js';

test('log is timestamped, bounded and clearable', () => {
  let text;
  const log = new DiagnosticLog(value => text = value, 2, () => new Date('2026-12-27T12:00:00Z'));
  for (const value of ['one', 'two', 'three']) log.write(value);
  assert.equal(text, '[12:00:00.000 UTC] two\n[12:00:00.000 UTC] three');
  log.clear();
  assert.equal(text, '');
});

test('signal diagnostic examines only the first second across channels', () => {
  const channels = [Float32Array.of(0, 0.5, 1), Float32Array.of(0, -0.5, 1)];
  const buffer = {length: 3, sampleRate: 2, numberOfChannels: 2, getChannelData: i => channels[i]};
  const result = firstSecondLevels(buffer);
  assert.equal(result.peak, 0.5);
  assert.ok(Math.abs(result.rms - Math.sqrt(0.125)) < 1e-9);
});

test('monitor detects running, suspension, resumed playback and natural end', () => {
  const messages = [], states = [];
  let poll, cleared = 0;
  const timers = {setInterval(fn, ms) {assert.equal(ms, 500); poll = fn; return 7;},
    clearInterval(id) {assert.equal(id, 7); cleared++;}};
  const monitor = new PlaybackMonitor(m => messages.push(m), s => states.push(s), timers);
  const snapshot = {contextState: 'running', currentTime: 1, when: 1.1, sources: 8, duration: 60};
  monitor.start(() => snapshot);
  assert.equal(states.at(-1), 'active');
  snapshot.contextState = 'suspended'; poll();
  assert.equal(states.at(-1), 'waiting');
  snapshot.contextState = 'running'; snapshot.currentTime = 2; poll();
  assert.equal(states.at(-1), 'active');
  snapshot.sources = 0; snapshot.currentTime = 61.1; poll();
  assert.equal(states.at(-1), 'idle');
  assert.equal(cleared, 1);
  assert.match(messages.at(-1), /sources ended.*elapsed=60.00\/60.00 s; sources=0/);
});

test('monitor stop cancels polling and leaves idle state', () => {
  const states = [];
  let cleared = false;
  const monitor = new PlaybackMonitor(() => {}, s => states.push(s), {
    setInterval() {return 1;}, clearInterval() {cleared = true;}
  });
  monitor.start(() => ({contextState: 'running', currentTime: 0, when: 0.1, duration: 1, sources: 1}));
  monitor.stop();
  assert.equal(states.at(-1), 'idle');
  assert.equal(cleared, true);
  monitor.poll();
  assert.equal(states.at(-1), 'idle');
});
