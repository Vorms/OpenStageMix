import {PracticeEngine} from '../src/engine.js';
const report = document.querySelector('#report');
const results=[];
function assert(condition,message){if(!condition)throw new Error(message);}
async function run(format, rate) {
  const ctx=new OfflineAudioContext(1, Math.ceil(rate*2.2), rate);
  const buffers=await Promise.all(Array.from({length:16},async(_,i)=>{
    const name=String(i+1).padStart(2,'0');
    const response=await fetch(`../fixtures/${rate}/track-${name}.${format}`);
    if(!response.ok) throw new Error('Generate fixtures first: '+response.status);
    return ctx.decodeAudioData(await response.arrayBuffer());
  }));
  const engine=new PracticeEngine(ctx,buffers,ctx.destination);
  for(let i=0;i<16;i++)engine.setLevel(i,1);
  const start=engine.start(0,.1);
  const rendered=await ctx.startRendering();
  const samples=rendered.getChannelData(0);
  let maxError=0;
  for(let i=0;i<16;i++){
    for(let sec=0;sec<2;sec++){
      const target=Math.round((start+.1+.035*i+sec)*rate);
      const radius=Math.round(rate*.01);
      let peak=target-radius;
      for(let j=peak+1;j<=target+radius;j++)if(Math.abs(samples[j])>Math.abs(samples[peak]))peak=j;
      assert(Math.abs(samples[peak])>.001,`Missing marker track ${i+1}`);
      maxError=Math.max(maxError,Math.abs(peak-target)/rate*1000);
    }
  }
  assert(maxError<1,`Peak timing ${maxError.toFixed(3)} ms exceeds target`);
  return `${format.toUpperCase()} ${rate}Hz: 16 tracks, max peak error ${maxError.toFixed(3)} ms`;
}
let failed=false;
for(const rate of [44100,48000])for(const format of ['wav','m4a']){
  try{results.push('PASS '+await run(format,rate));}
  catch(err){failed=true;results.push(`FAIL ${format} ${rate}: ${err.message}`);}
}
report.textContent=results.join('\n');
document.body.dataset.result=failed?'fail':'pass';
