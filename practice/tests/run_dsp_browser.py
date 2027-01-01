"""Local preview only. No speaker or physical latency measurement."""
import argparse
from playwright.sync_api import sync_playwright, expect
from run_bypass_browser import WATCH

RENDER = """
async ([tempo,steps])=>{
 const {prepareBus}=await import('./src/practice-bus.js');
 const c=new OfflineAudioContext(2,48000*12,48000);
 const merger=c.createChannelMerger(2);
 merger.connect(c.destination);
 const bus=await prepareBus(c,{merger,destination:c.destination},tempo,steps);
 const release=bus.connect(()=>{throw Error('processor failed')});
 // Two contiguous five-second tone blocks on 16 aligned mono sources.
 for(let block=0;block<2;block++) {
   const b=c.createBuffer(1,240000,48000), data=b.getChannelData(0);
   for(let i=0;i<data.length;i++) data[i]=Math.sin(2*Math.PI*i*440/48000)/16;
   for(let k=0;k<16;k++) {
     const s=c.createBufferSource();
     s.buffer=b;
     s.playbackRate.value=bus.rate;
     s.connect(merger,0,k%2);
     s.start(block*5/bus.rate);
   }
 }
 const result=await c.startRendering();
 const a=result.getChannelData(0),b=result.getChannelData(1);
 let count=0,jump=0,diff=0,lowest=1;
 const mid=Math.round(240000/bus.rate)+2560;
 for(let i=mid-48000;i<mid+48000;i++) {
   if(a[i-1]<=0 && a[i]>0) count++;
   jump=Math.max(jump,Math.abs(a[i]-a[i-1]));
   diff=Math.max(diff,Math.abs(a[i]-b[i]));
   if((i-mid)%480===0) {
     let sum=0;
     for(let j=0;j<480;j++) sum+=a[i+j]**2;
     lowest=Math.min(lowest,Math.sqrt(sum/480));
   }
 }
 return [count/2,jump,diff,lowest,a.findIndex(x=>Math.abs(x)>0.001)];
}
"""

def run(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        render = browser.new_page()
        render.goto(url.split('blocks.html')[0]+'connectivity.txt')
        for speed, steps in [(50,0),(125,0),(100,-6),(100,6),(50,6),(125,-6)]:
            result = render.evaluate(RENDER,[speed,steps])
            print(speed,steps,result,flush=True)
            hz,jump,diff,rms,onset = result
            assert abs(hz-440*2**(steps/12))<2 and diff<1e-6
            assert jump<0.08 and rms>0.1 and abs(onset-2560)<100
        render.close()
        for fmt,tempo,steps in [('m4a',50,6),('wav',125,-6)]:
            p=browser.new_page()
            p.add_init_script(WATCH)
            p.on('pageerror',lambda exc: print('page error',exc))
            p.goto(url+'?dsp=1&demo=old-100th&debug=1&parallel=8&buffer=auto&test='+fmt)
            el=p.locator
            start=el('#start')
            expect(start).to_have_attribute('data-state','ready',timeout=60000)
            el('#diagnostics summary').click()
            el('#rehearsal-panel summary').click()
            el('#tempo-percent').select_option(str(tempo))
            el('#pitch-steps').select_option(str(steps))
            expect(el('#score-tempo')).to_contain_text(str(120*tempo//100)+' BPM')
            start.click()
            expect(start).to_have_attribute('data-state','playing',timeout=10000)
            expect(el('#normal-speed')).to_be_disabled()
            p.wait_for_timeout(4200)
            g=p.evaluate('graph')
            pos=el('#progress').evaluate('el=>Number(el.value)')
            print(fmt,tempo,steps,pos,g['processors'],g['modules'],flush=True)
            assert g['processors']==1 and len(g['rates'])>=32 and set(g['rates'])=={tempo/100}
            assert abs(pos-4*tempo/100)<0.55
            el('#pause').click()
            expect(start).to_have_attribute('data-state','paused')
            el('#progress').evaluate("""el=>{el.value=43;el.dispatchEvent(new Event('change'))}""")
            expect(el('#log')).to_contain_text('Seek ready: 43.000 s.',timeout=30000)
            expect(el('#score-highlight')).to_be_visible()
            el('#pause').click()
            expect(start).to_have_attribute('data-state','ended',timeout=22000)
            el('#normal-speed').click()
            expect(el('#tempo-percent')).to_have_value('100')
            expect(el('#pitch-steps')).to_have_value('0')
            expect(el('#score-tempo')).to_contain_text('120 BPM')
            expect(start).to_be_enabled(timeout=30000)
            start.click()
            expect(start).to_have_attribute('data-state','ready',timeout=60000)
            p.evaluate('graph.rates=[]')
            start.click()
            expect(start).to_have_attribute('data-state','playing')
            after=p.evaluate('graph')
            assert after['processors']==2 and after['direct']>=3 and set(after['rates'])=={1}
            el('#stop').click()
            p.close()
            print(fmt,'pause, seek, drain, reset and bypass passed')
        browser.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    run(parser.parse_args().url)
