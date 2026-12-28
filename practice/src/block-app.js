import {BlockEngine} from './block-engine.js';
import {loadWavBlock} from './block-loader.js';
import {createM4aLoader} from './m4a-block-loader.js';
import {DiagnosticLog} from './diagnostics.js';
import {PRACTICE_VERSION_LABEL} from './version.js';
const $ = id => document.getElementById(id);
$('practice-version').textContent = PRACTICE_VERSION_LABEL;
const log = new DiagnosticLog(text => {
  const panel = $('log');
  panel.textContent = text;
  panel.scrollTop = panel.scrollHeight;
}, 400);
let context, engine;
$('clear').onclick = () => log.clear();
function refresh() {
  if (!engine) return;
  const s = engine.check();
  $('start').dataset.state = s.state;
  $('start').textContent = s.state === 'playing' ? 'Playing' : s.state === 'buffering' ? 'Buffering' : 'Play';
  const active = s.state === 'playing' || s.state === 'buffering';
  $('start').disabled = active || s.busy;
  $('stop').disabled = !active;
  $('duration').disabled = active || s.busy;
  $('format').disabled = active || s.busy;
  $('progress').max = s.duration;
  $('progress').value = s.elapsed;
  $('status').textContent = `${s.state} · context=${s.contextState} · ${s.elapsed.toFixed(1)}/${s.duration} s · ${s.completed} blocks complete · reserved PCM ${(s.reservedPcmBytes/1048576).toFixed(2)} MiB · peak reserved ${(s.peakPcmBytes/1048576).toFixed(2)} MiB · underruns ${s.underruns}${s.error ? ' · '+s.error : ''}`;
}
function buildControls() {
  $('tracks').replaceChildren();
  for (let i = 0; i < 16; i++) {
    const row = document.createElement('div'); row.className = 'track';
    const name = document.createElement('span'); name.textContent = `Track ${i+1}`;
    const level = document.createElement('input'); level.type='range';
    level.min='0'; level.max='1'; level.step='.01'; level.value='.5';
    level.setAttribute('aria-label', `Level track ${i+1}`);
    level.oninput = () => engine.setTrack(i,'level',Number(level.value));
    row.append(name,level);
    for (const [caption,property] of [['Mute','mute'],['Solo','solo']]) {
      const label=document.createElement('label'), box=document.createElement('input');
      box.type='checkbox'; box.onchange=()=>engine.setTrack(i,property,box.checked);
      label.append(box,caption); row.append(label);
    }
    $('tracks').append(row);
  }
}
$('start').onclick = async () => {
  try {
    if (engine?.snapshot().busy || ['playing','buffering'].includes(engine?.state)) return;
    const format = $('format').value;
    if (!['wav','m4a'].includes(format)) throw new Error('Invalid fixture format.');
    log.write(`${PRACTICE_VERSION_LABEL}; block playback requested; format=${format.toUpperCase()}.`);
    engine?.dispose();
    context ??= new AudioContext({sampleRate:48000});
    const diagnostics = {log:s=>log.write(s)};
    const loadBlock = format === 'm4a' ? createM4aLoader(context,16,fetch,diagnostics) :
      (index,signal)=>loadWavBlock(context,index,16,signal,fetch,diagnostics);
    engine = new BlockEngine(context,{totalBlocks:Number($('duration').value),
      loadBlock,
      log:s=>log.write(s)});
    buildControls();
    const pending = engine.start();
    refresh();
    await pending;
    refresh();
  } catch (e) {
    engine?.stop();
    log.write(String(e.message??e));
    $('status').textContent=String(e.message??e);
    $('start').disabled=false;
  }
};
$('stop').onclick = () => {engine?.stop(); log.write('Stop requested.'); refresh();};
setInterval(refresh,250);
window.addEventListener('pagehide',()=>{engine?.dispose(); context?.close().catch(()=>{});});
