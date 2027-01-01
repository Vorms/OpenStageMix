import test from 'node:test';
import assert from 'node:assert/strict';
import {SCORE_MAP} from '../src/score-map.js';
import {cueAt,cueAtPoint,scoreDemoRequested,scoreDemoFetcher,matchesScoreDemo,ScoreActivity} from '../src/score-timing.js';

test('exact frame map: contiguous intervals, two pages, no marker in padding',()=>{
  assert.equal(SCORE_MAP.cues.length,32);
  let end=0;
  for(const cue of SCORE_MAP.cues){
    assert.equal(cue.start,end);
    assert.ok(cue.end>cue.start);
    assert.equal(cueAt(cue.start/48000),cue);
    assert.equal(cueAt((cue.end-1)/48000),cue);
    const [x,y,w,h]=cue.rect;
    assert.ok(x>=0&&y>=0&&x+w<=1&&y+h<=1);
    end=cue.end;
  }
  assert.equal(end,48*48000);
  assert.equal(cueAt(23.999).page,0);
  assert.equal(cueAt(24).page,1);
  for(const t of [-1,48,49,50,NaN,Infinity])assert.equal(cueAt(t),null);
});
test('isolated demo paths and strict manifest association',async()=>{
  assert.equal(scoreDemoRequested('?demo=old-100th'),true);
  for(const q of ['', '?demo=old-100th&demo=old-100th','?demo=private'])assert.equal(scoreDemoRequested(q),false);
  const f=scoreDemoFetcher((path,options)=>({path,options}));
  assert.equal(f('./fixtures/blocks-m4a/probe.m4a').path,'./fixtures/score-demo/blocks-m4a/probe.m4a');
  assert.equal(f('./fixtures/blocks/manifest.json').path,'./fixtures/score-demo/blocks/manifest.json');
  assert.equal(f('./api/diagnostics').path,'./api/diagnostics');
  const seconds=SCORE_MAP.sourceFrames/SCORE_MAP.sampleRate;
  const manifest={blockCount:10,sourceSeconds:seconds,playedSeconds:seconds,tracks:[
    ...['melody.wav','octave.wav','click.wav'].map(sourceFilename=>({sourceFilename,silent:false})),
    ...Array.from({length:13},()=>({silent:true}))]};
  assert.equal(matchesScoreDemo(manifest),true);
  assert.equal(matchesScoreDemo({...manifest,sourceSeconds:600}),false);
  assert.equal(matchesScoreDemo({...manifest,tracks:[]}),false);
  assert.equal(matchesScoreDemo(null),false);
});
test('score activity counters survive bounded event retention and reject private strings',()=>{
  const log=new ScoreActivity();
  for(let i=0;i<100;i++)log.record('zoom',1,125,i);
  log.record('private',1,100,1);
  log.record('open',1,100,NaN);
  const snapshot=log.snapshot();
  assert.equal(snapshot.events.length,64);
  assert.equal(snapshot.counts.zoom,100);
  assert.equal(snapshot.dropped,36);
  assert.equal(snapshot.counts.open,0);
  log.reset();
  assert.equal(log.snapshot().events.length,0);
  assert.equal(snapshot.events.length,64);
});

test('point hit testing maps each rectangle center only on its own page and rejects whitespace',()=>{
  for(const cue of SCORE_MAP.cues){
    const [x,y,w,h]=cue.rect;
    assert.equal(cueAtPoint(cue.page,x+w/2,y+h/2),cue);
  }
  for(const args of [[0,0,0],[1,.99,.99],[2,.2,.4],[0,NaN,.4],[0,-1,.5]])
    assert.equal(cueAtPoint(...args),null);
  const log=new ScoreActivity();
  log.record('seek',2,75,26);log.record('zoom',1,90,2);
  assert.equal(log.snapshot().counts.seek,1);
  assert.equal(log.snapshot().events[0].seconds,26);
});
