"""Loopback-only synthetic output checks in Chrome."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
from playwright.sync_api import sync_playwright

CHECK = """async () => {
  const {createOutput}=await import('./src/master.js');
  const {SampleGuard}=await import('./src/sample-guard.js');
  const results=[];
  for(const channels of [1,2]){
    for(const rate of [44100,48000]){
      const ctx=new OfflineAudioContext(channels,rate,rate);
      const output=await createOutput(ctx,true,()=>{throw Error('guard fault')});
      if(output.input.gain.value!==1)throw Error('prepared level');
      const src=ctx.createBufferSource();
      src.buffer=ctx.createBuffer(channels,rate,rate);
      for(let c=0;c<channels;c++){
        const data=src.buffer.getChannelData(c);
        data[0]=.25;
        data[127]=-.125;
        data.fill(c?-1:2,128);
      }
      src.connect(output.input);
      src.start();
      const start=performance.now();
      const result=await ctx.startRendering();
      results.push([channels,rate,performance.now()-start]);
      for(let c=0;c<channels;c++){
        const data=result.getChannelData(c);
        if(data[0]!==.25||data[127]!==-.125||data.slice(1,127).some(Boolean)||
            data.subarray(128).some(x=>Math.abs(x-(c?-.5:1)*10**(-.1))>1e-6))
          throw Error('render mismatch '+channels+' '+rate+' '+data[128]);
      }
      output.dispose();
    }
  }
  const g=new SampleGuard(48000);
  const pair=()=>[new Float32Array(128),new Float32Array(128)];
  const input=pair(),out=pair(),times=[];
  input[0].fill(2);input[1].fill(-1);
  for(let j=-100;j<1000;j++){
    const start=performance.now();
    for(let i=0;i<64;i++){g.render(input,out);if(g.frames>=2400)g.clearMeters()}
    if(j>=0)times.push((performance.now()-start)*1000/64);
  }
  times.sort((a,b)=>a-b);
  return {renders_ms:results,batch_us_per_quantum_p99:times[989]};
}"""

def check_activation(browser, url, root):
    # Only use a freshly generated synthetic bundle.
    report = root / 'audio-analysis.json'
    bundle = json.loads(report.read_bytes())['bundle_sha256']
    pin = dict(bundle=bundle, analysis=sha256(report.read_bytes()).hexdigest(),
               wav=sha256((root/'blocks/manifest.json').read_bytes()).hexdigest(),
               m4a=sha256((root/'blocks-m4a/manifest.json').read_bytes()).hexdigest())
    for fmt, valid in [('wav', True), ('m4a', True), ('wav', False)]:
        page = browser.new_page()
        if not valid:
            pin['analysis'] = '0'*64

        def html(route):
            response = route.fetch()
            page_text = response.text().replace('name="practice-activation" content=""',
                "name='practice-activation' content='" + json.dumps(pin) + "'")
            route.fulfill(response=response, body=page_text)

        def media(route):
            path = (root / route.request.url.split('/'+bundle+'/')[1]).resolve()
            assert root in path.parents
            route.fulfill(path=path)

        page.route('**/blocks.html?*', html)
        page.route('**/fixtures/'+bundle+'/**', media)
        page.goto(url+'?test='+fmt)
        page.wait_for_function("document.querySelector('#start').dataset.state==='ready'")
        value = page.locator('#master-panel input').input_value()
        assert float(value) == (0 if valid else -30.1), (fmt, value)
        page.locator('#start').click()
        page.wait_for_function("document.querySelector('#master-panel meter').value > -60")
        if valid:
            first = page.locator('.channel-level input').first
            first.evaluate("(el)=>{el.value=1;el.dispatchEvent(new Event('input'))}")
            page.wait_for_function("document.querySelector('#guard-status').textContent.includes('LIMIT')")
            page.locator('.channel-level button').first.click()
            assert float(first.input_value()) == .5
            page.locator('#master-panel input').evaluate(
                "(el)=>{el.value=-60.1;el.dispatchEvent(new Event('input'))}")
            page.wait_for_function("document.querySelector('#master-panel meter').value === -60")
            page.locator('#master-panel button').click()
            assert page.locator('#guard-status').inner_text() == 'Protected'
        page.locator('#stop').click()
        print(fmt, 'verified' if valid else 'corrupted pin', value)
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', required=True)
    parser.add_argument('--synthetic', type=Path)
    args = parser.parse_args()
    assert args.url.startswith('http://127.0.0.1:')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        page = browser.new_page()
        page.goto(args.url.split('blocks.html')[0])
        print(json.dumps(page.evaluate(CHECK)))
        page.goto(args.url+'?test=wav')
        page.wait_for_function("document.querySelector('#start').dataset.state==='ready'")
        assert float(page.locator('#master-panel input').input_value()) == -30.1
        browser.start_tracing(page=page, categories=['audio', 'webaudio',
                              'disabled-by-default-webaudio.audionode', 'disabled-by-default-audio', 'blink'])
        page.click('#start')
        page.wait_for_timeout(3000)
        events = json.loads(browser.stop_tracing())['traceEvents']
        times = sorted(e['dur'] for e in events if e['name']=='AudioWorkletHandler::Process' and e.get('dur'))
        if times:
            print('Handler wall us N/median/p99/max', len(times), times[len(times)//2],
                  times[int(.99*len(times))], times[-1])
        else:
            print('Handler trace unavailable')
        page.close()
        page = browser.new_page()
        page.add_init_script('window.AudioWorkletNode=undefined; window.starts=0; AudioBufferSourceNode.prototype.start=()=>starts++')
        page.goto(args.url+'?test=wav')
        page.wait_for_function("document.querySelector('#guard-status').classList.contains('warning')")
        assert page.evaluate('starts===0 && document.querySelector("#start").disabled')
        print('Missing processor blocked')
        if args.synthetic:
            check_activation(browser, args.url, args.synthetic.resolve())
        browser.close()
