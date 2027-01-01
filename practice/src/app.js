import {PracticeEngine, MAX_TRACKS} from './engine.js';
import {loadDemoFiles, loadTestFiles} from './demo.js';
import {DiagnosticLog, PlaybackMonitor, firstSecondLevels} from './diagnostics.js';
import {PRACTICE_VERSION_LABEL} from './version.js';
const $ = id => document.getElementById(id);
$('practice-version').textContent = PRACTICE_VERSION_LABEL;
import {createOutput,channelControl,outputStatus} from './master.js';
let context, engine, output, playRequest = 0;
function outputFailure(error){
  playRequest++;
  monitor.stop();
  engine?.dispose();
  engine=undefined;
  $('start').disabled=$('stop').disabled=true;
  outputStatus(error.message,true);
}
const diagnostics = new DiagnosticLog(text => {
  const panel = $('diagnostic-log');
  const atBottom = panel.scrollHeight - panel.scrollTop - panel.clientHeight < 24;
  panel.textContent = text;
  if (atBottom) panel.scrollTop = panel.scrollHeight;
});
const log = message => diagnostics.write(message);
const renderPlayback = state => {
  $('start').dataset.playback = state;
  $('start').textContent = state === 'active' ? 'Play (active)' :
    state === 'waiting' ? 'Play (waiting)' : 'Play';
};
const monitor = new PlaybackMonitor(log, renderPlayback);
$('clear-log').onclick = () => diagnostics.clear();
log(`${PRACTICE_VERSION_LABEL}; diagnostic session ready.`);
const loadControls = ['files', 'demo', 'test8', 'test16'];
function setLoading(loading) {
  for (const id of loadControls) $(id).disabled = loading;
}
async function loadTracks(getFiles, label) {
  playRequest++;
  monitor.stop();
  log(`${PRACTICE_VERSION_LABEL}; Load requested: ${label}`);
  $('start').disabled = $('stop').disabled = true;
  setLoading(true);
  const loadStart = performance.now();
  $('tracks').replaceChildren();
  engine?.dispose(); engine = undefined;
  output?.dispose(); output=undefined; outputStatus('');
  try {
    $('status').textContent = 'Loading…';
    const files = await getFiles();
    log(`Received ${files.length} files, ${(files.reduce((n,f)=>n+f.size,0)/1048576).toFixed(2)} MiB encoded.`);
    if (!files.length || files.length > MAX_TRACKS) throw new Error('Select 1–16 tracks.');
    if (files.reduce((n,f)=>n+f.size,0) > 64*1024*1024) throw new Error('Prototype input limit: 64 MiB encoded.');
    if (!context) {
      context = new AudioContext();
      context.addEventListener('statechange', () => log(`AudioContext state: ${context.state}; clock=${context.currentTime.toFixed(3)} s`));
    }
    log(`AudioContext: ${context.state}; ${context.sampleRate} Hz; destination channels=${context.destination.channelCount}`);
    $('status').textContent = 'Decoding…';
    const buffers = [];
    let pcmBytes = 0;
    for (const f of files) {
      const b = await context.decodeAudioData(await f.arrayBuffer());
      pcmBytes += b.length*b.numberOfChannels*4;
      if (pcmBytes > 128*1024*1024) throw new Error('Prototype PCM limit: 128 MiB after decoding.');
      buffers.push(b);
      const levels = firstSecondLevels(b);
      log(`Decoded ${f.name}: ${b.length} frames, ${b.numberOfChannels} ch, ${b.sampleRate} Hz; first-second peak=${levels.peak.toFixed(5)}, RMS=${levels.rms.toFixed(5)}`);
    }
    output=await createOutput(context,false,outputFailure);
    engine = new PracticeEngine(context,buffers,output.input,{log});
    $('status').textContent = `${files.length} tracks · ${context.sampleRate} Hz · ${engine.duration.toFixed(2)} s · ${(pcmBytes/1048576).toFixed(1)} MiB PCM · ${((performance.now()-loadStart)/1000).toFixed(1)} s load/decode`;
    log($('status').textContent);
    log(`Mixer ready: initial AudioParam.value per track=${engine.gains[0].gain.value.toFixed(5)}.`);
    files.forEach((f,i)=>{
      const row=document.createElement('div'); row.className='track';
      const name=document.createElement('span'); name.textContent=f.name;
      const gain=document.createElement('input'); gain.type='range'; gain.min='0'; gain.max='1'; gain.step='.01'; gain.value='.5'; gain.setAttribute('aria-label','Level '+f.name);
      row.append(name,channelControl(gain,value=>engine.setLevel(i,value)));
      for(const [label, setter] of [['Mute','setMute'],['Solo','setSolo']]){
        const el=document.createElement('label'), box=document.createElement('input');box.type='checkbox';box.onchange=()=>engine[setter](i,box.checked);
        el.append(box,label);row.append(el);
      }
      $('tracks').append(row);
    });
    $('start').disabled=false;$('stop').disabled=false;
  } catch(e) { output?.dispose(); $('status').textContent=String(e.message??e); log('Load error: '+$('status').textContent); }
  finally { setLoading(false); }
}
$('files').addEventListener('change', () => loadTracks(() => [...$('files').files], 'local files'));
$('demo').addEventListener('click', () => {
  $('files').value = '';
  loadTracks(loadDemoFiles, '3-track M4A demo');
});
for (const [id, profile] of [['test8', '8x60'], ['test16', '16x30']]) {
  $(id).addEventListener('click', () => {
    $('files').value = '';
    loadTracks(() => loadTestFiles(profile), profile);
  });
}
$('start').onclick = async () => {
  if (!engine) return;
  const request = ++playRequest;
  const selectedEngine = engine;
  monitor.stop();
  $('start').disabled = true;
  renderPlayback('waiting');
  log(`${PRACTICE_VERSION_LABEL}; Play requested; AudioContext=${context.state}, clock=${context.currentTime.toFixed(3)} s`);
  try {
    await context.resume();
    if (request !== playRequest) return;
    log(`AudioContext resume resolved: ${context.state}; clock=${context.currentTime.toFixed(3)} s`);
    const when = selectedEngine.start();
    log(`Scheduled ${selectedEngine.sources.length} sources at ${when.toFixed(3)} s; duration=${selectedEngine.duration.toFixed(2)} s`);
    monitor.start(() => {
      if (selectedEngine.sources.length && context.state === 'running' && context.currentTime >= when) {
        selectedEngine.sampleOutput();
      }
      return {
        contextState: context.state, currentTime: context.currentTime,
        sources: selectedEngine.sources.length, duration: selectedEngine.duration, when
      };
    });
  } catch(e) {
    if (request !== playRequest) return;
    $('status').textContent = String(e.message??e);
    log('Play error: ' + $('status').textContent);
    monitor.stop();
  } finally {
    if (request === playRequest) $('start').disabled = false;
  }
};
$('stop').onclick = () => {
  playRequest++;
  engine?.stop();
  monitor.stop();
  $('start').disabled = !engine;
  log('Stop requested; sources=' + (engine?.sources.length ?? 0));
};
