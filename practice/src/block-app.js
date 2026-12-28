import {BlockEngine} from './block-engine.js';
import {loadWavBlock} from './block-loader.js';
import {createM4aLoader} from './m4a-block-loader.js';
import {DiagnosticLog} from './diagnostics.js';
import {BlockAudioDiagnostics, contextDetails} from './block-diagnostics.js';
import {ReportLog, sendReport} from './report-log.js';
import {PRACTICE_VERSION_LABEL} from './version.js';
const $ = id => document.getElementById(id);
$('practice-version').textContent = PRACTICE_VERSION_LABEL;
const archive = new ReportLog();
const panelLog = new DiagnosticLog(text => {
  const panel = $('log');
  panel.textContent = text;
  panel.scrollTop = panel.scrollHeight;
}, 400);
let context, engine, audioDiagnostics, runInfo, sending = false;
const log = {write(message) {
  panelLog.write(message);
  archive.append(panelLog.lines.at(-1));
}};
$('clear').onclick = () => panelLog.clear();
$('send-log').onclick = async () => {
  if (!runInfo || sending || engine?.snapshot().busy ||
      ['playing', 'buffering'].includes(engine?.state)) return;
  sending = true;
  refresh();
  $('report-status').textContent = 'Sending report to the local server…';
  try {
    const id = await sendReport({...runInfo, ...archive.snapshot(),
      sentAt: new Date().toISOString(), finalContext: context ? contextDetails(context) : null,
      finalState: engine?.snapshot() ?? null});
    $('report-status').textContent = `Saved on server: ${id}.json`;
  } catch (error) {
    $('report-status').textContent = `Not saved: ${error.message ?? error}. Report retained; retry.`;
  } finally {
    sending = false;
    refresh();
  }
};
function refresh() {
  const s = engine?.check();
  const active = Boolean(s && ['playing','buffering'].includes(s.state));
  $('send-log').disabled = !runInfo || active || Boolean(s?.busy) || sending;
  $('start').disabled = active || Boolean(s?.busy) || sending;
  if (!s) return;
  $('start').dataset.state = s.state;
  $('start').textContent = s.state === 'playing' ? 'Playing' : s.state === 'buffering' ? 'Buffering' : 'Play';
  $('audio-diagnostics').disabled = active || s.busy || sending;
  $('stop').disabled = !active;
  $('duration').disabled = active || s.busy;
  $('format').disabled = active || s.busy;
  $('progress').max = s.duration;
  $('progress').value = s.elapsed;
  if (s.state === 'playing') audioDiagnostics?.poll();
  else if (!active) audioDiagnostics?.dispose();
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
    level.onchange = () => controlChanged(i, 'level', Number(level.value));
    row.append(name,level);
    for (const [caption,property] of [['Mute','mute'],['Solo','solo']]) {
      const label=document.createElement('label'), box=document.createElement('input');
      box.type='checkbox'; box.onchange=()=>{engine.setTrack(i,property,box.checked); controlChanged(i,property,box.checked);};
      label.append(box,caption); row.append(label);
    }
    $('tracks').append(row);
  }
}
function controlChanged(i, property, value) {
  log.write(`Control: track ${i+1} ${property}=${value}; clock=${context.currentTime.toFixed(3)} s.`);
  audioDiagnostics?.gains(`track ${i+1} ${property}`);
}
$('start').onclick = async () => {
  try {
    if (sending || engine?.snapshot().busy || ['playing','buffering'].includes(engine?.state)) return;
    const format = $('format').value;
    if (!['wav','m4a'].includes(format)) throw new Error('Invalid fixture format.');
    audioDiagnostics?.dispose();
    audioDiagnostics = undefined;
    engine?.dispose();
    engine = undefined;
    $('tracks').replaceChildren();
    archive.reset();
    panelLog.clear();
    $('report-status').textContent = '';
    runInfo = {startedAt: new Date().toISOString(), format,
      durationSeconds: Number($('duration').value) * 5,
      userAgent: navigator.userAgent, platform: navigator.platform,
      audioDiagnostics: $('audio-diagnostics').checked};
    log.write(`${PRACTICE_VERSION_LABEL}; block playback requested; format=${format.toUpperCase()}.`);
    if (!context) {
      context = new AudioContext({sampleRate:48000});
      context.addEventListener('statechange', () => {
        log.write('AudioContext state change: ' + JSON.stringify(contextDetails(context)));
      });
    }
    log.write('AudioContext: ' + JSON.stringify(contextDetails(context)));
    const diagnostics = {log:s=>log.write(s)};
    const loadBlock = format === 'm4a' ? createM4aLoader(context,16,fetch,diagnostics) :
      (index,signal)=>loadWavBlock(context,index,16,signal,fetch,diagnostics);
    engine = new BlockEngine(context,{totalBlocks:Number($('duration').value),
      loadBlock: async (index, signal) => {
        const buffers = await loadBlock(index, signal);
        signal.throwIfAborted();
        return audioDiagnostics?.decoded(index, buffers) ?? buffers;
      },
      log:s=>log.write(s)});
    if (runInfo.audioDiagnostics) audioDiagnostics = new BlockAudioDiagnostics(engine, s=>log.write(s));
    buildControls();
    const pending = engine.start();
    refresh();
    await pending;
    refresh();
  } catch (e) {
    engine?.stop();
    log.write(String(e.message??e));
    $('status').textContent=String(e.message??e);
    refresh();
  }
};
$('stop').onclick = () => {engine?.stop(); log.write('Stop requested.'); refresh();};
setInterval(refresh,250);
window.addEventListener('pagehide',()=>{audioDiagnostics?.dispose(); engine?.dispose(); context?.close().catch(()=>{});});
