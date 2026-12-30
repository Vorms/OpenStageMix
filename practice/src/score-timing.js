// SPDX-License-Identifier: Apache-2.0
import {SCORE_MAP} from './score-map.js';

export const SCORE_DEMO = 'old-100th';
export const SCORE_ZOOM_LEVELS = Object.freeze([50,75,90,100,125,150,200]);

/** Only a deliberately selected, isolated fixture directory can be followed. */
export function scoreDemoRequested(search='') {
  const values = new URLSearchParams(search).getAll('demo');
  return values.length === 1 && values[0] === SCORE_DEMO;
}

/** Restrict redirect to the existing audio paths; reports and score assets stay put. */
export function scoreDemoFetcher(fetcher) {
  return (path,options) => fetcher(
    typeof path === 'string' && /^\.\/fixtures\/blocks(?:-m4a)?\//.test(path)
      ? path.replace('./fixtures/','./fixtures/score-demo/') : path, options);
}

/** Fail closed on missing or unexpected demo manifest, never attach to private audio. */
export function matchesScoreDemo(manifest) {
  return Boolean(manifest && manifest.blockCount===10 &&
    manifest.sourceSeconds===SCORE_MAP.sourceFrames/SCORE_MAP.sampleRate &&
    manifest.playedSeconds===manifest.sourceSeconds &&
    manifest.tracks?.length===16 &&
    ['melody.wav','octave.wav','click.wav'].every((name,i)=>
      manifest.tracks[i]?.sourceFilename===name && !manifest.tracks[i]?.silent) &&
    manifest.tracks.slice(3).every(t=>t.silent));
}

/** Half-open frame intervals; the 2 seconds of end padding are intentionally unmarked. */
export function cueAt(seconds, map=SCORE_MAP) {
  if (!Number.isFinite(seconds) || seconds<0) return null;
  const frame=Math.floor(seconds*map.sampleRate+1e-6);
  if (frame>=map.sourceFrames) return null;
  let low=0, high=map.cues.length;
  while (low<high) {
    const mid=(low+high)>>1;
    if (map.cues[mid].end<=frame) low=mid+1;
    else high=mid;
  }
  const cue=map.cues[low];
  return cue && cue.start<=frame ? cue : null;
}

/** Exact hit test in normalized page coordinates; whitespace is not a seek. */
export function cueAtPoint(page,x,y,map=SCORE_MAP) {
  if(!Number.isInteger(page)||!Number.isFinite(x)||!Number.isFinite(y)||
     x<0||x>1||y<0||y>1)return null;
  return map.cues.find(cue=>{
    if(cue.page!==page)return false;
    const [left,top,width,height]=cue.rect;
    return x>=left&&x<left+width&&y>=top&&y<top+height;
  })??null;
}

const ACTIONS = ['open','close','page','automaticPage','zoom','retry','loaded','error','follow','seek'];
/** Bounded, allowlisted events and cumulative counts independent of text-log truncation. */
export class ScoreActivity {
  constructor(){this.reset();}
  reset(){this.events=[];this.counts=Object.fromEntries(ACTIONS.map(a=>[a,0]));this.dropped=0;}
  record(action, page, zoom, seconds) {
    if (!ACTIONS.includes(action) || ![1,2].includes(page) ||
        !SCORE_ZOOM_LEVELS.includes(zoom) || !Number.isFinite(seconds) || seconds<0 || seconds>600) return;
    this.counts[action]++;
    this.events.push({action,page,zoom,seconds:Math.round(seconds*1000)/1000});
    if(this.events.length>64){this.events.shift();this.dropped++;}
  }
  snapshot(){return {counts:{...this.counts},events:this.events.map(e=>({...e})),dropped:this.dropped};}
}
