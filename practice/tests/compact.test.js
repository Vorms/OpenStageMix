import test from 'node:test';
import assert from 'node:assert/strict';
import {validateTrackManifest} from '../src/track-manifest.js';
import {loadWavBlock} from '../src/block-loader.js';

function manifest(n) {
  return {schema_version:3,channels:1,sample_rate:48000,block_seconds:5,
    formats:{wav:{directory:'blocks'},m4a:{directory:'blocks-m4a'}},source_track_count:n,
    tracks:Array.from({length:n},(_,i)=>({number:i+1,silent:false,name:'tone',
      source_filename:'tone.wav',id:'aaaaaaaa-bbbb-cccc-dddd-'+String(i).padStart(12,'0')}))};
}
test('compact counts, order, IDs and formats are mandatory',()=>{
  for (const n of [0,17]) assert.throws(()=>validateTrackManifest(manifest(n),'wav'));
  for (const change of [m=>m.tracks.reverse(),m=>m.tracks[0].id=m.tracks[1].id,
    m=>m.tracks[0].silent=true,m=>m.source_track_count=2,m=>delete m.formats.m4a]) {
    const m=manifest(3);
    change(m);
    assert.throws(()=>validateTrackManifest(m,'wav'));
  }
});
test('one WAV GET and decode per actual track per block', async ()=>{
  for (const n of [1,3,16]) {
    const tracks=validateTrackManifest(manifest(n),'wav');
    let decoded=0, fetched=0;
    const context={decodeAudioData:async()=>{decoded++;return {length:240000,sampleRate:48000,numberOfChannels:1};}};
    const buffers=await loadWavBlock(context,0,tracks.length,new AbortController().signal,
      async()=>{fetched++;return new Response(new Uint8Array(480044));});
    assert.deepEqual([buffers.length,fetched,decoded],[n,n,n]);
  }
});