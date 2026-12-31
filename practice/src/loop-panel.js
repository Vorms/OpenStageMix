// SPDX-License-Identifier: Apache-2.0
import {loopRange} from './block-engine.js';

/** View-local draft. Selecting a note consumes the tap without reporting a seek. */
export function mountLoopPanel(get, current, refresh) {
  const panel=get('loop-panel');
  if (!panel) return null;
  const el=id=>get('loop-'+id);
  let pick=null, song, message='';
  const input=key=>el(key).valueAsNumber;
  function reset() {
    el('a').value=el('b').value='';
    pick=null;
    message='';
  }
  function render(s,locked,scoreAvailable,identity) {
    if (identity!==song) {song=identity;reset();}
    const active=Boolean(s?.loop);
    const editable=!locked && !s?.networkWaiting && !active &&
      (s?.state==='playing' || (s?.state==='ready' && !s.busy));
    if (!editable || !panel.open || !scoreAvailable) pick=null;
    for (const key of ['a','b']) {
      el(key).disabled=!editable;
      el(key+'-here').disabled=!editable;
      el(key+'-note').hidden=!scoreAvailable;
      el(key+'-note').disabled=!editable;
      el(key+'-note').setAttribute('aria-pressed',String(key===pick));
    }
    el('toggle').disabled=!active && !editable;
    const label=active?'Disable':'Enable';
    if(el('toggle').textContent!==label) el('toggle').textContent=label;
    el('toggle').setAttribute('aria-pressed',String(active));
    if(Boolean(el('flag').textContent)!==active) el('flag').textContent=active?' On':'';
    const hint=pick?'Tap a note for '+pick.toUpperCase():message;
    if (el('hint').textContent!==hint) el('hint').textContent=hint;
  }
  function assign(key,seconds) {
    el(key).value=String(Number(seconds.toFixed(6)));
    pick=null;message='';refresh();
  }
  for (const key of ['a','b']) {
    el(key).oninput=()=>{pick=null;message='';};
    el(key+'-here').onclick=()=>assign(key,current().snapshot().elapsed);
    el(key+'-note').onclick=()=>{pick=pick===key?null:key;message='';refresh();};
  }
  panel.ontoggle=()=>{if(!panel.open)pick=null;refresh();};
  function command(clear) {
    pick=null;message='';
    const engine=current();
    try {
      if (clear) reset();
      if (engine) {
        const range=clear || engine.loop ? null :
          loopRange(input('a'),input('b'),engine.snapshot().duration);
        engine.setLoop(range).finally(refresh);
      }
    } catch (error) {message=error.message;}
    refresh();
  }
  el('toggle').onclick=()=>command(false);
  el('clear').onclick=()=>command(true);
  return {render,selecting:()=>Boolean(pick&&panel.open),
    mark(seconds){if(pick)assign(pick,seconds);}};
}
