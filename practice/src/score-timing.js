// SPDX-License-Identifier: Apache-2.0
import {SCORE_MAP} from './score-map.js';

import {SCORE_ZOOM_LEVELS} from './score-mode.js';
export * from './score-mode.js';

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
