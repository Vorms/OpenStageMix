import {BlockEngine} from './block-engine.js';
import {loadWavBlock} from './block-loader.js';
import {createM4aLoader} from './m4a-block-loader.js';
import {DiagnosticLog} from './diagnostics.js';
import {BlockAudioDiagnostics, contextDetails} from './block-diagnostics.js';
import {ReportLog, sendReport} from './report-log.js';
import {loadTrackManifest} from './track-manifest.js';
import {PauseTransport} from './pause-transport.js';
import {PRACTICE_VERSION_LABEL} from './version.js';
const $ = id => document.getElementById(id);
$('practice-version').textContent = PRACTICE_VERSION_LABEL;
const archive = new ReportLog();
const panelLog = new DiagnosticLog(text => {
  if (!$('diagnostics').open) return;
  const panel = $('log');
  panel.textContent = text;
  panel.scrollTop = panel.scrollHeight;
}, 400);
let context, engine, transport, audioDiagnostics, runInfo, sending = false;
let playbackManifest = null, trackNames = null, namesFormat, namesPending = false, namesRequest;
const log = {write(message) {
  panelLog.write(message);
  archive.append(panelLog.lines.at(-1));
}};
$('diagnostics').ontoggle = () => { if ($('diagnostics').open) panelLog.render(panelLog.lines.join('\n')); };
$('clear').onclick = () => panelLog.clear();
$('send-log').onclick = async () => {
  if (!runInfo || sending || transport?.pending || engine?.snapshot().busy ||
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
  const busy = Boolean(s?.busy || transport?.pending);
  $('send-log').disabled = !runInfo || active || busy || sending;
  $('start').disabled = active || busy || sending || namesPending;
  if (!s) return;
  const state = s.state === 'playing' && transport?.paused ? 'paused' : s.state;
  $('start').dataset.state = state;
  $('pause').disabled = s.state !== 'playing' || Boolean(transport?.pending);
  $('pause').textContent = transport?.paused && active ? 'Resume' : 'Pause';
  $('start').textContent = state === 'paused' ? 'Paused' : state === 'playing' ? 'Playing' : state === 'buffering' ? 'Buffering' : 'Play';
  $('audio-diagnostics').disabled = active || busy || sending;
  $('stop').disabled = !active;
  $('duration').disabled = active || busy;
  $('format').disabled = active || busy;
  $('progress').max = s.duration;
  $('progress').value = s.elapsed;
  if (state === 'playing' && !transport?.pending) audioDiagnostics?.poll();
  else if (!active) audioDiagnostics?.dispose();
  $('status').textContent = `${state} · ${s.elapsed.toFixed(1)} / ${s.duration} s${s.error ? ' · '+s.error : ''}`;
  $('diagnostic-status').textContent = `${state} · context=${s.contextState} · ${s.elapsed.toFixed(1)}/${s.duration} s · ${s.completed} blocks complete · reserved PCM ${(s.reservedPcmBytes/1048576).toFixed(2)} MiB · peak reserved ${(s.peakPcmBytes/1048576).toFixed(2)} MiB · underruns ${s.underruns}${s.error ? ' · '+s.error : ''}`;
}
/** Prefetch metadata before Play; no HTTP metadata work during audio runs. */
async function refreshTrackNames() {
  if (engine?.snapshot().busy || ['playing','buffering'].includes(engine?.state)) return;
  namesRequest?.abort();
  $('tracks').replaceChildren();
  const request = new AbortController();
  namesRequest = request;
  const format = $('format').value;
  playbackManifest = null;
  trackNames = null;
  setDurationOptions();
  namesFormat = format;
  namesPending = true;
  $('metadata-status').textContent = 'Loading track names…';
  refresh();
  const timer = setTimeout(()=>request.abort(), 3000);
  try {
    const manifest = await loadTrackManifest(format, fetch, request.signal);
    if (namesRequest !== request) return;
    playbackManifest = manifest;
    const names = trackNames = manifest?.tracks ?? null;
    setDurationOptions();
    $('metadata-status').textContent = names ?
      `Source track names loaded (${names.filter(t=>!t.silent).length} source tracks).` :
      'No track manifest: numbered controls.';
  } catch {
    if (namesRequest !== request) return;
    $('metadata-status').textContent = 'Track manifest unavailable or invalid: numbered controls.';
  } finally {
    clearTimeout(timer);
    if (namesRequest === request) {
      namesPending = false;
      refresh();
    }
  }
}
$('format').onchange = refreshTrackNames;
function setDurationOptions() {
  const full = $('duration-full');
  full.disabled = !playbackManifest;
  full.textContent = playbackManifest ?
    `${playbackManifest.playedSeconds < playbackManifest.sourceSeconds ? 'Prepared excerpt' : 'Full song'} (${playbackManifest.playedSeconds.toFixed(1)} s audio; ${playbackManifest.blockCount*5} s playback)` :
    'Full song (manifest required)';
  for (const n of [6,60,120])
    $('duration-'+n).disabled = Boolean(playbackManifest && n > playbackManifest.blockCount);
  $('duration').value = playbackManifest ? 'full' : '6';
}

function buildControls() {
  $('tracks').replaceChildren();
  for (let i = 0; i < 16; i++) {
    const row = document.createElement('div'); row.className = 'track';
    const track = namesFormat === $('format').value ? trackNames?.[i] : null;
    const name = document.createElement('span');
    name.textContent = track ? (track.silent ? `Track ${i+1} (silent slot)` : `${i+1} — ${track.name}`) : `Track ${i+1}`;
    if (track?.sourceFilename) name.title = track.sourceFilename;
    const level = document.createElement('input'); level.type='range';
    level.min='0'; level.max='1'; level.step='.01'; level.value='.5';
    level.setAttribute('aria-label', `Level: ${name.textContent}`);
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
    if (namesPending || sending || transport?.pending || engine?.snapshot().busy || ['playing','buffering'].includes(engine?.state)) return;
    const format = $('format').value;
    if (!['wav','m4a'].includes(format)) throw new Error('Invalid fixture format.');
    const totalBlocks = $('duration').value === 'full' ? playbackManifest?.blockCount : Number($('duration').value);
    if (!Number.isInteger(totalBlocks) || totalBlocks < 2 || totalBlocks > 120 ||
        (playbackManifest && totalBlocks > playbackManifest.blockCount)) throw new Error('Invalid prepared duration.');
    audioDiagnostics?.dispose();
    audioDiagnostics = undefined;
    engine?.dispose();
    engine = undefined;
    $('tracks').replaceChildren();
    archive.reset();
    panelLog.clear();
    $('report-status').textContent = '';
    runInfo = {startedAt: new Date().toISOString(), format,
      durationSeconds: totalBlocks * 5,
      userAgent: navigator.userAgent, platform: navigator.platform,
      audioDiagnostics: $('audio-diagnostics').checked};
    log.write(`${PRACTICE_VERSION_LABEL}; block playback requested; format=${format.toUpperCase()}.`);
    if (!context) {
      context = new AudioContext({sampleRate:48000});
      context.addEventListener('statechange', () => {
        log.write('AudioContext state change: ' + JSON.stringify(contextDetails(context)));
      });
    }
    log.write(`Track labels: ${namesFormat === format && trackNames ? 'manifest loaded' : 'numbered fallback'}.`);
    log.write('AudioContext: ' + JSON.stringify(contextDetails(context)));
    const diagnostics = {log:s=>log.write(s)};
    const loadBlock = format === 'm4a' ? createM4aLoader(context,16,fetch,diagnostics) :
      (index,signal)=>loadWavBlock(context,index,16,signal,fetch,diagnostics);
    transport = new PauseTransport(context, message=>log.write(message));
    engine = new BlockEngine(context,{totalBlocks,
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
$('pause').onclick = async () => {
  if (engine?.state !== 'playing' || transport?.pending) return;
  const pending = transport.toggle();
  refresh();
  try { await pending; }
  catch (e) { log.write('Pause/resume failed: '+String(e.message??e)); $('report-status').textContent = 'Pause/resume failed: '+String(e.message??e); }
  finally { refresh(); }
};
$('stop').onclick = () => {engine?.stop(); log.write('Stop requested.'); refresh();};
setInterval(refresh,250);
void refreshTrackNames();
window.addEventListener('pagehide',()=>{namesRequest?.abort(); audioDiagnostics?.dispose(); engine?.dispose(); context?.close().catch(()=>{});});
