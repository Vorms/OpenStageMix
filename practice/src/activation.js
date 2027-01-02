// SPDX-License-Identifier: Apache-2.0
// This pin is provisioned out of band by the trusted operator in the page.
// Neither a URL parameter nor an unverified media file can select unity.
import {readBounded, sha256} from './track-manifest.js';

const hex = value => typeof value==='string' && /^[a-f0-9]{64}$/.test(value);
export function activationPin(text) {
  try {
    const pin=JSON.parse(text);
    if ([pin.bundle,pin.analysis,pin.wav,pin.m4a].every(hex)) return Object.freeze(pin);
  } catch { /* Ordinary pages have no pin. */ }
  return null;
}

export function revisionFetch(pin, fetcher) {
  return (path, options) => {
    if (!path.startsWith('./fixtures/')) throw new Error('Unexpected media path');
    return fetcher(path.replace('./fixtures/', './fixtures/'+pin.bundle+'/'),
      {...options, mode:'same-origin', redirect:'error'});
  };
}

export async function loadAnalysis(pin, fetcher, signal) {
  if (!pin) return null;
  try {
    const response=await fetcher('./fixtures/audio-analysis.json',{cache:'no-store',signal});
    if (!response.ok || response.redirected) return null;
    const bytes=await readBounded(response,512*1024);
    if (await sha256(bytes)!==pin.analysis || signal.aborted) return null;
    return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
  } catch { return null; }
}

function safeMeasurement(m) {
  return m?.silent===true
    ? m.sample_peak_dbfs===null && m.true_peak_dbtp===null && m.rms_dbfs===null
    : m?.silent===false && m.possible_clipping===false &&
      [m.sample_peak_dbfs,m.true_peak_dbtp,m.rms_dbfs].every(Number.isFinite) &&
      m.rms_dbfs<=m.sample_peak_dbfs && m.sample_peak_dbfs<=m.true_peak_dbtp &&
      m.true_peak_dbtp<=-3;
}

/** Boolean authorization only. Applied scalar never enters the audio graph. */
export function verifiedReference(pin, report, formats, manifests) {
  const compact=report?.schema_version===2;
  if (!pin || !formats.length || (!compact && report?.schema_version!==1) ||
      report.preprocessor_version!==(compact?'0.0.41':'0.0.35') || report.mode!=='common_gain' ||
      report.gain_applied!==true || report.verified!==true ||
      report.recommended_playback_gain_db!==0 || report.bundle_sha256!==pin.bundle ||
      report.target_dbtp!==-3 || report.sample_rate!==48000 || (!compact && report.total_slots!==16) ||
      !Number.isFinite(report.applied_common_gain_db) || report.applied_common_gain_db>12 ||
      !Number.isFinite(report.applied_scalar) || report.applied_scalar<=0 ||
      Math.abs(20*Math.log10(report.applied_scalar)-report.applied_common_gain_db)>1e-6 ||
      report.outputs?.comparison?.wav_pcm_exact!==true ||
      report.outputs.comparison.unused_slots_zero!==true ||
      report.outputs.comparison.excluded_aac_tail_per_block!==640) return false;
  const gains=report.reference_gains_db;
  if (!Array.isArray(gains) || gains.length<1 || gains.length>16 || !gains.every(v=>v===0)) return false;
  if (compact && (report.total_slots!==gains.length || !Array.isArray(report.track_ids) ||
      report.track_ids.length!==gains.length || new Set(report.track_ids).size!==gains.length ||
      !Array.isArray(report.roles) || report.roles.length!==gains.length ||
      !report.roles.every(r=>['music','guide','click','unknown'].includes(r)) ||
      !manifests.wav || manifests.wav.bundleKey!==manifests.m4a?.bundleKey)) return false;
  for (const fmt of ['wav','m4a']) {
    const o=report.outputs[fmt];
    if (!Array.isArray(o?.tracks) || o.tracks.length!==gains.length ||
        !o.tracks.every(safeMeasurement) || !safeMeasurement(o.reference) ||
        !Number.isFinite(o.max_true_peak_dbtp) || o.max_true_peak_dbtp > -3 ||
        Math.max(...[...o.tracks,o.reference].filter(m=>!m.silent)
          .map(m=>m.true_peak_dbtp))!==o.max_true_peak_dbtp) return false;
  }
  return (compact ? ['wav','m4a'] : formats).every(fmt=>{
    const m=manifests[fmt];
    return Number.isSafeInteger(report.source_frames) && m?.digest===pin[fmt] && m.schema===(compact?3:2) &&
      (!compact || (m.tracks.length===gains.length && m.tracks.every((t,i)=>t.id===report.track_ids[i]))) &&
      m.sourceSeconds===report.source_frames/48000 && m.playedSeconds===m.sourceSeconds &&
      m.blockCount*240000===report.grid_frames &&
      m.tracks.every((t,i)=>t.silent===(i>=gains.length));
  });
}
