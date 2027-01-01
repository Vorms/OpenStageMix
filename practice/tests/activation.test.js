import test from 'node:test';
import assert from 'node:assert/strict';
import {activationPin, loadAnalysis, revisionFetch, verifiedReference} from '../src/activation.js';
import {sha256,loadTrackManifest} from '../src/track-manifest.js';

const bundle='a'.repeat(64);
const good={silent:false,possible_clipping:false,true_peak_dbtp:-4,sample_peak_dbfs:-5,rms_dbfs:-20};
const output={tracks:[good],reference:good,max_true_peak_dbtp:-4};
const report={schema_version:1,preprocessor_version:'0.0.35',mode:'common_gain',gain_applied:true,
  verified:true,recommended_playback_gain_db:0,bundle_sha256:bundle,target_dbtp:-3,sample_rate:48000,
  total_slots:16,applied_common_gain_db:6,applied_scalar:10**.3,reference_gains_db:[0],
  outputs:{wav:output,m4a:output,comparison:{wav_pcm_exact:true,unused_slots_zero:true,
    excluded_aac_tail_per_block:640}},source_frames:480000,grid_frames:480000};
const manifest={schema_version:2,sample_rate:48000,channels:1,block_seconds:5,block_count:2,
  duration_seconds:10,source_frames:480000,played_source_frames:480000,source_track_count:1,
  formats:{wav:{directory:'blocks'},m4a:{directory:'blocks-m4a'}},
  tracks:Array.from({length:16},(_,i)=>({number:i+1,name:i?'Unused':'Tone',silent:i!==0,
    source_filename:i?null:'Tone.wav'}))};
const digest=async obj=>sha256(new TextEncoder().encode(JSON.stringify(obj)));
const pin=activationPin(JSON.stringify({bundle,analysis:await digest(report),
  wav:await digest(manifest),m4a:await digest(manifest)}));
const paths=[];
const fetcher=revisionFetch(pin,async (path,opts)=>{
  assert.equal(opts.redirect,'error');
  paths.push(path);
  return new Response(JSON.stringify(path.endsWith('analysis.json')?report:manifest));
});
const signal=new AbortController().signal;
const wav=await loadTrackManifest('wav',fetcher,signal,pin);
const m4a=await loadTrackManifest('m4a',fetcher,signal,pin);
const valid=(info,media={wav,m4a})=>verifiedReference(pin,info,['wav','m4a'],media);

test('trusted immutable revision and both raw manifest hashes required before codec fallback',async()=>{
  assert.equal(activationPin('{}'),null);
  assert.equal(activationPin('invalid'),null);
  assert.equal(valid(await loadAnalysis(pin,fetcher,signal)),true);
  assert.ok(paths.every(p=>p.startsWith('./fixtures/'+bundle+'/')));
  assert.equal(valid(report,{wav,m4a:{...m4a,digest:'b'.repeat(64)}}),false);
  assert.equal(valid(report,{wav}),false);
  assert.equal(valid({...report,applied_common_gain_db:-6,applied_scalar:10**(-.3)}),true);
  for(const change of [{verified:false},{gain_applied:false},{applied_scalar:2},{source_frames:1},
    {target_dbtp:0},{recommended_playback_gain_db:1},{reference_gains_db:[1]},
    {bundle_sha256:'f'.repeat(64)},{grid_frames:240000},{outputs:null},{mode:'analysis_only'}])
    assert.equal(valid({...report,...change}),false);
});
test('invalid, stale and oversized metadata fail closed',async()=>{
  for(const body of ['{}','bad','x'.repeat(524289)])
    assert.equal(await loadAnalysis(pin,async()=>new Response(body),signal),null);
  assert.equal(await loadAnalysis(pin,fetcher,AbortSignal.abort()),null);
  assert.equal(valid(null),false);
  assert.equal(valid({...report,outputs:{...report.outputs,m4a:{...output,max_true_peak_dbtp:-1}}}),false);
});
