// SPDX-License-Identifier: Apache-2.0
// Keep the isolated demo identity check independent of the notation payload.
// The score timing tests check this duration against the generated cue map.
const DEMO_SECONDS = 48;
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
    manifest.sourceSeconds===DEMO_SECONDS &&
    manifest.playedSeconds===manifest.sourceSeconds &&
    manifest.tracks?.length===16 &&
    ['melody.wav','octave.wav','click.wav'].every((name,i)=>
      manifest.tracks[i]?.sourceFilename===name && !manifest.tracks[i]?.silent) &&
    manifest.tracks.slice(3).every(t=>t.silent));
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
