// SPDX-License-Identifier: Apache-2.0
import {ScoreViewer} from './score-viewer.js';
import {PracticeTabs} from './practice-tabs.js';

export function mountScoreViewer(onEvent,options) {
  const get = id => document.getElementById(`score-${id}`);
  if (!get('panel')) return null;
  const score=new ScoreViewer(Object.fromEntries(
    ['panel','previous','next','zoomOut','zoomIn','follow','followLabel',
     'description','page','zoom','retry','status','viewport','sheet','imageSlot','highlight'].map(key => [key, get(key)])
  ), undefined, onEvent,options);
  const byId=id=>document.getElementById(id);
  new PracticeTabs({scoreTab:byId('tab-score'),mixerTab:byId('tab-mixer'),
    mixerPanel:byId('mixer-panel'),main:byId('practice-main'),expand:byId('expand-view')},score);
  return score;
}
