// SPDX-License-Identifier: Apache-2.0
import {sample,estimate,deadline,stableMapping,projectionValid,mappingRange,describeMapping} from './group-clock.js';
import {PRACTICE_VERSION} from './version.js';

const get=id=>document.getElementById('group-'+id);
const requireState=(condition,message)=>{if(!condition)throw new Error(message);};
const now=()=>performance.now();

export function mountGroup({player,settings,format,song,refresh}) {
  const panel=document.createElement('section');
  panel.innerHTML=`<label>Group key <input type="password" id="group-key" autocomplete="off" size="12"></label>
    <button id="group-join">Join</button> <button id="group-arm" disabled>Arm</button>
    <button id="group-launch" hidden disabled>Start group</button>
    <button id="group-leave" disabled>Disarm / leave</button>
    <button id="group-stop" hidden>Stop group</button>
    <output id="group-state" aria-live="polite">Synthetic trial only (30 s)</output>`;
  document.querySelector('.practice-header').append(panel);
  const client=crypto.randomUUID(),samples=[];
  let key,generation,role,options,sequence=0,revision=-1,phase,armed=false,prepared=false;
  let arming=false,ended=false,action=null,scheduled=null,committed=false,lastReply=0,watchdog;
  const label=text=>{get('state').textContent=text;};

  function envelope(type,data={}) {
    return JSON.stringify({v:1,client,key,generation:generation??null,seq:++sequence,type,data});
  }
  const send=(body,keepalive=false)=>fetch('/group',{method:'POST',body,keepalive,
    headers:{'Content-Type':'application/json'},signal:AbortSignal.timeout(700)});

  let armAt,bufferAt,readyAt,firstScheduleAt,maxLeaseAge=0,lastGap=0;
  function recordClock(stage) {
    const at=now(),{context}=player();
    const sampleAge=observations.length ? at-observations.at(-1).at : null;
    panel.dataset.clockReport=JSON.stringify({
      stage,at,phase,context:context?.state, ...describeMapping(observations),sampleAge,
      armAt,bufferAt,readyAt,firstScheduleAt,lastGap,maxLeaseAge,
      leaseAge:lastReply ? at-lastReply : null,
      projection:scheduled ? at+scheduled.offset+(scheduled.when-context.currentTime)*1000-scheduled.target : null
    });
  }
  function leave(reason,type='abort') {
    if(ended)return;
    if(!scheduled || !committed || reason==='Audio clock shifted')recordClock('exit');
    ended=true;
    clearInterval(watchdog);
    if(generation && type)void send(envelope(type),true).catch(()=>{});
    player().engine?.stop();
    for(const b of panel.querySelectorAll('button'))b.disabled=true;
    label(reason);
    refresh();
  }
  function verify() {
    const {context,engine}=player(),s=engine.snapshot();
    requireState(!ended && context.state==='running','Audio clock inactive');
    requireState(!s.loop && !s.networkWaiting &&
      !s.rebuilding && settings().tempo===options.tempo && settings().pitch===options.pitch &&
      song()===options.song,'Group state changed');
    if(prepared && !scheduled)
      requireState(s.state==='ready' && !s.busy && s.preparedBlocks===Math.min(s.capacity,6-s.startBlock),
        'Buffer not ready');
    if(scheduled)requireState(s.state==='playing','Playback finished or interrupted');
    return {context,engine};
  }
  const observations=[];
  function observeClock(context) {
    const at=now();
    lastGap=observations.length ? at-observations.at(-1).at : 0;
    observations.push({at,audio:context.currentTime});
    while(observations.length>12 || at-observations[0].at>1100)observations.shift();
    return stableMapping(observations);
  }
  function checkLease() {
    if(now()-lastReply>900)throw new Error('Connection expired');
    if(!armed)return;
    const {context}=verify();
    if(prepared && !scheduled && !observeClock(context))throw new Error('Audio clock unstable');
    if(scheduled && !scheduled.crossed &&
        !projectionValid(scheduled,now(),context.currentTime))throw new Error('Audio clock shifted');
    if(scheduled && context.currentTime>=scheduled.when)scheduled.crossed=true;
    if(scheduled && !committed && context.currentTime>=scheduled.when-.5)
      throw new Error('Missing commit');
  }

  async function exchange(type,data) {
    const body=envelope(type,data),seq=sequence;
    const t0=now();
    const response=await send(body);
    requireState(response.ok,'Group request rejected');
    const r=await response.json(),t3=now();
    if(ended)return;
    requireState(t3-t0<700 && r.v===1 && r.seq===seq && Number.isSafeInteger(r.revision) &&
      r.revision>=revision && typeof r.generation==='string' && r.generation.length===32 &&
      ['prepare','start-at','commit','playing','abort','stop'].includes(r.phase),'Invalid reply');
    if(type==='join') {
      generation=r.generation;
      role=r.role;
      options=r.settings;
      requireState(['controller','participant'].includes(role) && options.format===format &&
        options.version===PRACTICE_VERSION && player().engine.snapshot().duration===30 &&
        /^[a-f0-9]{64}$/.test(options.song) && options.song===song() &&
        Number.isSafeInteger(options.frame) && options.frame>=0 && options.frame<1440000 &&
        options.tempo===settings().tempo && options.pitch===settings().pitch,'Song or settings mismatch');
      get('launch').hidden=get('stop').hidden=role!=='controller';
      get('leave').disabled=false;
    }
    requireState(generation===r.generation && role===r.role &&
      JSON.stringify(options)===JSON.stringify(r.settings),'Stale session');
    if(lastReply)maxLeaseAge=Math.max(maxLeaseAge,t3-lastReply);
    lastReply=t3;
    revision=r.revision;
    phase=r.phase;
    if(phase==='abort'||phase==='stop'){leave(r.reason||phase,null);return;}
    if(type==='sync') {
      samples.push(sample(t0,r.t1,r.t2,t3));
      if(samples.length>12)samples.shift();
    }
    if(armed)verify();
    get('arm').disabled=arming || armed || samples.length<3 || phase!=='prepare';
    get('launch').disabled=!(prepared && phase==='prepare' && r.ready===r.size);
    label('Synthetic 30 s / '+role+' / '+phase+' / '+r.ready+' of '+r.size+' ready / '+options.frame/48000+' s');
    if(phase==='prepare') {
      requireState(!scheduled,'Replayed preparation');
      return;
    }
    if(!scheduled) {
      requireState(phase==='start-at' && prepared && armed && Number.isFinite(r.target),'Unexpected start');
      const {context,engine}=verify();
      requireState(observeClock(context),'Unstable audio mapping');
      const clock=deadline(samples,r.target,now(),context.currentTime);
      firstScheduleAt=now();
      engine.startGroupAt(clock.when);
      scheduled={...clock,target:r.target,mapping:mappingRange(observations)};
      panel.dataset.timing=JSON.stringify(scheduled);
      recordClock('scheduled');
      refresh();
      await exchange('ack');
      return;
    }
    requireState(scheduled.target===r.target,'Target changed');
    if(phase==='commit'||phase==='playing') {
      requireState(committed || player().context.currentTime<scheduled.when-.5,'Late commit');
      committed=true;
    }
  }

  async function run() {
    await exchange('join');
    if(ended)return;
    watchdog=setInterval(()=>{try{checkLease();}catch(e){leave(e.message);}},100);
    let lastSync=-Infinity;
    while(!ended) {
      if(action) {
        const op=action;
        action=null;
        if(op==='ready'||op==='launch')estimate(samples,now());
        await exchange(op,op==='ready'?options:{});
      } else if(samples.length<5 || now()-lastSync>450) {
        await exchange('sync');
        lastSync=now();
      } else await exchange('poll');
    }
  }
  get('join').onclick=()=>{
    const {engine}=player();
    if(engine?.state!=='ready'||engine.snapshot().busy){label('Wait for prepared audio');return;}
    key=get('key').value.trim();
    get('key').value='';
    get('join').disabled=true;
    get('key').disabled=true;
    document.getElementById('rehearsal-panel').inert=true;
    run().catch(e=>leave(e.message));
  };
  get('arm').onclick=async event=>{
    if(!event.isTrusted || ended || armed || arming)return;
    armAt=now();
    arming=true;
    get('arm').disabled=true;
    const {context,engine}=player();
    try {
      await context.resume();
      armed=true;
      verify();
      await engine.prepareGroup(options.frame,options.tempo,options.pitch);
      bufferAt=now();
      const until=now()+6000;
      while(!observeClock(context)) {
        verify();
        requireState(now()<until,'Audio clock did not stabilize');
        await new Promise(resolve=>setTimeout(resolve,100));
      }
      readyAt=now();
      prepared=true;
      verify();
      action='ready';
    } catch(e){leave(e.message);}
  };
  get('launch').onclick=()=>{get('launch').disabled=true;action='launch';};
  get('stop').onclick=()=>leave('Stopped','stop');
  get('leave').onclick=()=>leave('Disarmed');
  window.addEventListener('pagehide',()=>leave('Left session'),{once:true});
}
