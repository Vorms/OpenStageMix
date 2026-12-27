import {PracticeEngine, MAX_TRACKS} from './engine.js';
import {loadDemoFiles, loadTestFiles} from './demo.js';
const $ = id => document.getElementById(id);
let context, engine;
const loadControls = ['files', 'demo', 'test8', 'test16'];
function setLoading(loading) {
  for (const id of loadControls) $(id).disabled = loading;
}
async function loadTracks(getFiles) {
  $('start').disabled = $('stop').disabled = true;
  setLoading(true);
  const loadStart = performance.now();
  $('tracks').replaceChildren();
  engine?.dispose(); engine = undefined;
  try {
    $('status').textContent = 'Loading…';
    const files = await getFiles();
    if (!files.length || files.length > MAX_TRACKS) throw new Error('Select 1–16 tracks.');
    if (files.reduce((n,f)=>n+f.size,0) > 64*1024*1024) throw new Error('Prototype input limit: 64 MiB encoded.');
    context ??= new AudioContext();
    $('status').textContent = 'Decoding…';
    const buffers = [];
    let pcmBytes = 0;
    for (const f of files) {
      const b = await context.decodeAudioData(await f.arrayBuffer());
      pcmBytes += b.length*b.numberOfChannels*4;
      if (pcmBytes > 128*1024*1024) throw new Error('Prototype PCM limit: 128 MiB after decoding.');
      buffers.push(b);
    }
    engine = new PracticeEngine(context,buffers);
    $('status').textContent = `${files.length} tracks · ${context.sampleRate} Hz · ${engine.duration.toFixed(2)} s · ${(pcmBytes/1048576).toFixed(1)} MiB PCM · ${((performance.now()-loadStart)/1000).toFixed(1)} s load/decode`;
    files.forEach((f,i)=>{
      const row=document.createElement('div'); row.className='track';
      const name=document.createElement('span'); name.textContent=f.name;
      const gain=document.createElement('input'); gain.type='range'; gain.min='0'; gain.max='1'; gain.step='.01'; gain.value='.5'; gain.setAttribute('aria-label','Level '+f.name);
      gain.oninput=()=>engine.setLevel(i,Number(gain.value));
      row.append(name,gain);
      for(const [label, setter] of [['Mute','setMute'],['Solo','setSolo']]){
        const el=document.createElement('label'), box=document.createElement('input');box.type='checkbox';box.onchange=()=>engine[setter](i,box.checked);
        el.append(box,label);row.append(el);
      }
      $('tracks').append(row);
    });
    $('start').disabled=false;$('stop').disabled=false;
  } catch(e) { $('status').textContent=String(e.message??e); }
  finally { setLoading(false); }
}
$('files').addEventListener('change', () => loadTracks(() => [...$('files').files]));
$('demo').addEventListener('click', () => {
  $('files').value = '';
  loadTracks(loadDemoFiles);
});
for (const [id, profile] of [['test8', '8x60'], ['test16', '16x30']]) {
  $(id).addEventListener('click', () => {
    $('files').value = '';
    loadTracks(() => loadTestFiles(profile));
  });
}
$('start').onclick=async()=>{try{await context.resume();engine?.start();}catch(e){$('status').textContent=String(e.message??e);}};
$('stop').onclick=()=>engine?.stop();
