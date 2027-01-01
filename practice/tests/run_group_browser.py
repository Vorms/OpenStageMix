"""Muted synthetic group trials. Source clock observations, never speaker timing."""
import argparse
import asyncio
import math
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.async_api import async_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from group_server import Session, GroupServer, fixtures, settings

WATCH = """
const raw=window.fetch, wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
window.fetch=async (url,init)=>{
  if(url==='/group'){
    const msg=JSON.parse(init.body);
    if(msg.type==='ack' && window.loseAck)throw Error('lost ack');
    await wait(window.delay);
    const response=await raw(url,init);
    if(window.late && (await response.clone().json()).phase==='start-at')await wait(900);
    await wait(window.delay);
    return response;
  }
  return raw(url,init);
};
window.starts=[];
window.errors=[];
window.stops=0;
window.jitter=[];
window.outputErrors=[];
window.work=0;
window.busCount=0;
window.released=0;
const link=AudioWorkletNode.prototype.connect,unlink=AudioWorkletNode.prototype.disconnect;
const dspNodes=new WeakSet();
AudioWorkletNode.prototype.connect=function(...args){
  if(args[0]!==this.context.destination){busCount++;dspNodes.add(this)}return link.apply(this,args)};
AudioWorkletNode.prototype.disconnect=function(...args){if(dspNodes.delete(this))released++;return unlink.apply(this,args)};
if(window.loaded)setInterval(()=>{
  const begin=performance.now();
  while(performance.now()-begin<4){} // bounded competing main-thread work
  work++;
},40);
const start=AudioBufferSourceNode.prototype.start,stop=AudioBufferSourceNode.prototype.stop;
AudioBufferSourceNode.prototype.stop=function(...a){stops++;return stop.apply(this,a)};
AudioBufferSourceNode.prototype.start=function(at,offset,...a){
  const c=this.context;
  const mapped=performance.now()+1000*(at-c.currentTime);
  if(!starts.length){
    let last=performance.now();
    const timer=setInterval(()=>{
      const t=performance.now();
      jitter.push(Math.abs(t-last-5));
      last=t;
      const dt=c.currentTime-at;
      if(dt>=errors.length){
        const m=JSON.parse(document.querySelector('[data-timing]').dataset.timing);
        errors.push(performance.now()+m.offset-m.target-dt*1000);
        const ts=c.getOutputTimestamp();
        if(ts.performanceTime>0 && ts.contextTime>0)
          outputErrors.push(ts.performanceTime+m.offset-m.target-(ts.contextTime-at)*1000);
        if(errors.length===4)clearInterval(timer);
      }
    },5);
  }
  starts.push({at,offset,mapped,rate:this.playbackRate.value});
  return start.call(this,at,offset,...a);
};
"""

async def trial(browser,files,song,fmt,n,dsp,mode='normal',loaded=False,evidence=None):
    tempo,pitch=(90,2) if dsp else (100,0)
    group=Session(n,settings(song,fmt,300000,tempo,pitch))
    server=GroupServer(group,files)
    Thread(target=server.serve_forever,daemon=True).start()
    pages=[]
    async def join(i):
        p=await browser.new_page()
        pages.append(p)
        await p.add_init_script('window.loaded='+str(int(loaded))+';window.delay='+str(i%4)+';'+WATCH)
        if evidence is not None:
            await p.add_init_script("""
              window.longTasks=[];
              if(PerformanceObserver.supportedEntryTypes.includes('longtask')){
                new PerformanceObserver(list=>{
                  for(const entry of list.getEntries()){
                    longTasks.push([entry.startTime,entry.duration]);
                    if(longTasks.length>128)longTasks.shift();
                  }
                }).observe({type:'longtask'});
              }
            """)
        await p.goto('http://'+server.host+'/blocks.html?group=1&dsp=1&test='+fmt+'&parallel=8&buffer=auto')
        el=p.locator
        await expect(el('#start')).to_have_attribute('data-state','ready',timeout=60000)
        if dsp:
            await el('#rehearsal-panel summary').click()
            await el('#tempo-percent').select_option(str(tempo))
            await el('#pitch-steps').select_option(str(pitch))
            await el('#rehearsal-panel summary').click()
        if i==0:
            await el('#tab-mixer').click()
            await el('.track-route').first.select_option('left')
            await el('.track input[type=checkbox]').first.check()
        await el('#group-key').fill(group.keys[i])
        await el('#group-join').click()
        await expect(el('#group-arm')).to_be_enabled(timeout=8000)
        await asyncio.sleep(i*.05)
        await el('#group-arm').click()
        return p

    try:
        clients=await asyncio.gather(*(join(i) for i in range(n)))
        controller,other=clients[:2]
        assert not await other.locator('.track input[type=checkbox]').first.is_checked()
        assert await other.locator('.track-route').first.input_value()!='left'
        launch=controller.locator('#group-launch')
        await expect(launch).to_be_enabled(timeout=18000)
        assert not any(await asyncio.gather(*(p.evaluate('starts.length') for p in clients)))
        for p in clients:
            assert await p.evaluate('busCount')==int(dsp)
        if mode in ('expiry','disarm'):
            if mode=='expiry':
                with server.condition:
                    group.expires=group.clock()-1
            else:
                await other.locator('#group-leave').click()
            await expect(controller.locator('#group-state')).to_have_text(
                'Session or member expired' if mode=='expiry' else 'Member disarmed')
            for p in clients:
                await p.wait_for_function('released===1 && starts.length===0',timeout=3000)
            print('PASS',mode,flush=True)
            return
        if mode in ('late','loseAck'):
            await other.evaluate('window.'+mode+'=true')
        await launch.click()
        if mode!='normal':
            if mode=='disconnect':
                await other.wait_for_function('starts.length>0',timeout=4000)
                await other.close()
            await asyncio.sleep(3)
            assert group.phase=='abort',group.phase
            assert await controller.evaluate('stops>=starts.length')
            print('PASS',mode,flush=True)
            return
        await asyncio.gather(*(p.wait_for_function('errors.length===4',timeout=10500) for p in clients))
        assert group.phase=='playing'
        rows=[]
        for p in clients:
            timing,starts,errors,jitter,out,work,buses=await p.evaluate("""()=>[
              JSON.parse(document.querySelector('[data-timing]').dataset.timing),starts,errors,jitter,outputErrors,work,busCount]""")
            assert len(starts)>=16 and all(s['at']==starts[0]['at'] and s['offset']==1.25
                 and abs(s['rate']-tempo/100)<1e-5 for s in starts[:16])
            assert buses==int(dsp) and (not loaded or work>0)
            rows.append([starts[0]['mapped']+timing['offset']-group.target,*errors,
                         timing['rtt'],timing['uncertainty'],timing['offset'],timing['mapping'],
                         summary(jitter)[2],max(jitter),out[0] if out else None,work])
        await controller.locator('#group-stop').click()
        await expect(other.locator('#group-state')).to_have_text('Stopped locally')
        for p in clients:
            assert await p.evaluate('released')==int(dsp)
        spread=[max(col)-min(col) for col in list(zip(*rows))[:5]]
        print(fmt,n,tempo,'spread ms at schedule, 0/1/2/3s',*[round(v,3) for v in spread],flush=True)
        return rows,spread
    except Exception:
        for p in pages:
            if not p.is_closed():
                print(await p.locator('#group-state').all_text_contents(),await p.locator('#status').all_text_contents())
        raise
    finally:
        if evidence is not None:
            for p in pages:
                if not p.is_closed():
                    evidence.append(await p.evaluate("""()=>{
                      const report=JSON.parse(document.querySelector('[data-clock-report]')?.dataset.clockReport||'{}');
                      const tasks=(window.longTasks||[]).filter(([t,d])=>t+d>=report.armAt && t<=report.at);
                      return {...report,longTasks:tasks.length,maxTask:Math.max(0,...tasks.map(t=>t[1])),
                        label:document.querySelector('#group-state')?.textContent,starts:window.starts?.length};
                    }"""))
        for p in pages:
            await p.close()
        server.shutdown()
        server.server_close()


def summary(values):
    return [round(v,3) for v in (max(values),statistics.median(values),
            sorted(values)[math.ceil(.95*len(values))-1])]


async def main(smoke,loaded):
    failures=[]
    trials=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',args=['--mute-audio'])
        print('Chrome',b.version,flush=True)
        for fmt in (['wav'] if smoke else ['wav','m4a']):
            with TemporaryDirectory() as tmp:
                files,song=fixtures(Path(tmp),fmt)
                for n in ([2] if smoke else [2,5,8]):
                    for dsp in [False,True]:
                        try:
                            trials.append(await trial(b,files,song,fmt,n,dsp,loaded=loaded))
                        except Exception as exc:
                            failures.append((fmt,n,dsp,type(exc).__name__))
                            print('UNSUCCESSFUL',failures[-1],str(exc)[:170],flush=True)
                if fmt=='wav':
                    for mode in ['late','loseAck','disconnect','expiry','disarm']:
                        await trial(b,files,song,fmt,2,mode in ('expiry','disarm'),mode)
        await b.close()
    rows=[row for trial_rows,_ in trials for row in trial_rows]
    print('aborted or failed',failures,flush=True)
    print('N',len(rows),'max/median/p95 ms')
    for i,label in enumerate(['schedule','start','1s','2s','3s','RTT','uncertainty','abs offset','mapping range','poll jitter p95','peak jitter']):
        print(label,summary([abs(r[i]) for r in rows]))
    print('load ticks min/max',min(r[12] for r in rows),max(r[12] for r in rows))
    output=[r[11] for r in rows if r[11] is not None]
    print('valid output timestamp estimates',len(output),summary(list(map(abs,output))) if output else 'unavailable')
    print('absolute drift 0-3s',summary([abs(r[4]-r[1]) for r in rows]))
    for i in range(5):
        print('spread',i,summary([s[i] for _,s in trials]))
    assert not failures
    assert max(max(s) for _,s in trials)<=50


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--loaded',action='store_true')
    args=parser.parse_args()
    asyncio.run(main(args.smoke,args.loaded))
