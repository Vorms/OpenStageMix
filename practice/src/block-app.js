import {mountRehearsal} from './rehearsal-panel.js';
import {ConnectivityTrace} from './server-availability.js';
import {mountLoopPanel} from './loop-panel.js';
import {BlockEngine} from './block-engine.js';
import {loadWavBlock} from './block-loader.js';
import {createM4aLoader} from './m4a-block-loader.js';
import {DiagnosticLog} from './diagnostics.js';
import {BlockAudioDiagnostics, contextDetails} from './block-diagnostics.js';
import {ReportLog, sendReport} from './report-log.js';
import {activationPin, revisionFetch, loadAnalysis, verifiedReference} from './activation.js';
import {loadTrackManifest} from './track-manifest.js';
import {AutomaticBlockLoader, availableFormats} from './automatic-block-loader.js';
import {ReportQueue, getClientId, randomId} from './report-queue.js';
import {PauseTransport} from './pause-transport.js';
import {parseTestConfig} from './test-config.js';
import {restoreMix} from './preferences.js';
import {createOutput,channelControl,outputStatus} from './master.js';
import {PracticeTabs} from './practice-tabs.js';
import {scoreDemoRequested,scoreDemoFetcher,matchesScoreDemo,ScoreActivity} from './score-mode.js';
import {PRACTICE_VERSION_LABEL} from './version.js';
const $ = id => document.getElementById(id);
$('practice-version').textContent = PRACTICE_VERSION_LABEL;
const testConfig = parseTestConfig(window.location?.search??'');
const debug = testConfig.debug;
const demo = scoreDemoRequested(window.location?.search??'');
const groupMode=new URLSearchParams(window.location.search).get('group')==='1' &&
  window.location.hostname==='127.0.0.1' && !demo && Boolean(testConfig.format);
let groupSong;
async function groupFetch(...args) {
  const response=await fetch(...args);
  if(response.ok) {
    const digest=response.headers.get('X-Group-Song');
    if(!/^[a-f0-9]{64}$/.test(digest) || (groupSong && groupSong!==digest))
      throw new Error('Unexpected group song');
    groupSong=digest;
  }
  return response;
}
const pin = !groupMode && !demo && window.isSecureContext
  ? activationPin(document.querySelector?.('meta[name="practice-activation"]')?.content) : null;
let preparedUnity = false;
const audioFetch = pin ? revisionFetch(pin,fetch) : groupMode ? groupFetch :
  demo ? scoreDemoFetcher((...args)=>fetch(...args)) : (...args)=>fetch(...args);
const scoreActivity = new ScoreActivity();
$('diagnostics').hidden = !debug;
const archive = new ReportLog();
const panelLog = new DiagnosticLog(text => {
  if (!debug || !$('diagnostics').open) return;
  const panel = $('log');
  panel.textContent = text;
  panel.scrollTop = panel.scrollHeight;
}, 400);
let context, engine, transport, audioDiagnostics, runInfo, connectivity;
let storage;
try { storage = window.localStorage; } catch { /* session-only fallback */ }
const queue = new ReportQueue({storage});
const clientId = getClientId(storage);
const forcedFormat = testConfig.format;
let startupTrack = null, scrubbing = false;
const checkpointMillis = 120000;
let lastReportAt = 0, finalQueued = false, formats = [], autoPrepareRequested = false, prepareAfterStop = false;
$('duration-label').hidden = !forcedFormat;
let playbackManifest = null, trackNames = null, namesPending = false, namesRequest;
const log = {write(message) {
  panelLog.write(message);
  archive.append(panelLog.lines.at(-1));
}};
const loopPanel=mountLoopPanel($,()=>engine,refresh,debug && Boolean(forcedFormat));
const tabs = new PracticeTabs({
  scoreTab:$('tab-score'), mixerTab:$('tab-mixer'), mixerPanel:$('mixer-panel'),
  main:$('practice-main'), expand:$('expand-view')
}, null);
let score = null;

function scoreUnavailable() {
  tabs.setScore(null);
  score?.associate(false);
  score = null;
  $('score-imageSlot').replaceChildren();
  $('metadata-status').textContent = 'Score unavailable. Use the mixer.';
}

// Resolve notation only after the isolated demo manifest matches. Audio
// preparation can proceed even if the optional viewer fails to load.
async function showDemoScore(request) {
  try {
    const {mountScoreViewer} = await import('./score-app.js');
    if (request !== namesRequest) return;
    score = mountScoreViewer((action,page,zoom,seconds)=>{
      if (action === 'error') scoreUnavailable();
      if(runInfo && !finalQueued) scoreActivity.record(action,page,zoom,seconds??engine?.snapshot().elapsed??0);
    },{storage,onSeek:seconds=>{
      const s=engine?.snapshot();
      if(canSelectNote(s)) {
        loopPanel.mark(seconds,s.state==='playing');
        return false;
      }
      if(!canScoreSeek(s)||$('progress').disabled||!Number.isFinite(seconds)||seconds<0||seconds>=s.duration)return false;
      void seekTo(seconds);
      return true;
    }});
    score.associate(true);
    tabs.setScore(score);
  } catch {
    if (request === namesRequest) scoreUnavailable();
  }
}

const rehearsal = new URLSearchParams(window.location?.search??'').get('dsp')==='1'
  ? mountRehearsal($('rehearsal-panel'), percent=>score?.setTempoPercent(percent),
      Boolean(window.AudioWorkletNode && window.isSecureContext))
  : null;
$('diagnostics').ontoggle = () => { if (debug && $('diagnostics').open) panelLog.render(panelLog.lines.join('\n')); };
$('clear').onclick = () => panelLog.clear();
function enqueueReport(kind, snapshot) {
  if (!runInfo || !archive.lines.length) return;
  const finalState = snapshot ?? null;
  const reportLog = archive.snapshot();
  // Checkpoints are small and bounded; the final report carries the full retained archive.
  if (kind !== 'final') {
    const tail = archive.lines.slice(-12);
    while (tail.length>1 && tail.join('\n').length>6000) tail.shift();
    reportLog.log = tail.join('\n').slice(-6000);
    reportLog.droppedLines += archive.lines.length-tail.length;
  }
  queue.enqueue({...runInfo, ...reportLog, scoreDemo:demo, scoreActivity:scoreActivity.snapshot(), connectivity:connectivity?.snapshot(), reportKind:kind,
    sentAt:new Date().toISOString(), finalContext:context ? contextDetails(context) : null, finalState});
  lastReportAt = Date.now();
}
async function deliverReports(active = false) {
  if (queue.pending || !queue.items.length) return;
  if (active && queue.items[0].reportKind==='final') return;
  const result = await queue.flushOne(active ? report=>sendReport(report,fetch,2000) : undefined);
  if (result) $('report-status').textContent = result.error ?
    'Report retained; automatic retry: '+result.error : 'Saved on server: '+result.id+'.json';
}
function canSelectNote(s) {
  return Boolean(loopPanel && score?.associated && !transport?.pending && !s?.networkWaiting &&
    ((['ready','stopped','ended'].includes(s?.state) && !s.busy) || (s?.state==='playing' && transport?.paused)));
}
function canScoreSeek(snapshot) {
  return Boolean(snapshot?.state==='playing'&&!snapshot.networkWaiting&&!transport?.pending);
}
function refresh() {
  if(outputFault){
    for(const id of ['start','pause','stop','reconnect','progress']) $(id).disabled=true;
    $('start').textContent='Unavailable';
    $('start').dataset.state='error';
    $('startup-progress').hidden=true;
    $('status').textContent='Output unavailable';
    return;
  }
  const s = engine?.check();
  loopPanel?.render(s,Boolean(transport?.pending),Boolean(score?.associated),playbackManifest,Boolean(transport?.paused));
  score?.setSeekEnabled(canScoreSeek(s)||canSelectNote(s));
  if(loopPanel) score?.setMarks(...loopPanel.marks());
  const displaySeconds=s?.state==='ready' || (canSelectNote(s) && s.state!=='playing')
    ? (s.loop?.a ?? loopPanel?.startPosition(s.duration) ?? 0) : (s?.elapsed??0);
  score?.update(displaySeconds);
  const active = Boolean(s && ['playing','buffering','ready'].includes(s.state));
  const busy = Boolean(s?.busy || transport?.pending);
  // A metadata completion may coincide with a pending report upload. Wait
  // for settlement before starting music downloads, never overlap preparations.
  if (autoPrepareRequested && !busy && !queue.pending && !namesPending && formats.length && !active) {
    autoPrepareRequested=false;
    void prepareMusic();
    return;
  }
  $('reconnect').hidden=!s?.manualReconnectAvailable;
  if (!s) $('start').disabled = true;
  rehearsal?.lock(busy || (active && s.state!=='ready') || Boolean(s?.manualReconnectAvailable));
  const starting = namesPending || s?.state==='buffering';
  $('startup-progress').hidden = !starting;
  const seeking = Boolean(s?.rebuilding && s.state==='buffering');
  const recovering = s?.rebuilding==='recovery' || s?.rebuilding==='network';
  $('progress').hidden = starting && !seeking;
  $('progress').disabled = !active || s?.state==='ready' || (starting && !seeking) || Boolean(transport?.pending);
  if (starting) {
    const bar = $('startup-progress');
    if (s?.networkWaiting && s.networkPhase==='discovery') {
      bar.removeAttribute('value');
      $('status').textContent='Reconnecting · waiting for server…';
    } else if (s?.state==='buffering' && s.initialCapacityKnown) {
      const prepared = s.preparedBlocks;
      const extra = startupTrack?.index===s.startBlock+prepared ? startupTrack.decoded : 0;
      bar.max = Math.min(s.capacity, s.duration/5-s.startBlock)*engine.tracks;
      bar.value = Math.min(bar.max,prepared*engine.tracks+extra);
      $('status').textContent = `${recovering ? 'Reconnecting · preparing music' : 'Preparing music'} · ${Math.floor(bar.value/bar.max*100)}%`;
    } else {
      bar.removeAttribute('value');
      $('status').textContent = namesPending ? 'Preparing song information…' :
        startupTrack ? `Checking connection · ${startupTrack.decoded}/${startupTrack.tracks} tracks` : 'Checking connection…';
    }
  }
  if (!s) {
    $('start').dataset.state='connecting';
    $('start').textContent=namesPending?'Connecting…':formats.length?'Preparing…':'Unavailable';
    if (!namesPending) { $('status').textContent = formats.length ? 'Preparing music…' : 'Unavailable'; void deliverReports(); }
    return;
  }
  if (!active && !busy && runInfo && !finalQueued) {
    finalQueued = true;
    enqueueReport('final',s);
  } else if (s.state==='playing' && !busy && !finalQueued &&
      s.residentBlocks===s.capacity && Date.now()-lastReportAt>=checkpointMillis) {
    enqueueReport('checkpoint',s);
  }
  // No upload while the block loader is using the network; final/retries are
  // always allowed idle, checkpoints only with a full prebuffer.
  if (!busy && !active) void deliverReports();
  else if (!busy && s.state==='playing' && !transport?.paused &&
      s.residentBlocks===s.capacity && s.elapsed%5 < 1)
    void deliverReports(true);
  // Only rearm after the stopped run has been archived. The next refresh
  // waits for any in-flight upload before starting a silent preparation.
  if (prepareAfterStop && finalQueued && s.state==='stopped') {
    prepareAfterStop=false;
    autoPrepareRequested=true;
  }
  // flushOne sets pending synchronously. Reflect it in this same UI turn.
  $('reconnect').disabled=busy || queue.pending;
  $('start').disabled = prepareAfterStop || autoPrepareRequested || (active && s.state!=='ready') || busy || queue.pending || namesPending || !formats.length;
  const state = s.state === 'playing' && transport?.paused ? 'paused' : s.state;
  $('start').dataset.state = s.networkWaiting ? 'reconnecting' : state;
  $('pause').disabled = (s.state !== 'playing' && !recovering) || Boolean(transport?.pending);
  $('pause').textContent = transport?.paused && active ? 'Resume' : 'Pause';
  $('start').textContent = (prepareAfterStop || autoPrepareRequested) ? 'Preparing...' : s.networkWaiting ? 'Reconnecting…' : state === 'paused' ? 'Paused' : state === 'playing' ? 'Playing' : state === 'ready' ? 'Play' : state === 'buffering' ? (recovering ? 'Reconnecting' : 'Preparing…') : 'Prepare again';
  $('audio-diagnostics').disabled = !debug || (active && state!=='ready') || busy;
  $('stop').disabled = !active;
  $('duration').disabled = (active && state!=='ready') || busy;
  $('progress').max = s.duration;
  if (!scrubbing) $('progress').value = displaySeconds;
  if (state === 'playing' && !transport?.pending) audioDiagnostics?.poll();
  else if (!active) audioDiagnostics?.dispose();
  if (!starting) $('status').textContent = state==='ready' ? `Ready · ${s.capacity*5} s buffered${displaySeconds>0 ? " / Start at "+displaySeconds.toFixed(2)+" s" : ""}` : `${s.networkWaiting ? 'Reconnecting · '+s.remainingAudio.toFixed(1)+' s buffered · ' : state==='playing' ? s.remainingAudio.toFixed(1)+' s buffered · ' : ''}${state} · ${s.elapsed.toFixed(1)} / ${s.duration} s${s.error ? ' · '+s.error : ''}`;
  if (debug) $('diagnostic-status').textContent = `${state} · format=${runInfo?.initialTarget ? runInfo.format.toUpperCase() : 'pending'} · buffer=${s.capacity}${s.adaptiveBuffer ? ' (auto target '+s.bufferTarget+')' : ''} · HTTP parallel=${testConfig.parallel} · context=${s.contextState} · ${s.elapsed.toFixed(1)}/${s.duration} s · ${s.completed} blocks complete · reserved PCM ${(s.reservedPcmBytes/1048576).toFixed(2)} MiB · peak reserved ${(s.peakPcmBytes/1048576).toFixed(2)} MiB · underruns ${s.underruns} · recoveries ${s.recoveries}/${s.recoveryAttempts} · attempts available ${s.recoveryAttemptsRemaining} · rearms ${s.recoveryRearms} · network incidents ${s.networkIncidents} · probes ${s.networkProbes} · seamless ${s.networkSeamless} · drains ${s.networkDrains} · HTTP retries ${runInfo?.httpRetries ?? 0}${s.error ? ' · '+s.error : ''}`;
}
/** Prefetch metadata before Play; no HTTP metadata work during audio runs. */
async function refreshTrackNames() {
  if (engine?.snapshot().busy || ['playing','buffering','ready'].includes(engine?.state)) return;
  namesRequest?.abort();
  $('tracks').replaceChildren();
  const request = new AbortController();
  namesRequest = request;
  formats = [];
  playbackManifest = null;
  preparedUnity = false;
  trackNames = null;
  setDurationOptions();
  namesPending = true;
  $('metadata-status').textContent = 'Loading track names…';
  refresh();
  const timer = setTimeout(()=>request.abort(), 3000);
  try {
    const get = format => loadTrackManifest(format,audioFetch,request.signal,pin).catch(()=>null);
    const [wav,m4a,analysis] = await Promise.all([get('wav'),get('m4a'),
      loadAnalysis(pin,audioFetch,request.signal)]);
    if (namesRequest !== request) return;
    formats = forcedFormat ? [forcedFormat] : availableFormats(wav,m4a);
    if (demo) formats = formats.filter(f=>matchesScoreDemo(f==='wav'?wav:m4a));
    preparedUnity = !request.signal.aborted && verifiedReference(pin,analysis,formats,{wav,m4a});
    if ((wav?.schema===3 || m4a?.schema===3 || analysis?.schema_version===2) && !preparedUnity) {
      formats=[];
      throw new Error('Compact verification failed');
    }
    playbackManifest = formats[0] ? (formats[0]==='wav' ? wav : m4a) : null;
    if (demo && playbackManifest) void showDemoScore(request);
    const names = trackNames = playbackManifest?.tracks ?? null;
    setDurationOptions();
    $('metadata-status').textContent = names ?
      `${demo?'Old 100th demonstration · ':''}Source track names loaded (${names.filter(t=>!t.silent).length} source tracks) · ${playbackManifest.playedSeconds.toFixed(1)} s audio.` :
      demo ? 'Score demo unavailable. Prepare the isolated demo bundle.' : forcedFormat ? 'Technical fixture: numbered controls.' : 'No valid prepared song. Reload after server setup.';
  } catch {
    if (namesRequest !== request) return;
    $('metadata-status').textContent = 'No valid prepared song. Reload after server setup.';
  } finally {
    clearTimeout(timer);
    if (namesRequest === request) {
      namesPending = false;
      autoPrepareRequested=Boolean(formats.length);
      refresh();
    }
  }
}

function setDurationOptions() {
  const full = $('duration-full');
  full.disabled = !playbackManifest;
  full.textContent = playbackManifest && playbackManifest.playedSeconds < playbackManifest.sourceSeconds
    ? 'Excerpt' : 'Full song';
  full.title = playbackManifest ?
    `${playbackManifest.playedSeconds < playbackManifest.sourceSeconds ? 'Prepared excerpt' : 'Full song'} (${playbackManifest.playedSeconds.toFixed(1)} s audio; ${playbackManifest.blockCount*5} s playback)` :
    'Full song (manifest required)';
  $('duration').title=full.title;
  for (const n of [6,60,120])
    $('duration-'+n).disabled = Boolean(playbackManifest && n > playbackManifest.blockCount);
  $('duration').value = playbackManifest ? 'full' : '6';
}

let saveMix;
function buildControls() {
  saveMix=null;
  const {stereoAvailable}=engine.snapshot();
  $('tracks').replaceChildren();
  $('routing-status').textContent=stereoAvailable?'':'Left/right routing unavailable on this output.';
  for (let i = 0; i < engine.tracks; i++) {
    const row = document.createElement('div'); row.className = 'track';
    const track = trackNames?.[i];
    const name = document.createElement('span');
    name.textContent = track ? (track.silent ? `Track ${i+1} (silent slot)` : `${i+1} — ${track.name}`) : `Track ${i+1}`;
    if (track?.sourceFilename) name.title = track.sourceFilename;
    const level = document.createElement('input'); level.type='range';
    level.min='0'; level.max='1'; level.step='.01'; level.value='.5';
    level.setAttribute('aria-label', `Level: ${name.textContent}`);
    level.onchange = () => controlChanged(i, 'level', Number(level.value));
    row.append(name,channelControl(level,value=>engine.setTrack(i,'level',value)));
    for (const [caption,property] of [['Mute','mute'],['Solo','solo']]) {
      const label=document.createElement('label'), box=document.createElement('input');
      box.type='checkbox'; box.onchange=()=>{engine.setTrack(i,property,box.checked); controlChanged(i,property,box.checked);};
      label.append(box,caption); row.append(label);
    }
    const pan=document.createElement('input'), reset=document.createElement('button');
    const strip=document.createElement('div');
    strip.className='pan';
    pan.type='range';
    pan.className='track-route';
    pan.min='-100'; pan.max='100'; pan.step='1'; pan.value='0';
    pan.setAttribute('aria-label','Pan: '+name.textContent);
    reset.type='button';
    reset.title='Reset pan to centre';
    reset.setAttribute('aria-label',reset.title+': '+name.textContent);
    pan.disabled=reset.disabled=!stereoAvailable;
    pan.oninput=()=>{
      const value=Number(pan.value);
      const text=value===0?'Centre':(value<0?'L ':'R ')+Math.abs(value);
      pan.setAttribute('aria-valuetext',text);
      reset.textContent=text;
      engine.setTrack(i,'pan',value/100);
    };
    pan.onchange=()=>controlChanged(i,'pan',Number(pan.value)/100);
    reset.onclick=()=>{pan.value='0';pan.oninput();pan.onchange();};
    pan.oninput();
    strip.append('PAN',pan,reset);
    row.append(strip);
    $('tracks').append(row);
  }
}
function controlChanged(i, property, value) {
  saveMix?.();
  log.write(`Control: track ${i+1} ${property}=${value}; clock=${context.currentTime.toFixed(3)} s.`);
  audioDiagnostics?.gains(`track ${i+1} ${property}`);
}
let output, outputFault=false, outputPending=false;
function outputFailure(error){
  outputFault=true;
  autoPrepareRequested=prepareAfterStop=false;
  engine?.stop();
  outputStatus(error.message,true);
  refresh();
}
async function prepareMusic() {
  if(outputPending||outputFault)return;
  try {
    if (namesPending || queue.pending || !formats.length || transport?.pending || engine?.snapshot().busy || ['playing','buffering','ready'].includes(engine?.state)) return;
    const format = formats[0];
    const totalBlocks = $('duration').value === 'full' ? playbackManifest?.blockCount : Number($('duration').value);
    if (!Number.isInteger(totalBlocks) || totalBlocks < 2 || totalBlocks > 120 ||
        (playbackManifest && totalBlocks > playbackManifest.blockCount)) throw new Error('Invalid prepared duration.');
    audioDiagnostics?.dispose();
    audioDiagnostics = undefined;
    engine?.dispose();
    engine = undefined;
    $('tracks').replaceChildren();
    archive.reset();
    scoreActivity.reset();
    panelLog.clear();
    $('report-status').textContent = queue.storageFailed ? 'Local report storage is unavailable.' : '';
    finalQueued = false; scrubbing = false; lastReportAt = Date.now(); startupTrack = null;
    runInfo = {clientId,runId:randomId(),startedAt: new Date().toISOString(), format,
      durationSeconds: totalBlocks * 5, parallel: testConfig.parallel, httpRetries:0, testMode: Boolean(forcedFormat),
      userAgent: navigator.userAgent, platform: navigator.platform,
      audioDiagnostics: debug && $('audio-diagnostics').checked};
    if(score?.visible) score.emit('open');
    connectivity=new ConnectivityTrace(runInfo.runId,{log:s=>log.write(s)});
    connectivity.event('initial');
    log.write(`${PRACTICE_VERSION_LABEL}; block playback requested; automatic format candidate=${format.toUpperCase()}.`);
    if (!context) {
      context = new AudioContext({sampleRate:48000});
      context.addEventListener('statechange', () => {
        log.write('AudioContext state change: ' + JSON.stringify(contextDetails(context)));
      });
    }
    if(!output){
      outputPending=true;
      try { output=await createOutput(context,preparedUnity,outputFailure); }
      catch(error){outputFailure(error);throw error;}
      finally {outputPending=false;}
    }
    log.write(`HTTP parallelism=${testConfig.parallel}; requested buffer=${testConfig.buffer ?? 'automatic'}.`);
    log.write(`Available compatible formats: ${formats.join(', ')}.`);
    log.write(`Track labels: ${trackNames ? 'manifest loaded' : 'numbered fallback'}.`);
    log.write('AudioContext: ' + JSON.stringify(contextDetails(context)));
    const diagnostics = {log:s=>log.write(s),parallel:testConfig.parallel,progress:info=>{startupTrack=info;},
      httpRetry:{onRetry:()=>{runInfo.httpRetries++;engine?.noteHttpRetry();}}};
    const tracks=trackNames?.length ?? 16;
    const selector = new AutomaticBlockLoader({formats, loaders:{
      m4a:createM4aLoader(context,tracks,audioFetch,diagnostics),
      wav:(index,signal)=>loadWavBlock(context,index,tracks,signal,audioFetch,diagnostics)},
      log:message=>log.write(message),
      selected:(chosen,target)=>{runInfo.format=chosen; runInfo.initialTarget=Math.min(testConfig.buffer ?? target,totalBlocks);}});
    // Engineering overrides are fixed for the run; normal playback remains automatic.
    const loadBlock = (index,signal)=>selector.load(index,signal);
    transport = new PauseTransport(context, message=>log.write(message));
    engine = new BlockEngine(context,{tracks,destination:output.input,totalBlocks,maxRecoveries:2,probeServer:signal=>connectivity.probe(signal),
      initialTarget:()=>testConfig.buffer ?? selector.target,
      adaptiveBuffer:testConfig.buffer===null,
      loadBlock: async (index, signal) => {
        const buffers = await loadBlock(index, signal);
        signal.throwIfAborted();
        return audioDiagnostics?.decoded(index, buffers) ?? buffers;
      },
      log:s=>log.write(s)});
    if (runInfo.audioDiagnostics) audioDiagnostics = new BlockAudioDiagnostics(engine, s=>log.write(s));
    buildControls();
    const pending = engine.prepare();
    refresh();
    await pending;
    if(pin && preparedUnity && engine.state==='ready')
      saveMix=restoreMix(pin.bundle,trackNames);
    if((score?.associated || playbackManifest?.schema===3) && engine.state==='ready')loopPanel?.restore();
    refresh();
  } catch (e) {
    engine?.stop();
    log.write(String(e.message??e));
    $('status').textContent=String(e.message??e);
    if (!finalQueued && runInfo) {finalQueued=true; enqueueReport('final',engine?.snapshot());}
    refresh();
  }
}
$('start').onclick = async () => {
  if (outputFault || outputPending || namesPending || queue.pending || engine?.snapshot().busy || transport?.pending) return;
  if (engine?.state==='ready') {
    try {
      const {tempo,pitch}=rehearsal?.read()??{tempo:100,pitch:0};
      if(rehearsal) Object.assign(runInfo,{tempoPercent:tempo,pitchSemitones:pitch});
      const pending=engine.playPrepared(tempo,pitch,loopPanel?.startPosition(engine.snapshot().duration)??0);
      refresh();
      await pending;
      if (engine?.state==='playing' && !finalQueued) enqueueReport('start',engine.snapshot());
    } catch(error) {log.write('Play rejected: '+String(error.message??error));}
    finally {refresh();}
  } else if (!['playing','buffering'].includes(engine?.state)) {
    await prepareMusic();
  }
};
// Engineering options may change only while idle or fully prepared. Reload
// using the new options; discard previous unscheduled buffers before allocation.
function reprepare() {
  if (engine?.state==='ready' && !engine.snapshot().busy) {
    audioDiagnostics?.dispose();
    engine.stop();
    // The unplayed preparation is not an endurance run. Avoid a spurious final.
    finalQueued=true;
  }
  autoPrepareRequested=true;
  refresh();
}
$('duration').onchange=reprepare;
$('audio-diagnostics').onchange=()=>{if (debug) reprepare();};
$('pause').onclick = async () => {
  if ((engine?.state !== 'playing' && !['recovery','network'].includes(engine?.snapshot().rebuilding)) || transport?.pending) return;
  const pending = transport.toggle();
  refresh();
  try { await pending; }
  catch (e) { log.write('Pause/resume failed: '+String(e.message??e)); $('report-status').textContent = 'Pause/resume failed: '+String(e.message??e); }
  finally { refresh(); }
};
$('progress').oninput = () => { scrubbing = true; };
$('progress').onpointercancel = () => { scrubbing = false; refresh(); };
$('progress').onblur = () => { scrubbing = false; refresh(); };
$('progress').onchange = () => seekTo(Number($('progress').value));
async function seekTo(position) {
  scrubbing = false;
  if ($('progress').disabled || transport?.pending || !engine) return;
  startupTrack = null;
  try {
    const hadLoop=Boolean(engine.loop);
    const pending = engine.seek(position);
    if(hadLoop && !engine.loop && score?.associated) loopPanel.reset();
    refresh();
    await pending;
  } catch (e) { log.write('Seek rejected: '+String(e.message??e)); }
  finally { refresh(); }
}
$('reconnect').onclick = async () => {
  if (!engine?.snapshot().manualReconnectAvailable || engine.snapshot().busy || queue.pending || transport?.pending) return;
  queue.reopen(runInfo.runId);
  finalQueued=false;
  lastReportAt=Date.now();startupTrack=null;
  if(runInfo.audioDiagnostics) audioDiagnostics=new BlockAudioDiagnostics(engine,s=>log.write(s));
  try {const pending=engine.reconnect();refresh();await pending;}
  catch(error){log.write('Reconnect rejected: '+String(error.message??error));}
  finally {refresh();}
};
$('stop').onclick = () => {
  // Stop during preparation or network recovery remains a cancellation.
  prepareAfterStop=Boolean(score?.associated && engine?.state==='playing' && !engine.snapshot().networkWaiting);
  autoPrepareRequested=false;
  scrubbing=false;
  engine?.stop();
  log.write('Stop requested.');
  refresh();
};
setInterval(refresh,250);
if(groupMode) {
  for(const id of ['start','stop','pause','reconnect','duration-label','loop-panel','loop-tools','progress','diagnostics']){
    $(id).inert=true;
    $(id).style.display='none';
  }
  import('./group-client.js').then(({mountGroup})=>mountGroup({
    player:()=>({context,engine:outputFault?null:engine}),settings:()=>rehearsal?.read()??{tempo:100,pitch:0},
    format:forcedFormat,song:()=>groupSong,refresh
  })).catch(()=>{$('metadata-status').textContent='Group controls unavailable';});
}
void refreshTrackNames();
window.addEventListener('online',()=>{connectivity?.event('online');queue.nextRetry=0;refresh();});
window.addEventListener('offline',()=>{connectivity?.event('offline');refresh();});
window.addEventListener('pagehide',()=>{
  if (runInfo && !finalQueued) {
    log.write('Page closed; report queued for next visit.');
    engine?.stop(); finalQueued=true; enqueueReport('final',engine?.snapshot());
  }
  namesRequest?.abort(); audioDiagnostics?.dispose(); engine?.dispose(); output?.dispose(); context?.close().catch(()=>{});
});

