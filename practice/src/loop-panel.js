// SPDX-License-Identifier: Apache-2.0
import {loopRange} from './block-engine.js';

/** Draft marks belong to this view. A alone selects a start. Only a valid pair can loop. */
export function mountLoopPanel(get, current, refresh, numericTest=false) {
  const panel=get('loop-panel');
  if (!panel) return null;
  const el=id=>get('loop-'+id);
  let song, message='';
  function reset() {
    el('a').value=el('b').value='';
    message='';
  }
  function render(s,locked,scoreAvailable,identity,paused=false) {
    if (identity!==song) {song=identity;reset();}
    const active=Boolean(s?.loop);
    const available=!locked && !s?.networkWaiting &&
      (s?.state==='playing' || (s?.state==='ready' && !s.busy));
    const editable=available && (!active || paused || s.state==='ready');
    get('loop-tools').hidden=panel.hidden=scoreAvailable || !(numericTest || identity?.schema===3);
    for (const key of ['a','b']) {
      el(key).disabled=!editable;
      el(key+'-here').disabled=!editable;
    }
    const toggle=el('toggle');
    toggle.disabled=!active && !available;
    toggle.setAttribute('aria-pressed',String(active));
    const label=active?'A/B \u2713':'A/B';
    if(toggle.textContent!==label)toggle.textContent=label;
    if (el('hint').textContent!==message) el('hint').textContent=message;
    el('hint').hidden=!message;
  }
  // Only score gestures use this path. Numeric controls remain for audio-only songs.
  function mark(seconds,paused) {
    const engine=current();
    const {duration,state}=engine.snapshot();
    if(!Number.isFinite(seconds) || seconds<0 || seconds>=duration)return;
    const [a,b]=marks();
    const same=value=>Math.abs(value-seconds)<0.000001;
    const start=same(a) ? null : !Number.isFinite(a) || seconds<a ? seconds : a;
    const end=start!==null && seconds>start && !same(b) ? seconds : null;
    try {
      const range=end===null ? null : loopRange(start,end,duration);
      const pending=['stopped','ended'].includes(state) ? null : engine.setLoop(range);
      message='';
      el('a').value=start===null ? '' : String(start);
      el('b').value=end===null ? '' : String(end);
      pending?.finally(refresh);
      if(paused && !range)engine.seek(start??0).finally(refresh);
    } catch(error) {message=error.message;}
    refresh();
  }
  function marks() {return [el('a').valueAsNumber,el('b').valueAsNumber];}
  function apply(turnOn) {
    message='';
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
    message='';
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
  }
  el('toggle').onclick=()=>apply(!current()?.loop);
  el('clear').onclick=()=>{reset();apply(false);};
  function startPosition(duration) {
    const a=el('a').valueAsNumber;
    return el('b').value==='' && a>=0 && a<duration ? a : 0;
  }
  function restore() {
    const [a,b]=marks();
    if(a>=current().snapshot().duration)reset();
    else if(Number.isFinite(b))apply(true);
  }
  return {render,marks,reset,startPosition,mark,restore};
}
