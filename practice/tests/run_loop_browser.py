# SPDX-License-Identifier: Apache-2.0
"""Muted realtime loop checks on smooth 30 s blocks and public score only."""
import argparse
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

# Observe the final node in parallel, without feeding anything back into it.
# Only store edge frame numbers, never retain samples. Test harness only.
WATCH = """
window.traceAB={starts:[],edges:[],live:0,max:0,dsp:0,peakDSP:0,created:0};
const ab=window.traceAB;
const {connect,disconnect}=AudioNode.prototype;
const active=new WeakSet();
let tap,output;
window.attachMeter=async()=>{
  const context=output.context;
  await context.audioWorklet.addModule('./tests/loop-meter.js');
  tap=new AudioWorkletNode(context,'loop-meter');
  tap.port.onmessage=({data})=>{
    if(ab.edges.length)ab.edges.at(-1)[1]=data.previous;
    ab.edges.push([data.first,null]);
  };
  connect.call(output,tap);
  connect.call(tap,context.destination);
};
AudioNode.prototype.connect=function(dest,...rest) {
  const result=connect.call(this,dest,...rest);
  if(dest===this.context.destination &&
      (this instanceof ChannelMergerNode || this instanceof AudioWorkletNode)){
    output=this;
    if(this instanceof AudioWorkletNode){
      ab.created++;ab.peakDSP=Math.max(ab.peakDSP,++ab.dsp);
    }
    if(tap)connect.call(this,tap);
    active.add(this);
  }
  return result;
};
AudioNode.prototype.disconnect=function(...args) {
  if(active.delete(this)){
    if(this instanceof AudioBufferSourceNode)ab.live--;
    if(this instanceof AudioWorkletNode)ab.dsp--;
    if(tap && args[0]===this.context.destination)disconnect.call(this,tap);
  }
  return disconnect.apply(this,args);
};
const begin=AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start=function(at,offset,...rest){
  ab.starts.push([at,offset,this.playbackRate.value]);
  active.add(this);ab.max=Math.max(ab.max,++ab.live);
  return begin.call(this,at,offset,...rest);
};
"""


def tap_note(page, seconds, touch=False):
    point = page.evaluate("""async seconds=>{
        const {SCORE_MAP}=await import('./src/score-map.js');
        const {groupRect,layoutForNote}=await import('./src/score-layout.js');
        const cue=SCORE_MAP.cues.find(c=>c.start===seconds*SCORE_MAP.sampleRate);
        const sheet=document.querySelector('#score-sheet');
        const count=Number(sheet.dataset.systemCount);
        const group=layoutForNote(0,100,Number(sheet.dataset.layoutWidth),count*130+1);
        const [x,y,w,h]=groupRect({...group,start:Number(sheet.dataset.startSystem),count},cue);
        const img=sheet.querySelector('img');
        return {x:(x+w/2)*img.width,y:(y+h/2)*img.height};
    }""", seconds)
    img=page.locator('#score-sheet img')
    (img.tap if touch else img.click)(position=point)


def check_start(browser, url, fmt):
    page = browser.new_page(viewport=dict(width=1100, height=800), has_touch=True)
    page.add_init_script(WATCH)
    page.goto(url + f'?test={fmt}&parallel=8&buffer=auto&debug=1&dsp=1&demo=old-100th')
    el = page.locator
    start = el('#start')
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)
    if fmt == 'm4a':
        el('#rehearsal-panel summary').tap()
        el('#tempo-percent').select_option('125')
        el('#pitch-steps').select_option('3')
        el('#rehearsal-panel summary').tap()
    expect(el('#loop-tools')).to_be_hidden()
    expect(el('#loop-panel')).to_be_hidden()
    for t in (2,4,5):
        tap_note(page,t,touch=True)
    expect(el('#loop-b')).to_have_value('5')
    tap_note(page,5,touch=True)
    expect(el('#score-markB')).to_be_hidden()
    tap_note(page,2,touch=True)
    expect(el('#score-markA')).to_be_hidden()
    tap_note(page,5,touch=True)
    tap_note(page, 4, touch=True)
    expect(el('#score-markA')).to_be_visible()
    expect(el('#progress')).to_have_value('4')
    expect(el('#loop-toggle')).to_have_attribute('aria-pressed','false')
    assert page.evaluate('traceAB.starts.length') == 0
    start.tap()
    expect(start).to_have_attribute('data-state','playing',timeout=30000)
    first = page.evaluate('traceAB.starts.slice(0,16)')
    assert len(first)==16 and all(row[1]==4 for row in first), first
    page.wait_for_function("document.querySelector('#progress').valueAsNumber > 5", timeout=10000)
    tap_note(page,2,touch=True)
    expect(start).to_have_attribute('data-state','playing',timeout=30000)
    expect(el('#loop-a')).to_have_value('4')
    page.wait_for_function('traceAB.starts.some(row=>row[1]===2)')
    el('#stop').tap()
    expect(start).to_have_attribute('data-state','ready',timeout=60000)
    expect(start).to_be_enabled()
    tap_note(page,5,touch=True)
    expect(el('#score-markB')).to_be_visible()
    start.tap()
    expect(start).to_have_attribute('data-state','playing',timeout=30000)
    el('#pause').tap()
    expect(start).to_have_attribute('data-state','paused')
    el('#stop').tap()
    count = page.evaluate('traceAB.starts.length')
    expect(start).to_have_attribute('data-state','ready',timeout=60000)
    expect(start).to_be_enabled()
    assert page.evaluate('traceAB.starts.length') == count
    expect(el('#loop-a')).to_have_value('4')
    expect(el('#loop-b')).to_have_value('5')
    expect(el('#loop-toggle')).to_have_attribute('aria-pressed','true')
    page.close()
    print('PASS touch A only', fmt)


def check(browser, url, fmt, dsp, demo):
    page = browser.new_page(viewport=dict(width=1100, height=800))
    page.add_init_script(WATCH)
    page.goto(url + f'?test={fmt}&parallel=8&buffer=auto&debug=1&dsp=1'
              + ('&demo=old-100th' if demo else ''))
    el = page.locator
    start = el('#start')
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)
    el('#diagnostics summary').click()
    if not demo:
        page.evaluate('attachMeter()')
    if dsp:
        el('#rehearsal-panel summary').click()
        el('#tempo-percent').select_option('125')
        el('#pitch-steps').select_option('3')
        el('#rehearsal-panel summary').click()
    if demo:
        for key, seconds in [('a', 2), ('b', 4)]:
            top = el('#score-sheet').bounding_box()['y']
            assert el('#score-sheet').bounding_box()['y'] == top
            tap_note(page, seconds)
            expect(el('#score-mark'+key.upper())).to_be_visible()
            expect(el('#loop-'+key)).to_have_value(str(seconds))
    else:
        el('#loop-panel summary').click()
        el('#loop-a').fill('4.5')
        el('#loop-b').fill('5.75')
        el('#loop-b').press('Tab')
        el('#loop-panel summary').click()
    expect(el('#loop-toggle')).to_have_attribute('aria-pressed','true')
    assert page.evaluate('traceAB.starts.length') == 0
    if not demo:
        expect(el('#loop-toggle')).to_have_css('background-color','rgb(23, 107, 56)')
        el('#loop-toggle').click()
        expect(el('#loop-toggle')).to_have_attribute('aria-pressed','false')
        el('#loop-toggle').click()
        expect(el('#loop-toggle')).to_have_attribute('aria-pressed','true')
    start.click()
    expect(start).to_have_attribute('data-state','playing',timeout=30000)
    rate = 1.25 if dsp else 1
    if demo:
        # First cue in the range, next cue, then back to A via the actual score UI.
        def cue(low, high):
            page.wait_for_function("""([low,high])=>{
                const pos=+document.querySelector('#progress').value;
                return pos>=low && pos<high && document.querySelector('#start').dataset.state==='playing';
            }""",arg=[low,high],timeout=20000)
            expect(el('#score-highlight')).to_be_visible()
            return el('#score-highlight').get_attribute('style')
        initial = cue(2,2.8)
        for _ in range(3):
            assert cue(3.1,3.9) != initial
            assert cue(2,2.8) == initial
    else:
        page.wait_for_function('traceAB.edges.length>=5',timeout=30000)
    trace = page.evaluate('traceAB')
    starts = trace['starts']
    assert trace['max'] <= 32 and trace['peakDSP'] == int(dsp)
    assert trace['created'] == (len(starts)//(16 if demo else 32) if dsp else 0)
    for i in range(0,len(starts),16):
        batch = starts[i:i+16]
        assert len(batch)==16 and all(s==batch[0] for s in batch)
        assert batch[0][2]==rate
        if demo:
            assert batch[0][1]==2
        elif i%32:
            assert batch[0][1]==0 and abs(batch[0][0]-starts[i-16][0]-.5/rate)<1e-6
        else:
            assert batch[0][1]==4.5
    expect(el('#diagnostic-status')).to_contain_text('underruns 0')
    if not demo:
        edges=trace['edges'][:5]
        gaps=[round((b[0]-a[1]-1)/48,2) for a,b in zip(edges,edges[1:])]
        durations=[round((b-a+1)/48,2) for a,b in edges[:-1]]
        print(fmt,dsp,'output gaps ms',gaps,'sounding ms',durations,'max sources',trace['max'],flush=True)
        assert all(abs(d-1250/rate)<50 for d in durations)
        assert all(g>=100 for g in gaps)
        drift=[round((edge[0]/48000-starts[i*32][0])*1000,2)
               for i,edge in enumerate(edges)]
        print('Onset minus scheduled A (ms)',drift,flush=True)
        assert max(drift)-min(drift)<30
        assert all(abs(d-(2560/48 if dsp else 0))<30 for d in drift)
    else:
        print(fmt,dsp,'score returned three times',flush=True)
    el('#pause').click()
    expect(start).to_have_attribute('data-state','paused')
    if demo:
        tap_note(page, 5)
        expect(start).to_have_attribute('data-state','paused')
        expect(el('#loop-b')).to_have_value('5')
        tap_note(page, 2)
        expect(start).to_have_attribute('data-state','paused')
    else:
        el('#loop-panel summary').click()
        el('#loop-toggle').click()
        expect(start).to_have_attribute('data-state','paused')
        el('#loop-a-here').click()
        assert float(el('#loop-a').input_value())>=0
        el('#loop-clear').click()
        expect(el('#loop-a')).to_have_value('')
    expect(el('#score-markA')).to_be_hidden()
    expect(el('#score-markB')).to_be_hidden()
    el('#pause').click()
    expect(start).to_have_attribute('data-state','playing')
    el('#stop').click()
    page.wait_for_function('traceAB.live===0 && traceAB.dsp===0')
    page.close()


def check_network(browser, url, fmt, dsp):
    page = browser.new_page()
    page.add_init_script(WATCH)
    page.goto(url + f'?test={fmt}&parallel=8&buffer=auto&debug=1&dsp=1')
    el = page.locator
    expect(el('#start')).to_have_attribute('data-state','ready',timeout=60000)
    el('#diagnostics summary').click()
    if dsp:
        el('#rehearsal-panel summary').click()
        el('#tempo-percent').select_option('125')
        el('#pitch-steps').select_option('3')
        el('#rehearsal-panel summary').click()
    el('#loop-panel summary').click()
    el('#loop-a').fill('1')
    el('#loop-b').fill('3')
    el('#loop-b').press('Tab')
    el('#tab-mixer').click()
    el('.track-route').first.select_option('left')
    el('#start').click()
    expect(el('#start')).to_have_attribute('data-state','playing',timeout=15000)
    offline = True

    def block(route):
        if offline:
            route.abort('connectionreset')
        else:
            route.continue_()

    page.route('**/fixtures/**',block)
    page.route('**/connectivity.txt*',block)
    expect(el('#log')).to_contain_text('Network waiting:',timeout=20000)
    offline = False
    expect(el('#log')).to_contain_text('Recovery ready: 1.000 s.',timeout=30000)
    expect(el('.track-route').first).to_have_value('left')
    expect(el('#loop-toggle')).to_have_attribute('aria-pressed','true')
    page.wait_for_function('traceAB.starts.length>=48',timeout=20000)
    assert all(start[1:]==[1,1.25 if dsp else 1] for start in page.evaluate('traceAB.starts'))
    offline = True
    page.wait_for_function("""()=>document.querySelector('#log').textContent
                           .split('Network waiting:').length>=3""",timeout=20000)
    el('#stop').click()
    offline = False
    count = page.evaluate('traceAB.starts.length')
    page.wait_for_timeout(1800)
    assert page.evaluate('traceAB.starts.length')==count
    assert page.evaluate('traceAB.live===0 && traceAB.dsp===0')
    expect(el('#loop-toggle')).to_have_attribute('aria-pressed','false')
    expect(el('#loop-a')).to_have_value('1')
    print(fmt,dsp,'recovery at A, routing, rewrap and Stop during retry passed',flush=True)
    page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    url=parser.parse_args().url
    assert urlsplit(url).hostname=='127.0.0.1'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--mute-audio'])
        for fmt in ('wav','m4a'):
            check_start(browser,url,fmt)
        for demo in (False,True):
            for fmt in ('wav','m4a'):
                for dsp in (False,True):
                    check(browser,url,fmt,dsp,demo)
        for fmt in ('wav','m4a'):
            check_network(browser,url,fmt,fmt=='m4a')
        browser.close()
