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
const start=AudioBufferSourceNode.prototype.start,stop=AudioBufferSourceNode.prototype.stop;
AudioBufferSourceNode.prototype.stop=function(...a){stops++;return stop.apply(this,a)};
AudioBufferSourceNode.prototype.start=function(at,offset,...a){
  const c=this.context;
  const mapped=performance.now()+1000*(at-c.currentTime);
  if(!starts.length){
    const timer=setInterval(()=>{
      const dt=c.currentTime-at;
      if(dt>=errors.length){
        const m=JSON.parse(document.querySelector('[data-timing]').dataset.timing);
        errors.push(performance.now()+m.offset-m.target-dt*1000);
        if(errors.length===4)clearInterval(timer);
      }
    },5);
  }
  starts.push({at,offset,mapped,rate:this.playbackRate.value});
  return start.call(this,at,offset,...a);
};
"""

async def trial(browser,files,song,fmt,n,dsp,mode='normal'):
    tempo,pitch=(90,2) if dsp else (100,0)
    group=Session(n,settings(song,fmt,300000,tempo,pitch))
    server=GroupServer(group,files)
    Thread(target=server.serve_forever,daemon=True).start()
    pages=[]
    async def join(i):
        p=await browser.new_page()
        pages.append(p)
        await p.add_init_script('window.delay='+str(i%4)+';'+WATCH)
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
            timing,starts,errors=await p.evaluate("""()=>[
              JSON.parse(document.querySelector('[data-timing]').dataset.timing),starts,errors]""")
            assert len(starts)>=16 and all(s['at']==starts[0]['at'] and s['offset']==1.25
                 and abs(s['rate']-tempo/100)<1e-5 for s in starts[:16])
            rows.append([starts[0]['mapped']+timing['offset']-group.target,*errors,
                         timing['rtt'],timing['uncertainty'],timing['offset']])
        await controller.locator('#group-stop').click()
        await expect(other.locator('#group-state')).to_have_text('Stopped locally')
        spread=[max(col)-min(col) for col in list(zip(*rows))[:5]]
        print(fmt,n,tempo,'spread ms at schedule, 0/1/2/3s',*[round(v,3) for v in spread],flush=True)
        return rows,spread
    except Exception:
        for p in pages:
            if not p.is_closed():
                print(await p.locator('#group-state').all_text_contents(),await p.locator('#status').all_text_contents())
        raise
    finally:
        for p in pages:
            await p.close()
        server.shutdown()
        server.server_close()


def summary(values):
    return [round(v,3) for v in (max(values),statistics.median(values),
            sorted(values)[math.ceil(.95*len(values))-1])]


async def main(smoke):
    trials=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',args=['--mute-audio'])
        print('Chrome',b.version,flush=True)
        for fmt in (['wav'] if smoke else ['wav','m4a']):
            with TemporaryDirectory() as tmp:
                files,song=fixtures(Path(tmp),fmt)
                for n in ([2] if smoke else [2,5,8]):
                    for dsp in [False,True]:
                        trials.append(await trial(b,files,song,fmt,n,dsp))
                if fmt=='wav':
                    for mode in ['late','loseAck','disconnect']:
                        await trial(b,files,song,fmt,2,False,mode)
        await b.close()
    rows=[row for trial_rows,_ in trials for row in trial_rows]
    print('N',len(rows),'max/median/p95 ms')
    for i,label in enumerate(['schedule','start','1s','2s','3s','RTT','uncertainty','abs offset']):
        print(label,summary([abs(r[i]) for r in rows]))
    print('absolute drift 0-3s',summary([abs(r[4]-r[1]) for r in rows]))
    for i in range(5):
        print('spread',i,summary([s[i] for _,s in trials]))
    assert max(max(s) for _,s in trials)<=50


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke',action='store_true')
    asyncio.run(main(parser.parse_args().smoke))
