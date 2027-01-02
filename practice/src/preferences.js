const key='practice.preferences.v1';
function read(){
  try {
    const raw=localStorage.getItem(key);
    const value=raw?.length<=65536 && JSON.parse(raw);
    if(value?.version===1 && Array.isArray(value.mixes) && value.mixes.length<=20)
      return value;
  } catch {}
  return {version:1,mixes:[]};
}
function write(value){
  try {
    const raw=JSON.stringify(value);
    if(raw.length<=65536)localStorage.setItem(key,raw);
  } catch {}
}

const library=globalThis.document?.querySelector?.('[data-library]');
if(library){
  const prefs=read(), prefix=library.dataset.library+':';
  if(typeof prefs.last?.key==='string' && prefs.last.key.startsWith(prefix)){
    const link=[...document.querySelectorAll('a[data-entry]')].find(a=>prefix+a.dataset.entry===prefs.last.key);
    if(link){
      link.prepend('Last opened · ');
      link.parentElement.parentElement.prepend(link.parentElement);
    } else {
      delete prefs.last;
      write(prefs);
    }
  }
}

const clamp=(x,min,max,fallback)=>Number.isFinite(x)?Math.min(max,Math.max(min,x)):fallback;
export function settings(mix,bundle,tracks){
  const same=mix?.bundle===bundle;
  return {
    master:same?clamp(mix.master,-60.1,0,0):0,
    tracks:tracks.map(({id},i)=>{
      const identity=id??('slot-'+i);
      const hits=(id || same) && Array.isArray(mix?.tracks)
        ?mix.tracks.filter(t=>t?.id===identity):[];
      const t=hits.length===1?hits[0]:null;
      return {id:identity,level:clamp(t?.level,0,1,.5),pan:clamp(t?.pan,-100,100,0),mute:t?.mute===true};
    })
  };
}

export function restoreMix(bundle,tracks){
  const title=document.getElementById('production-title');
  if(!title?.dataset?.key)return;
  const key=title.dataset.key, prefs=read();
  const master=document.getElementById('master-level');
  const rows=[...document.querySelectorAll('#tracks .track')].map(row=>{
    const [level,mute,solo,pan]=row.querySelectorAll('input');
    return {level,mute,solo,pan};
  });
  const reset=document.getElementById('reset-mix');
  const ids=settings(null,bundle,tracks).tracks;
  let applying=false, restored;
  function save(clear=false){
    if(applying)return;
    const data=read();
    data.mixes=data.mixes.filter(m=>m?.key!==key).slice(0,19);
    if(!clear)data.mixes.unshift({key,bundle,master:Number(master.value),
      tracks:rows.map(({level,mute,pan},i)=>({id:ids[i].id,level:Number(level.value),
        mute:mute.checked,pan:pan.disabled?restored[i].pan:Number(pan.value)}))});
    write(data);
  }
  function apply(mix){
    applying=true;
    const state=settings(mix,bundle,tracks);
    restored=state.tracks;
    master.value=String(state.master);
    master.oninput();
    rows.forEach(({level,mute,solo,pan},i)=>{
      const t=state.tracks[i];
      level.value=String(t.level);
      level.oninput();
      pan.value=pan.disabled?'0':String(t.pan);
      pan.oninput();
      mute.checked=t.mute;
      mute.onchange();
      solo.checked=false;
      solo.onchange();
    });
    applying=false;
  }
  apply(prefs.mixes.find(m=>m?.key===key));
  prefs.last={key,title:title.textContent.slice(0,300)};
  write(prefs);
  reset.hidden=false;
  reset.onclick=()=>{apply(null);save(true);};
  master.onchange=()=>save();
  return save;
}
