// SPDX-License-Identifier: Apache-2.0
import {loopRange} from './block-engine.js';

/** Draft marks belong to this view. A alone selects a start. Only a valid pair can loop. */
export function mountLoopPanel(get, current, refresh) {
  const panel=get('loop-panel');
  if (!panel) return null;
  const el=id=>get('loop-'+id);
  let pick=null, song, message='';
  function reset() {
    el('a').value=el('b').value='';
    pick=null;
    message='';
  }
  function render(s,locked,scoreAvailable,identity,paused=false) {
    if (identity!==song) {song=identity;reset();}
    const active=Boolean(s?.loop);
    const available=!locked && !s?.networkWaiting &&
      (s?.state==='playing' || (s?.state==='ready' && !s.busy));
    const editable=available && (!active || paused || s.state==='ready');
    if (!editable || !scoreAvailable) pick=null;
    for (const key of ['a','b']) {
      el(key).disabled=!editable;
      el(key+'-here').disabled=!editable;
      const note=el(key+'-note');
      note.hidden=!scoreAvailable;
      note.disabled=!editable;
      note.setAttribute('aria-pressed',String(key===pick));
    }
    const toggle=el('toggle');
    toggle.disabled=!active && !available;
    toggle.setAttribute('aria-pressed',String(active));
    const label=active?'A/B \u2713':'A/B';
    if(toggle.textContent!==label)toggle.textContent=label;
    const hint=pick?'Tap a note for '+pick.toUpperCase():message;
    if (el('hint').textContent!==hint) el('hint').textContent=hint;
    el('hint').hidden=!hint;
    el('hint').className=pick?'picking':'';
  }
  function apply(turnOn) {
    pick=null;message='';
    const engine=current();
    if(engine) {
      try {
        const range=turnOn ? loopRange(el('a').valueAsNumber,el('b').valueAsNumber,
          engine.snapshot().duration) : null;
        engine.setLoop(range).finally(refresh);
      } catch(error) {
        message=error.message;
        // An invalid edit must never leave the green indicator on an old range.
        if(engine.loop)engine.setLoop(null).finally(refresh);
      }
    }
    refresh();
  }
  function commit(key) {
    pick=null;message='';
    if(key==='b' || current()?.loop)apply(true);
    else refresh();
  }
  function assign(key,seconds) {
    el(key).value=String(Number(seconds.toFixed(6)));
    commit(key);
  }
  for(const key of ['a','b']) {
    el(key).onchange=()=>commit(key);
    el(key+'-here').onclick=()=>assign(key,current().snapshot().elapsed);
    el(key+'-note').onclick=()=>{
      panel.open=false;
      pick=pick===key?null:key;
      message='';
      refresh();
    };
  }
  panel.ontoggle=()=>{if(panel.open){pick=null;refresh();}};
  el('toggle').onclick=()=>apply(!current()?.loop);
  el('clear').onclick=()=>{reset();apply(false);};
  function startPosition(duration) {
    const a=el('a').valueAsNumber;
    return el('b').value==='' && a>=0 && a<duration ? a : 0;
  }
  return {render,startPosition,marks:()=>[el('a').valueAsNumber,el('b').valueAsNumber],selecting:()=>Boolean(pick),
    mark(seconds){if(pick)assign(pick,seconds);}};
}
