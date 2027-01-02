import test from 'node:test';
import assert from 'node:assert/strict';
import {TrackOutputRouter} from '../src/track-output-router.js';

function fakeContext(channels=2) {
  const nodes=[];
  const node=()=>{
    const n={connections:[],connect(target,output=0,input=0){this.connections.push({target,output,input});},
      disconnect(){this.connections=[];}};
    nodes.push(n);return n;
  };
  const context={state:'suspended',currentTime:0,destination:{channelCount:channels},
    createGain(){const n=node();n.gain={value:1,calls:[],setValueAtTime(v,t){this.value=v;this.calls.push(['set',v,t]);},
      cancelScheduledValues(t){this.calls.push(['cancel',t]);},
      linearRampToValueAtTime(v,t){this.value=v;this.calls.push(['linear',v,t]);},setTargetAtTime(v,t,tau){this.value=v;this.calls.push(['target',v,t,tau]);}};return n;},
    createChannelMerger(n){assert.equal(n,2);return node();}};
  return {context,nodes};
}
test('stereo graph uses one merger, centre unity, exclusive left/right and independent levels',()=>{
  const {context,nodes}=fakeContext(), gains=[context.createGain(),context.createGain()];
  gains[0].gain.value=.25;gains[1].gain.value=.4;
  const router=new TrackOutputRouter(context,gains);
  assert.equal(router.stereo,true);
  assert.equal(nodes.length,7); // 2 existing gains + 4 branch gains + 1 merger.
  assert.deepEqual(router.routes,['centre','centre']);
  const {left,right}=router.branches[0];
  assert.equal(left.gain.value,1);assert.equal(right.gain.value,1);
  assert.deepEqual(gains[0].connections.map(x=>x.target),[left,right]);
  assert.deepEqual(left.connections,[{target:router.merger,output:0,input:0}]);
  assert.deepEqual(right.connections,[{target:router.merger,output:0,input:1}]);
  assert.deepEqual(router.merger.connections.map(x=>x.target),[context.destination]);
  router.setRoute(0,'left');assert.equal(left.gain.value,1);assert.equal(right.gain.value,0);
  assert.equal(gains[0].gain.value,.25);assert.equal(gains[1].gain.value,.4);
  router.setRoute(1,'right');assert.equal(router.branches[1].left.gain.value,0);
  assert.equal(router.branches[1].right.gain.value,1);
  context.state='running';context.currentTime=2;
  router.setRoute(0,'right');
  assert.deepEqual(left.gain.calls.at(-1),['linear',0,2.005]);
  assert.deepEqual(right.gain.calls.at(-1),['linear',1,2.005]);
  assert.throws(()=>router.setRoute(0,'invalid'),RangeError);
  assert.throws(()=>router.setRoute(-1,'left'),RangeError);
  router.dispose();assert.ok(nodes.every(n=>n.connections.length===0));
});
test('explicit mono output preserves direct gain path and rejects hard routing',()=>{
  const {context,nodes}=fakeContext(1), gains=[context.createGain()];
  const router=new TrackOutputRouter(context,gains);
  assert.equal(router.stereo,false);assert.equal(nodes.length,1);
  assert.deepEqual(gains[0].connections.map(x=>x.target),[context.destination]);
  assert.throws(()=>router.setRoute(0,'left'),/unavailable/);
  assert.deepEqual(router.routes,['centre']);
  router.dispose();assert.equal(gains[0].connections.length,0);
});

test('continuous pan preserves centre, fader and bounded ramped branch gains',()=>{
  const {context}=fakeContext(), gains=[context.createGain(),context.createGain()];
  const router=new TrackOutputRouter(context,gains);
  context.state='running';
  for (const [p,l,r] of [[-.75,1,.25],[.25,.75,1],[1,0,1],[-1,1,0],[0,1,1]]) {
    router.setPan(0,p);
    const {left,right}=router.branches[0];
    assert.deepEqual([left.gain.value,right.gain.value],[l,r]);
    assert.equal(router.branches[1].left.gain.value,1);
    assert.equal(gains[0].gain.value,1);
  }
  for (const value of [NaN,Infinity,1.01,-2]) assert.throws(()=>router.setPan(0,value));
});
