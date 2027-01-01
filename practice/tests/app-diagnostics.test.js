import test from 'node:test';
import assert from 'node:assert/strict';
import {PRACTICE_VERSION_LABEL} from '../src/version.js';

test('UI logs decoding, Play, audio-clock monitoring, Stop and rejected input', async () => {
  const ids = ['practice-version','diagnostic-log','start','stop','clear-log','files','demo','test8','test16','tracks','status'];
  const element = () => ({
    dataset: {}, children: [], events: {}, textContent: '',
    append(...children) {this.children.push(...children);},
    replaceChildren() {this.children = [];},
    addEventListener(name, listener) {this.events[name] = listener;},
    setAttribute() {}
  });
  const ui = Object.fromEntries(ids.map(id => [id, element()]));
  globalThis.document = {getElementById: id => ui[id], createElement: element};
  let resolveResume;
  globalThis.window={};
  window.isSecureContext=true;
  globalThis.AudioWorkletNode=window.AudioWorkletNode=class {
    constructor(){this.port={close(){},postMessage(){}};queueMicrotask(()=>this.port.onmessage?.({data:'ready'}))}
    connect(){} disconnect(){}
  };
  globalThis.AudioContext = class {
    constructor() {this.audioWorklet={addModule:async()=>{}};this.state = 'suspended'; this.currentTime = 0; this.sampleRate = 4; this.destination = {channelCount: 2};}
    addEventListener() {}
    decodeAudioData() {
      return Promise.resolve({length: 4, numberOfChannels: 1, sampleRate: 4, getChannelData: () => Float32Array.of(0, .5, 0, 0)});
    }
    createGain() {return {gain: {value: 0, setValueAtTime(v) {this.value = v;}}, connect() {}, disconnect() {}};}
    createBufferSource() {return {connect() {}, disconnect() {}, start() {}, stop() {}};}
    resume() {return new Promise(resolve => {resolveResume = () => {this.state = 'running'; resolve();};});}
  };
  try {
    await import('../src/app.js');
    assert.equal(ui['practice-version'].textContent, PRACTICE_VERSION_LABEL);
    assert.ok(ui['diagnostic-log'].textContent.includes(PRACTICE_VERSION_LABEL));
    ui.files.files = [new File(['sample'], 'track.wav')];
    await ui.files.events.change();
    assert.match(ui['diagnostic-log'].textContent, /Decoded track.wav.*peak=0.50000/);
    assert.equal(ui.start.disabled, false);
    ui['clear-log'].onclick();
    const pending = ui.start.onclick();
    assert.ok(ui['diagnostic-log'].textContent.includes(PRACTICE_VERSION_LABEL));
    assert.equal(ui.start.dataset.playback, 'waiting');
    resolveResume();
    await pending;
    assert.equal(ui.start.dataset.playback, 'active');
    assert.match(ui['diagnostic-log'].textContent, /Scheduled 1 sources/);
    assert.match(ui['diagnostic-log'].textContent, /\[engine\] Track 1: source connected to gain; start accepted/);
    ui.stop.onclick();
    assert.equal(ui.start.dataset.playback, 'idle');
    assert.match(ui['diagnostic-log'].textContent, /Stop requested; sources=0/);
    const cancelled = ui.start.onclick();
    ui.stop.onclick();
    resolveResume();
    await cancelled;
    assert.equal(ui.start.dataset.playback, 'idle');
    assert.equal(ui.start.disabled, false);
    ui.files.files = [];
    await ui.files.events.change();
    assert.equal(ui.start.disabled, true);
    assert.match(ui['diagnostic-log'].textContent, /Load error: Select 1–16 tracks/);
    ui['clear-log'].onclick();
    assert.equal(ui['diagnostic-log'].textContent, '');
  } finally {
    ui.stop.onclick?.();
    delete globalThis.window;delete globalThis.AudioWorkletNode;delete globalThis.document;
    delete globalThis.AudioContext;
  }
});
