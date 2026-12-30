import test from 'node:test';
import assert from 'node:assert/strict';
import {ScoreViewer,SCORE_ZOOM_KEY} from '../src/score-viewer.js';
import {groupRect,layoutForNote,cueAtGroupPoint,groupAsset} from '../src/score-layout.js';
import {SCORE_MAP} from '../src/score-map.js';
import {readFile} from 'node:fs/promises';

function fixture(options={}) {
  const element = () => ({
    hidden: false, style: {}, setAttribute(k,v){this[k]=v;},
    replaceChildren(child){this.child=child;},
    getBoundingClientRect(){return {left:95,top:45,width:720,height:420};},
    classList:{toggle(name,value){this[name]=value;}}
  });
  const ui = Object.fromEntries(['panel','previous','next','zoomOut',
    'zoomIn','page','zoom','retry','status','viewport','sheet','imageSlot','highlight','follow','followLabel','description','tempo'].map(key=>[key,element()]));
  ui.panel.hidden=true;
  const images=[];
  const events=[];
  const viewer = new ScoreViewer(ui,()=>{const img=element();images.push(img);return img;},(...args)=>events.push(args),options);
  return {ui,images,viewer,events};
}
test('viewer loads when selected; navigation is bounded, loading only selected page',()=>{
  const {ui,images,viewer}=fixture();
  assert.equal(images.length,0);
  assert.equal(viewer.visible,false);
  viewer.setVisible(true);
  assert.equal(ui.panel.hidden,false);
  assert.equal(images.length,1);
  assert.match(images[0].src,/^data:image\/svg\+xml/);
  assert.equal(ui.previous.disabled,true);
  images[0].onload();
  assert.equal(images[0].hidden,false);
  ui.next.onclick();
  assert.equal(images.length,2);
  assert.match(images[1].alt,/lines 3–4/);
  assert.equal(ui.next.disabled,true);
  ui.next.onclick();
  assert.equal(images.length,2);
  viewer.setVisible(false);
  ui.previous.onclick(); // inaccessible while hidden
  viewer.setVisible(true);
  assert.equal(images.length,2);
  assert.equal(ui.page.textContent,'Lines 3–4 / 4');
});
test('score zoom changes system count and reloads only when grouping changes',()=>{
  const {ui,images,viewer}=fixture();
  viewer.setVisible(true);
  images[0].onload();
  for(let i=0;i<10;i++)ui.zoomIn.onclick();
  assert.equal(ui.zoom.textContent,'200%');
  assert.equal(ui.sheet.style.width,'100%');
  assert.equal(ui.zoomIn.disabled,true);
  for(let i=0;i<10;i++)ui.zoomOut.onclick();
  assert.equal(ui.zoom.textContent,'50%');
  assert.equal(ui.sheet.style.width,'100%');
  assert.equal(ui.sheet['data-notes-per-line'],17);
  assert.equal(ui.page.textContent,'Lines 1–2 / 2');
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
  assert.match(images[1].alt,/lines 3–4/);
  images[1].onload();
  assert.equal(ui.highlight.hidden,false);
  viewer.update(5);
  assert.match(images[2].alt,/lines 1–2/);
  images[2].onload();
  viewer.update(48);
  assert.equal(ui.highlight.hidden,true);
  ui.follow.checked=false;ui.follow.onchange();ui.next.onclick();
  assert.equal(ui.page.textContent,'Lines 3–4 / 4');
  viewer.update(0);
  assert.equal(ui.page.textContent,'Lines 3–4 / 4');
});

test('hidden viewer catches up to current cue when returning from mixer without loading intermediate pages',()=>{
  const {ui,images,viewer}=fixture();
  viewer.associate(true);viewer.setVisible(true);images[0].onload();
  viewer.zoom(1);images.at(-1).onload();
  viewer.setVisible(false);viewer.update(25);viewer.update(27);
  assert.equal(images.length,2);
  viewer.setVisible(true);assert.equal(images.length,3);images[2].onload();
  assert.equal(ui.page.textContent,'Lines 4–4 / 6');
  assert.equal(ui.zoom.textContent,'125%');
  assert.equal(ui.highlight.hidden,false);
  viewer.setVisible(false);viewer.setVisible(true);
  assert.equal(images.length,3);
});

test('zoom persists per browser and rejects invalid/blocked storage',()=>{
  const values=new Map();
  const storage={getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value)};
  let f=fixture({storage});
  assert.equal(f.ui.zoom.textContent,'100%');
  f.viewer.setVisible(true);f.viewer.zoom(-1);f.viewer.zoom(-1);
  assert.equal(values.get(SCORE_ZOOM_KEY),'75');
  f=fixture({storage});
  assert.equal(f.ui.zoom.textContent,'75%');
  values.set(SCORE_ZOOM_KEY,'999');
  assert.equal(fixture({storage}).ui.zoom.textContent,'100%');
  const blocked={getItem(){throw Error('denied');},setItem(){throw Error('quota');}};
  f=fixture({storage:blocked});f.viewer.setVisible(true);f.viewer.zoom(-1);
  assert.equal(f.ui.zoom.textContent,'90%');
});
test('touch note routes exact time only for active associated loaded score; whitespace and stale image ignored',()=>{
  const seeks=[];
  const {ui,images,viewer,events}=fixture({onSeek:seconds=>{seeks.push(seconds);return true;}});
  viewer.setVisible(true);
  const [x,y,w,h]=groupRect(viewer.group,SCORE_MAP.cues[1]);
  const event={clientX:95+(x+w/2)*720,clientY:45+(y+h/2)*420}; // second note center, including image offset
  images[0].onload();
  viewer.setSeekEnabled(true);images[0].onclick(event);
  assert.deepEqual(seeks,[]); // unrelated score
  viewer.associate(true);
  viewer.setSeekEnabled(false);images[0].onclick(event);assert.deepEqual(seeks,[]);
  viewer.setSeekEnabled(true);
  images[0].onclick({clientX:96,clientY:46});assert.deepEqual(seeks,[]);
  images[0].onclick(event);
  assert.deepEqual(seeks,[2]);
  assert.deepEqual(events.at(-1),['seek',1,100,2]);
  viewer.update(24);images[0].onclick(event);assert.equal(seeks.length,1);
  images[1].onload();images[1].onclick(event);
  assert.deepEqual(seeks,[2,26]);
  viewer.setVisible(false);images[1].onclick(event);assert.equal(seeks.length,2);
});

test('zoom out uses all width and fits more notes per staff, with follow after reflow',()=>{
  const {ui,images,viewer}=fixture();
  viewer.associate(true);viewer.setVisible(true);images[0].onload();
  assert.equal(viewer.group.columns,8);
  viewer.update(25);images.at(-1).onload();
  viewer.zoom(-1);viewer.zoom(-1);
  assert.equal(viewer.group.columns,11);
  assert.equal(viewer.group.count,3);
  assert.equal(ui.sheet.style.width,'100%');
  images.at(-1).onload();assert.equal(ui.highlight.hidden,false);
  viewer.zoom(-1);assert.equal(viewer.group.columns,17);
  images.at(-1).onload();assert.equal(ui.highlight.hidden,false);
  viewer.update(0);assert.equal(ui.highlight.hidden,false);
});

test('resize preserves active note and recalculates columns using measured width',()=>{
  let size={width:720,height:300};
  const {viewer,images,ui}=fixture({measure:()=>size});
  viewer.associate(true);viewer.setVisible(true);images.at(-1).onload();
  viewer.update(25);images.at(-1).onload();
  size={width:1100,height:500};viewer.resize();images.at(-1).onload();
  assert.equal(viewer.group.width,1100);
  assert.ok(viewer.group.columns>8);
  assert.equal(ui.highlight.hidden,false);
  const count=images.length;viewer.resize();assert.equal(images.length,count);
});

test('all layouts retain exact note hit coordinates and width across zoom',()=>{
  for(const width of [320,720,1100]){
    let previous=Infinity;
    for(const zoom of [50,75,90,100,125,150,200]){
      for(let i=0;i<32;i++){
        const group=layoutForNote(i,zoom,width,350);
        assert.equal(group.width,width);
        assert.ok(group.columns<=previous);
        assert.ok(groupRect(group,SCORE_MAP.cues[i]));
        const svg=decodeURIComponent(groupAsset(group).split(',')[1]);
        assert.ok(svg.startsWith('<svg'));
        assert.match(svg,new RegExp('width="'+width+'"'));
        for(const cue of SCORE_MAP.cues){
          const rect=groupRect(group,cue);
          if(!rect)continue;
          const [x,y,w,h]=rect;
          assert.ok(x>=0&&y>=0&&x+w<=1&&y+h<=1);
          assert.equal(cueAtGroupPoint(group,x+w/2,y+h/2),cue);
        }
      }
      previous=layoutForNote(0,zoom,width,350).columns;
    }
  }
});

test('tempo is shown only for the associated fixture',()=>{
  const {viewer,ui}=fixture();
  assert.equal(ui.tempo.hidden,true);
  viewer.associate(true);
  assert.equal(ui.tempo.hidden,false);
  assert.equal(ui.tempo.textContent,'♩ = 120 BPM');
  viewer.associate(false);assert.equal(ui.tempo.hidden,true);
});
