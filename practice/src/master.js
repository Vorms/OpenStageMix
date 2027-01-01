// SPDX-License-Identifier: Apache-2.0
import {LEGACY_DB, fader, masterGain, setSmooth} from './mixer-law.js';

const installed = new WeakMap();
const db = value => value > 0 ? (20*Math.log10(value)).toFixed(1) : '-inf';

export function channelControl(slider, change) {
  const box=document.createElement('div');
  box.className='channel-level';
  const reset=document.createElement('button');
  reset.type='button';
  reset.title='Reset to unity';
  function update() {
    const value=Number(slider.value);
    const text=value===0?'Mute':db(fader(value))+' dB';
    slider.setAttribute('aria-valuetext',text);
    reset.textContent=text;
  }
  slider.oninput=()=>{update();change(Number(slider.value));};
  reset.onclick=()=>{slider.value='.5';slider.oninput();slider.onchange?.();};
  update();
  box.append(slider,reset);
  return box;
}

export function outputStatus(text, alert=false) {
  const badge=document.getElementById('guard-status');
  if (!badge) return;
  badge.textContent=text;
  badge.classList.toggle('warning',alert);
}

/** The master control is persistent across transport changes, never across songs. */
function controls(context, master, verified, channels) {
  const panel=document.getElementById('master-panel');
  if (!panel) return null;
  const slider=panel.querySelector('input');
  const value=panel.querySelector('output');
  const bars=panel.querySelectorAll('meter');
  const labels=panel.querySelectorAll('.reading');
  const reduction=panel.querySelector('.reduction');
  const reset=panel.querySelector('button');
  panel.querySelector('.origin').textContent=verified?'Verified - gain included':'Legacy - conservative start';
  slider.value=verified?'0':String(LEGACY_DB);
  slider.disabled=false;
  slider.oninput=()=>{
    const v=Number(slider.value);
    const level=v<=-60.1 ? -Infinity : v;
    value.textContent=level===-Infinity?'Mute':level.toFixed(1)+' dB';
    slider.setAttribute('aria-valuetext',value.textContent);
    setSmooth(master.gain,masterGain(level),context);
  };
  slider.oninput();
  bars[1].parentElement.hidden=channels===1;
  bars[0].parentElement.querySelector('b').textContent=channels===1?'Mono':'L';
  panel.hidden=false;
  const peaks=[0,0], until=[0,0], history=[];
  let latchTimer;
  function resetLatch() {
    clearTimeout(latchTimer);
    outputStatus('Protected');
  }
  reset.onclick=resetLatch;
  resetLatch();
  function clear() {
    for (let i=0;i<channels;i++) {
      bars[i].value=-60;
      labels[i].textContent='--';
      peaks[i]=until[i]=0;
    }
    history.length=0;
    reduction.textContent='Idle';
  }
  clear();
  return {clear,update(m) {
    if (m.intervened) {
      outputStatus('LIMIT - check Master',true);
      clearTimeout(latchTimer);
      latchTimer=setTimeout(resetLatch,3000);
    }
    if (context.state!=='running'||context.currentTime-m.time>.25) return clear();
    history.push(m);
    if(history.length>6)history.shift();
    const frames=history.reduce((sum,v)=>sum+v.frames,0);
    for(let i=0;i<channels;i++){
      const current=i?m.right:m.left;
      if (current>=peaks[i]||m.time>=until[i]) {
        peaks[i]=current;
        until[i]=m.time+1;
      }
      const rms=Math.sqrt(history.reduce((sum,v)=>sum+(i?v.sumR:v.sumL),0)/frames);
      bars[i].value=current?Math.max(-60,20*Math.log10(current)):-60;
      labels[i].textContent=db(peaks[i])+' / '+db(rms);
    }
    reduction.textContent='In '+db(m.demand)+' dBFS - GR '+Math.abs(Number(db(m.minimum))).toFixed(1)+' dB';
  },dispose(){
    clearTimeout(latchTimer);
    slider.disabled=true;
    slider.oninput=reset.onclick=null;
    panel.hidden=true;
    clear();
  }};
}

/** No direct path is constructed on registration error or processor failure. */
export async function createOutput(context, verified, onFault) {
  const channels=context.destination.channelCount;
  if (!window.isSecureContext || !context.audioWorklet || !window.AudioWorkletNode)
    throw new Error('Protected output unavailable. Use trusted HTTPS or localhost with AudioWorklet.');
  if (channels!==1 && channels!==2) throw new Error('Select a mono or stereo output.');
  if (!installed.has(context)) {
    installed.set(context,context.audioWorklet.addModule(new URL('./output-worklet.js',import.meta.url)));
  }
  await installed.get(context);
  const input=context.createGain();
  input.channelCount=channels;
  input.channelCountMode='explicit';
  input.channelInterpretation='speakers';
  setSmooth(input.gain,verified?1:masterGain(LEGACY_DB),context);
  const node=new AudioWorkletNode(context,'practice-output',{
    channelCount:channels,channelCountMode:'explicit',outputChannelCount:[channels]
  });
  let disposed=false, ready=false, ui, timer, resolve, reject;
  const handshake=new Promise((ok,fail)=>{resolve=ok;reject=fail;});
  function dispose(){
    if(disposed)return;
    disposed=true;
    clearTimeout(timer);
    context.removeEventListener?.('statechange',check);
    navigator.mediaDevices?.removeEventListener('devicechange',check);
    input.disconnect();
    node.disconnect();
    node.onprocessorerror=null;
    node.port.onmessage=null;
    node.port.postMessage('dispose');
    node.port.close();
    ui?.dispose();
  }
  function fail(){
    if(disposed)return;
    dispose();
    const error=new Error('Output protection failed. Reload and prepare again.');
    if(ready)onFault(error);
    else reject(error);
  }
  function check(){
    if(context.destination.channelCount!==channels)fail();
    else if(context.state!=='running')ui?.clear();
  }
  node.onprocessorerror=fail;
  node.port.onmessage=({data})=>{
    if(disposed)return;
    if(data==='fault'||context.destination.channelCount!==channels)return fail();
    if(data==='ready')resolve();
    else if(ready)ui?.update(data);
  };
  timer=setTimeout(fail,5000);
  try {
    await handshake;
    clearTimeout(timer);
    if(disposed||context.destination.channelCount!==channels)throw new Error('Output layout changed');
    ui=controls(context,input,verified,channels);
    input.connect(node);
    node.connect(context.destination);
    context.addEventListener('statechange',check);
    navigator.mediaDevices?.addEventListener('devicechange',check);
    ready=true;
    return {input,dispose};
  } catch(error) {
    dispose();
    throw error;
  }
}
