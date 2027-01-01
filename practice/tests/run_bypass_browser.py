"""Assert direct stereo playback in a fresh Chromium page, without profiling audio samples."""
import argparse
from playwright.sync_api import sync_playwright, expect

WATCH = """
window.graph = {guards:0, processors:0, modules:0, direct:0, rates:[]};
const connect = AudioNode.prototype.connect;
AudioNode.prototype.connect = function(dest,...args) {
  if (dest instanceof GainNode && this instanceof ChannelMergerNode) graph.direct++;
  if (this instanceof AudioWorkletNode && dest === this.context.destination) graph.guards++;
  if (this instanceof ChannelMergerNode && dest instanceof AudioWorkletNode) graph.processors++;
  return connect.call(this,dest,...args);
};
const start = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function(...args) {
  graph.rates.push(this.playbackRate.value);
  return start.apply(this,args);
};
if (window.Worklet) {
  const load = Worklet.prototype.addModule;
  Worklet.prototype.addModule = function(...args) {
    graph.modules++;
    return load.apply(this,args);
  };
}
"""
def check(page):
    expect(page.locator('#start')).to_have_attribute('data-state','ready',timeout=60000)
    page.locator('#start').click()
    expect(page.locator('#start')).to_have_attribute('data-state','playing')
    graph = page.evaluate('graph')
    assert graph['direct'] == 1 and graph['guards'] == graph['modules'] == 1 and not graph['processors'], graph
    assert len(graph['rates']) >= 16 and set(graph['rates']) == {1}, graph
    page.locator('#stop').click()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True,help='Loopback blocks.html without query')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        for fmt in ('m4a','wav'):
            page = browser.new_page()
            page.add_init_script(WATCH)
            paths = []
            page.on('request',lambda req: paths.append(req.url))
            page.goto(args.url+'?test='+fmt+'&buffer=auto&parallel=8')
            check(page)
            assert not any('shift-worklet' in path or 'pitch' in path for path in paths)
            print(fmt, 'direct merger, unity rate, no DSP loaded')
            page.close()
        browser.close()
