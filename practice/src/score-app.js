// SPDX-License-Identifier: Apache-2.0
import {ScoreViewer} from './score-viewer.js';
import {PracticeTabs} from './practice-tabs.js';

export function mountScoreViewer(onEvent,options) {
  const get = id => document.getElementById(`score-${id}`);
  if (!get('panel')) return null;
  const score=new ScoreViewer(Object.fromEntries(
    ['panel','previous','next','zoomOut','zoomIn','follow','followLabel',
     'description','tempo','page','zoom','retry','status','viewport','sheet','imageSlot','highlight','markA','markB'].map(key => [key, get(key)])
  ), undefined, onEvent,{...options,measure:()=>{
      const viewport=get('viewport');
      const controls=get('zoom').closest('.score-controls');
      return {width:viewport.clientWidth||720,
        height:Math.max(100,window.innerHeight-controls.getBoundingClientRect().bottom-8)};
    }});
  const byId=id=>document.getElementById(id);
  new PracticeTabs({scoreTab:byId('tab-score'),mixerTab:byId('tab-mixer'),
    mixerPanel:byId('mixer-panel'),main:byId('practice-main'),expand:byId('expand-view')},score);
  let scheduled=false;
  const resize=()=>{
    if(scheduled)return;
    scheduled=true;
    requestAnimationFrame(()=>{scheduled=false;score.resize();});
  };
  window.addEventListener('resize',resize);
  if(typeof ResizeObserver!=='undefined'){
    const observer=new ResizeObserver(resize);
    observer.observe(get('viewport'));
    observer.observe(document.querySelector('.practice-header'));
  }
  return score;
}
