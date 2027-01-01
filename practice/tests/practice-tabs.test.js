import test from 'node:test';
import assert from 'node:assert/strict';
import {PracticeTabs} from '../src/practice-tabs.js';

function fixture(linked=true){
  const element=()=>({hidden:false,attributes:{},setAttribute(k,v){this.attributes[k]=v;},
    classList:{toggle(k,v){this[k]=v;}},focus(){this.focused=true;}});
  const ui=Object.fromEntries(['scoreTab','mixerTab','mixerPanel','main','expand'].map(k=>[k,element()]));
  const calls=[];
  const score={setVisible(value){calls.push(value);}};
  const screen={fullscreenElement:null,addEventListener(name,fn){this[name]=fn;}};
  return {ui,score,screen,calls,tabs:new PracticeTabs(ui,linked?score:null,screen)};
}
test('linked score selected by default; mixer retained; ARIA and keyboard navigation',()=>{
  const {ui,calls,tabs}=fixture();
  assert.deepEqual(calls,[true]);
  assert.equal(ui.mixerPanel.hidden,true);
  assert.equal(ui.scoreTab.attributes['aria-selected'],'true');
  const mixerControl={value:.47};ui.mixerPanel.control=mixerControl;
  ui.mixerTab.onclick();
  assert.equal(ui.mixerPanel.hidden,false);
  assert.equal(ui.scoreTab.tabIndex,-1);
  assert.equal(ui.mixerTab.tabIndex,0);
  ui.mixerTab.onkeydown({key:'ArrowLeft',preventDefault(){}});
  assert.equal(ui.scoreTab.focused,true);
  assert.deepEqual(calls,[true,false,true]);
  assert.equal(ui.mixerPanel.control,mixerControl);
  assert.equal(mixerControl.value,.47);
  tabs.select('score');
  assert.equal(calls.length,3);
});
test('fullscreen falls back to expanded layout without browser API',async()=>{
  const {ui,tabs}=fixture();
  await tabs.toggleExpanded();
  assert.equal(ui.main.classList.expanded,true);
  assert.equal(ui.expand.attributes['aria-pressed'],'true');
  await tabs.toggleExpanded();
  assert.equal(ui.main.classList.expanded,false);
});
test('native fullscreen and browser escape keep expansion state correct',async()=>{
  const {ui,tabs,screen}=fixture();
  ui.main.requestFullscreen=async()=>{screen.fullscreenElement=ui.main;};
  screen.exitFullscreen=async()=>{screen.fullscreenElement=null;};
  await tabs.toggleExpanded();
  assert.equal(ui.expand.textContent,'Exit full screen');
  screen.fullscreenElement=null;screen.fullscreenchange();
  assert.equal(ui.expand.attributes['aria-pressed'],'false');
  ui.main.requestFullscreen=async()=>{throw Error('blocked');};
  await tabs.toggleExpanded();
  assert.equal(ui.expand.textContent,'Exit expanded view');
});

test('unlinked mixer rejects keyboard and direct score selection, including after detach',()=>{
  const {tabs,ui,score,calls}=fixture(false);
  assert.equal(ui.mixerPanel.hidden,false);
  assert.equal(ui.scoreTab.hidden,true);
  ui.mixerTab.onkeydown({key:'Home'});
  tabs.select('score');
  assert.equal(tabs.active,'mixer');
  assert.equal(ui.scoreTab.focused,undefined);
  tabs.setScore(score);
  assert.equal(ui.scoreTab.hidden,false);
  assert.equal(tabs.active,'score');
  tabs.setScore(null);
  ui.scoreTab.onclick();
  assert.equal(ui.scoreTab.hidden,true);
  assert.equal(ui.mixerTab.tabIndex,0);
  assert.equal(ui.mixerTab.attributes['aria-selected'],'true');
  assert.deepEqual(calls,[true,false]);
});
