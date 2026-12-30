import test from 'node:test';
import assert from 'node:assert/strict';
import {ScoreViewer} from '../src/score-viewer.js';
import {readFile} from 'node:fs/promises';

function fixture() {
  const element = () => ({
    hidden: false, style: {}, setAttribute(k,v){this[k]=v;},
    replaceChildren(child){this.child=child;},
    classList:{toggle(name,value){this[name]=value;}}
  });
  const ui = Object.fromEntries(['panel','previous','next','zoomOut',
    'zoomIn','page','zoom','retry','status','viewport','sheet','imageSlot','highlight','follow','followLabel','description'].map(key=>[key,element()]));
  ui.panel.hidden=true;
  const images=[];
  const viewer = new ScoreViewer(ui,()=>{const img=element();images.push(img);return img;});
  return {ui,images,viewer};
}
test('viewer loads when selected; navigation is bounded, loading only selected page',()=>{
  const {ui,images,viewer}=fixture();
  assert.equal(images.length,0);
  assert.equal(viewer.visible,false);
  viewer.setVisible(true);
  assert.equal(ui.panel.hidden,false);
  assert.equal(images.length,1);
  assert.match(images[0].src,/page-1.png$/);
  assert.equal(ui.previous.disabled,true);
  images[0].onload();
  assert.equal(images[0].hidden,false);
  ui.next.onclick();
  assert.equal(images.length,2);
  assert.match(images[1].src,/page-2.png$/);
  assert.equal(ui.next.disabled,true);
  ui.next.onclick();
  assert.equal(images.length,2);
  viewer.setVisible(false);
  ui.previous.onclick(); // inaccessible while hidden
  viewer.setVisible(true);
  assert.equal(images.length,2);
  assert.equal(ui.page.textContent,'Page 2 / 2');
});
test('score zoom is bounded and does not reload the page',()=>{
  const {ui,images,viewer}=fixture();
  viewer.setVisible(true);
  images[0].onload();
  for(let i=0;i<10;i++)ui.zoomIn.onclick();
  assert.equal(ui.zoom.textContent,'200%');
  assert.equal(ui.sheet.style.width,'200%');
  assert.equal(ui.zoomIn.disabled,true);
  for(let i=0;i<10;i++)ui.zoomOut.onclick();
  assert.equal(ui.zoom.textContent,'100%');
  assert.equal(images.length,1);
});
test('stale loads cannot overwrite newer page state; retry after failure',()=>{
  const {ui,images,viewer}=fixture();
  viewer.setVisible(true);
  ui.next.onclick();
  images[0].onload();
  assert.match(ui.status.textContent,/Loading/);
  images[1].onerror();
  assert.equal(ui.retry.hidden,false);
  assert.match(ui.status.textContent,/unavailable/);
  ui.retry.onclick();
  assert.equal(images.length,3);
  assert.equal(images[1].src,images[2].src);
  images[1].onerror();
  images[2].onload();
  assert.equal(ui.status.textContent,'');
  assert.equal(ui.retry.hidden,true);
});
test('bundled PDF and raster assets are local, bounded, matching two pages',async()=>{
  const pdf=await readFile(new URL('../examples/score/old-100th.pdf',import.meta.url));
  assert.equal(pdf.subarray(0,4).toString(),'%PDF');
  for(let page=1;page<=2;page++){
    const png=await readFile(new URL(`../examples/score/page-${page}.png`,import.meta.url));
    assert.equal(png.subarray(1,4).toString(),'PNG');
    assert.equal(png.readUInt32BE(16),1440);
    assert.equal(png.readUInt32BE(20),840);
    assert.ok(png.length<100*1024);
  }
});

test('follow uses read-only playback position, pauses, seeks and padding',()=>{
  const {ui,images,viewer}=fixture();
  viewer.associate(true);viewer.update(0);
  assert.equal(images.length,0);
  viewer.setVisible(true);images[0].onload();
  assert.equal(ui.highlight.hidden,false);
  const first=ui.highlight.style.left;
  viewer.update(2.1);
  assert.notEqual(ui.highlight.style.left,first);
  const held=ui.highlight.style.left;
  viewer.update(2.1);
  assert.equal(ui.highlight.style.left,held);
  viewer.update(24);
  assert.match(images[1].src,/page-2.png$/);
  images[1].onload();
  assert.equal(ui.highlight.hidden,false);
  viewer.update(5);
  assert.match(images[2].src,/page-1.png$/);
  images[2].onload();
  viewer.update(48);
  assert.equal(ui.highlight.hidden,true);
  ui.follow.checked=false;ui.follow.onchange();ui.next.onclick();
  assert.equal(ui.page.textContent,'Page 2 / 2');
  viewer.update(0);
  assert.equal(ui.page.textContent,'Page 2 / 2');
});

test('hidden viewer catches up to current cue when returning from mixer without loading intermediate pages',()=>{
  const {ui,images,viewer}=fixture();
  viewer.associate(true);viewer.setVisible(true);images[0].onload();
  viewer.zoom(1);
  viewer.setVisible(false);viewer.update(25);viewer.update(27);
  assert.equal(images.length,1);
  viewer.setVisible(true);assert.equal(images.length,2);images[1].onload();
  assert.equal(ui.page.textContent,'Page 2 / 2');
  assert.equal(ui.zoom.textContent,'125%');
  assert.equal(ui.highlight.hidden,false);
  viewer.setVisible(false);viewer.setVisible(true);
  assert.equal(images.length,2);
});
