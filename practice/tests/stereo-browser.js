// SPDX-License-Identifier: Apache-2.0
import {TrackOutputRouter} from '../src/track-output-router.js';
import {effectiveGains} from '../src/engine.js';

/** Actual Web Audio rendering, no playback device, media fetch or private music.
 * Two short constant test streams across a scheduled boundary, inspect both
 * output planes. This tests the routing graph, not physical speaker isolation.
 */
async function render(routes, {muted=[false,false],solo=[false,false],direct=false,channels=2}={}) {
  const context=new OfflineAudioContext(channels,256,48000);
  const gains=[context.createGain(),context.createGain()];
  const router=direct?null:new TrackOutputRouter(context,gains);
  if(direct)gains.forEach(gain=>gain.connect(context.destination));
  else {
    if(router.stereo!==(channels===2))throw new Error('Unexpected output capability');
    routes.forEach((route,i)=>router.setRoute(i,route));
  }
  effectiveGains([.5,.5],muted,solo).forEach((value,i)=>gains[i].gain.setValueAtTime(value,0));
  const amplitude=[.25,.5];
  for(let i=0;i<2;i++) {
    for(let block=0;block<2;block++) {
      const buffer=context.createBuffer(1,128,48000);
      buffer.getChannelData(0).fill(amplitude[i]);
      const source=context.createBufferSource();
      source.buffer=buffer;source.connect(gains[i]);source.start(block*128/48000);
    }
  }
  const output=await context.startRendering();
  // Check a sample inside each of the two adjacent blocks.
  return [64,192].map(n=>Array.from({length:channels},(_,ch)=>output.getChannelData(ch)[n]));
}
export async function checkStereoOutput() {
  const check=(label,actual,expected)=>{
    if(actual.length!==2 || actual.some(row=>row.length!==expected.length ||
       row.some((v,i)=>!Number.isFinite(v)||Math.abs(v-expected[i])>1e-6)))
      throw new Error(label+' unexpected channel values: '+JSON.stringify(actual));
  };
  const centre=await render(['centre','centre']);
  check('centre',centre,[.75,.75]);
  check('previous direct graph',await render(['centre','centre'],{direct:true}),centre[0]);
  check('split',await render(['left','right']),[.25,.5]);
  check('reverse split',await render(['right','left']),[.5,.25]);
  check('left only',await render(['left','left']),[.75,0]);
  check('right only',await render(['right','right']),[0,.75]);
  check('mute',await render(['left','right'],{muted:[true,false]}),[0,.5]);
  check('solo',await render(['left','right'],{solo:[true,false]}),[.25,0]);
  check('mono fallback',await render(['centre','centre'],{channels:1}),[.75]);
  return {cases:9,centre:centre[0]};
}
