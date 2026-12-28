import test from 'node:test';
import assert from 'node:assert/strict';

test('block UI sends retained current-run log only after stop, retries failures', async()=>{
  const ids=['practice-version','log','clear','send-log','report-status','start','stop','duration','format','progress','status','tracks','audio-diagnostics'];
  const element=()=>({dataset:{},children:[],textContent:'',
    append(...xs){this.children.push(...xs)},replaceChildren(){this.children=[]},setAttribute(){}});
  const ui=Object.fromEntries(ids.map(id=>[id,element()]));
  ui.duration.value='6'; ui.format.value='wav'; ui['audio-diagnostics'].checked=true;
  globalThis.document={getElementById:id=>ui[id],createElement:element};
  const originalFetch=globalThis.fetch, originalTimer=globalThis.setInterval;
  const posts=[]; let fail=true;
  globalThis.fetch=async (path,opts)=>{
    if (path==='./api/diagnostics') {
      posts.push(JSON.parse(opts.body));
      return fail ? new Response('',{status:501}):new Response(JSON.stringify({id:'b'.repeat(32)}),{status:201});
    }
    return new Response(new Uint8Array(480044));
  };
  globalThis.setInterval=()=>0;
  globalThis.window={addEventListener(){}};
  globalThis.AudioContext=class {
    constructor(){this.sampleRate=48000;this.state='suspended';this.currentTime=0;this.destination={channelCount:2};}
    addEventListener(){}
    resume(){this.state='running';return Promise.resolve()}
    createGain(){return {gain:{value:0,setValueAtTime(v){this.value=v}},connect(){},disconnect(){}}}
    createAnalyser(){return {fftSize:0,getFloatTimeDomainData(a){a.fill(.1)},disconnect(){}}}
    createBufferSource(){return {start(){},stop(){},connect(){},disconnect(){}}}
    decodeAudioData(){return Promise.resolve({sampleRate:48000,numberOfChannels:1,length:240000,
      getChannelData:()=>new Float32Array(240000).fill(.25)})}
  };
  try {
    await import('../src/block-app.js');
    await ui.start.onclick();
    assert.equal(ui.start.dataset.state,'playing');
    assert.equal(ui['send-log'].disabled,true);
    await ui['send-log'].onclick();
    assert.equal(posts.length,0);
    const slider=ui.tracks.children[0].children[1];
    slider.value='0';slider.oninput();slider.onchange();
    assert.match(ui.log.textContent,/Control: track 1 level=0/);
    ui.stop.onclick();
    ui.clear.onclick();
    assert.equal(ui.log.textContent,'');
    await ui['send-log'].onclick();
    assert.match(ui['report-status'].textContent,/Not saved/);
    assert.match(posts[0].log,/decoded PCM/);
    assert.match(posts[0].log,/Control: track 1 level=0/);
    assert.match(posts[0].log,/Stop requested/);
    fail=false;
    await ui['send-log'].onclick();
    assert.match(ui['report-status'].textContent,/Saved on server/);
    assert.equal(posts[1].log,posts[0].log);
    assert.equal(posts[1].format,'wav');
    assert.equal(posts[1].finalState.state,'stopped');
  } finally {
    ui.stop.onclick?.();
    globalThis.fetch=originalFetch; globalThis.setInterval=originalTimer;
    delete globalThis.document;delete globalThis.window;delete globalThis.AudioContext;
  }
});
