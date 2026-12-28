import test from 'node:test';
import assert from 'node:assert/strict';
import {loadTrackManifest, validateTrackManifest, validatePlaybackManifest} from '../src/track-manifest.js';

function fixture(version=2){
  return {schema_version:version,sample_rate:48000,channels:1,block_seconds:5,
    block_count:37,duration_seconds:185,source_frames:8640001,played_source_frames:8640001,
    source_track_count:2,formats:{wav:{directory:'blocks'},m4a:{directory:'blocks-m4a'}},
    tracks:Array.from({length:16},(_,i)=>({number:i+1,silent:i>=2,
      name:['03-ÉléCTrique (L)','02_Unknown.name'][i]??`Silent ${i+1}`,
      ...(version===2 ? {source_filename:['03-ÉléCTrique (L).WAV','02_Unknown.name.m4a'][i]??null}: {})}))};
}

test('v2 retains original spelling, order and explicit silent slots; v1 never invents a filename',()=>{
  const a=validateTrackManifest(fixture(),'wav');
  assert.deepEqual(a[0],{number:1,name:'03-ÉléCTrique (L)',sourceFilename:'03-ÉléCTrique (L).WAV',silent:false});
  assert.equal(a[1].name,'02_Unknown.name');
  assert.equal(a[2].silent,true);
  assert.equal(a[2].sourceFilename,null);
  assert.equal(validateTrackManifest(fixture(1),'m4a')[0].sourceFilename,null);
});

test('invalid slot order, filename, version, format and source count are rejected',()=>{
  for (const mutate of [
    m=>m.tracks.reverse(), m=>m.tracks.pop(),m=>m.tracks[0].number=2,
    m=>m.tracks[0].source_filename='fake.wav',m=>m.tracks[2].source_filename='Silent 3.wav',
    m=>m.tracks[0].name='',m=>m.schema_version=99,m=>delete m.formats.wav,
    m=>m.source_track_count=3,m=>m.sample_rate=44100
  ]){
    const m=fixture(); mutate(m);
    assert.throws(()=>validateTrackManifest(m,'wav'),/Invalid|Silent/);
  }
});

test('format-specific same-origin metadata fetch; missing manifest returns numbered fallback',async()=>{
  const signal=new AbortController().signal;
  assert.equal(await loadTrackManifest('wav',async(path,opts)=>{
    assert.equal(path,'./fixtures/blocks/manifest.json');
    assert.equal(opts.cache,'no-store');assert.equal(opts.signal,signal);
    return new Response(null,{status:404});
  },signal),null);
  const tracks=await loadTrackManifest('m4a',async path=>{
    assert.equal(path,'./fixtures/blocks-m4a/manifest.json');
    return new Response(JSON.stringify(fixture()));
  });
  assert.equal(tracks.tracks[0].name,'03-ÉléCTrique (L)');
  await assert.rejects(loadTrackManifest('wav',async()=>new Response('bad'))); 
  await assert.rejects(loadTrackManifest('wav',async()=>new Response('x'.repeat(65537))),/too large/);
  await assert.rejects(loadTrackManifest('wav',async()=>new Response('',{status:500})),/HTTP 500/);
});

test('arbitrary prepared duration is validated; invalid grids cannot drive playback',()=>{
  assert.equal(validatePlaybackManifest(fixture(),'wav').blockCount,37);
  for (const mutate of [m=>m.block_count=121,m=>m.duration_seconds=180,
    m=>m.played_source_frames=1,m=>m.source_frames=0,m=>delete m.block_count]) {
    const m=fixture(); mutate(m);
    assert.throws(()=>validatePlaybackManifest(m,'wav'),/Invalid playback/);
  }
});
