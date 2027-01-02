import test from 'node:test';
import assert from 'node:assert/strict';

for (const debug of [false,true]) test(`block UI reports automatically and retries final report (debug=${debug})`, async()=>{
  const ids=['practice-version','log','clear','send-log','report-status','start','stop','duration','format','progress','status','tracks','audio-diagnostics','metadata-status','pause','diagnostics','diagnostic-status','duration-full','duration-6','duration-60','duration-120','duration-label','startup-progress','reconnect','routing-status',
    'tab-score','tab-mixer','mixer-panel','practice-main','expand-view'];
  const element=()=>({dataset:{},classList:{toggle(){}},children:[],textContent:'',
    append(...xs){this.children.push(...xs)},replaceChildren(){this.children=[]},setAttribute(){},removeAttribute(key){delete this[key]}});
  const ui=Object.fromEntries(ids.map(id=>[id,element()]));
  ui.duration.value='6'; ui.format.value='wav'; ui['audio-diagnostics'].checked=true;
  globalThis.document={getElementById:id=>ui[id],createElement:element};
  const originalFetch=globalThis.fetch, originalTimer=globalThis.setInterval;
  const posts=[]; let fail=false, tick, resumes=0, starts=0; const events={};
  let releaseFirst, observeFirst, releaseSecond, observeSecond;
  const firstEntered=new Promise(r=>{observeFirst=r;});
  const secondEntered=new Promise(r=>{observeSecond=r;});
  globalThis.fetch=async (path,opts)=>{
    if (path==='./api/diagnostics') {
      posts.push(JSON.parse(opts.body));
      return fail ? new Response('',{status:501}):new Response(JSON.stringify({id:'b'.repeat(32)}),{status:201});
    }
    if (path.endsWith('/manifest.json')) {
      const m={schema_version:2,sample_rate:48000,channels:1,block_seconds:5,
        block_count:3,duration_seconds:15,source_frames:600000,played_source_frames:600000,
        source_track_count:1,formats:{wav:{directory:'blocks'}},
        tracks:Array.from({length:16},(_,i)=>({number:i+1,silent:i!==0,
          name:i===0?'01-Origine É':'Silent '+(i+1),source_filename:i===0?'01-Origine É.wav':null}))};
      return new Response(JSON.stringify(m));
    }
    if (path.endsWith('block-000/track-01.wav')) {
      observeFirst(); await new Promise(r=>{releaseFirst=r;});
    }
    if (path.endsWith('block-001/track-01.wav')) {
      observeSecond(); await new Promise(r=>{releaseSecond=r;});
    }
    return new Response(new Uint8Array(480044));
  };
  globalThis.setInterval=fn=>{tick=fn;return 0;};
  globalThis.window={location:{search:debug?'?test=wav&debug=1':''},addEventListener(type,fn){events[type]=fn;}};
  window.isSecureContext=true;
  globalThis.AudioWorkletNode=window.AudioWorkletNode=class {
    constructor(){this.port={close(){},postMessage(){}};queueMicrotask(()=>this.port.onmessage?.({data:'ready'}))}
    connect(){} disconnect(){}
  };
  globalThis.AudioContext=class {
    constructor(){this.audioWorklet={addModule:async()=>{}};this.sampleRate=48000;this.state='suspended';this.currentTime=0;this.destination={channelCount:2};}
    addEventListener(){}
    resume(){resumes++;this.state='running';return Promise.resolve()}
    suspend(){this.state='suspended';return Promise.resolve()}
    createGain(){return {gain:{value:0,setValueAtTime(v){this.value=v},cancelScheduledValues(){},setTargetAtTime(v){this.value=v}},connect(){},disconnect(){}}}
    createChannelMerger(){return {connect(){},disconnect(){}}}
    createAnalyser(){return {fftSize:0,getFloatTimeDomainData(a){a.fill(.1)},disconnect(){}}}
    createBufferSource(){return {start(){starts++;},stop(){},connect(){},disconnect(){}}}
    decodeAudioData(){return Promise.resolve({sampleRate:48000,numberOfChannels:1,length:240000,
      getChannelData:()=>new Float32Array(240000).fill(.25)})}
  };
  try {
    await import('../src/block-app.js?debug='+debug);
    assert.equal(ui.diagnostics.hidden,!debug);
    for(let i=0;i<10 && ui.start.disabled;i++) await new Promise(r=>setTimeout(r,0));
    assert.match(ui['metadata-status'].textContent,/Source track names loaded/);
    assert.equal(ui.duration.value,'full');
    assert.equal(ui['duration-6'].disabled,true);
    await firstEntered;
    assert.equal(resumes,0);
    assert.equal(starts,0);
    assert.equal(ui.start.disabled,true);
    assert.equal(ui['startup-progress'].hidden,false);
    assert.match(ui.status.textContent,/Checking connection/);
    assert.equal(ui.progress.hidden,true);
    releaseFirst();
    await secondEntered;
    tick();
    assert.match(ui.status.textContent,/Preparing music/);
    assert.equal(ui['startup-progress'].max,32);
    assert.equal(ui['startup-progress'].value,16);
    releaseSecond();
    for(let i=0;i<100 && ui.start.dataset.state!=='ready';i++) await new Promise(r=>setTimeout(r,1));
    assert.equal(ui.start.dataset.state,'ready');
    assert.equal(ui.start.disabled,false);
    assert.equal(resumes,0);
    assert.equal(starts,0);
    assert.equal(posts.length,0);
    assert.equal(ui['startup-progress'].hidden,true);
    assert.equal(ui.progress.hidden,false);
    assert.equal(ui.progress.max,15);
    assert.equal(ui.log.textContent,'');
    ui.diagnostics.open=true; ui.diagnostics.ontoggle();
    const route=ui.tracks.children[0].children.at(-1).children[1];
    assert.equal(route.value,'0');
    route.value='-100';route.oninput();route.onchange();
    await ui.start.onclick();
    assert.equal(resumes,1);
    assert.equal(starts,32);
    await ui.pause.onclick();
    assert.equal(ui.start.dataset.state,'paused');
    assert.equal(ui.pause.textContent,'Resume');

    ui.progress.value='11.5';
    ui.progress.oninput();
    await ui.progress.onchange();
    assert.equal(ui.start.dataset.state,'paused');
    assert.equal(ui.progress.value,11.5);
    await ui.pause.onclick();
    assert.equal(ui.start.dataset.state,'playing');
    assert.equal(ui.tracks.children[0].children[0].textContent,'1 — 01-Origine É');
    assert.equal(ui.tracks.children[0].children[0].title,'01-Origine É.wav');
    assert.equal(ui.tracks.children[1].children[0].textContent,'Track 2 (silent slot)');
    assert.equal(ui.start.dataset.state,'playing');

    await new Promise(r=>setTimeout(r,0));
    assert.equal(posts[0].reportKind,'start');
    fail=true;
    const slider=ui.tracks.children[0].children[1].children[0];
    slider.value='0';slider.oninput();slider.onchange();
    if (debug) assert.match(ui.log.textContent,/Control: track 1 level=0/);
    else assert.equal(ui.log.textContent,'');
    ui.stop.onclick();
    ui.clear.onclick();
    assert.equal(ui.log.textContent,'');
    await new Promise(r=>setTimeout(r,0));
    assert.match(ui['report-status'].textContent,/Report retained/);
    assert.equal(posts[1].audioDiagnostics,debug);
    if (debug) assert.match(posts[1].log,/decoded PCM/);
    else assert.doesNotMatch(posts[1].log,/decoded PCM/);
    assert.match(posts[1].log,/Control: track 1 level=0/);
    assert.match(posts[1].log,/Stop requested/);
    assert.match(posts[1].log,/Paused at audio clock/);
    assert.match(posts[1].log,/Resumed at audio clock/);
    assert.equal(posts[1].durationSeconds,15);
    assert.doesNotMatch(posts[1].log,/Origine/);
    fail=false;
    events.online();
    await new Promise(r=>setTimeout(r,0));
    assert.match(ui['report-status'].textContent,/Saved on server/);
    assert.equal(posts[2].log,posts[1].log);
    assert.equal(posts[2].reportId,posts[1].reportId);
    assert.equal(posts[1].format,'wav');
    assert.equal(posts[2].finalState.state,'stopped');
    assert.equal(posts[2].finalState.seekCount,1);
    assert.equal(posts[2].finalState.trackRoutes[0],'left');
    assert.equal(posts[2].finalState.stereoAvailable,true);
    assert.equal(posts[2].finalState.elapsed,11.5);
  } finally {
    ui.stop.onclick?.();
    globalThis.fetch=originalFetch; globalThis.setInterval=originalTimer;
    delete globalThis.document;delete globalThis.window;delete globalThis.AudioWorkletNode;delete globalThis.AudioContext;
  }
});

