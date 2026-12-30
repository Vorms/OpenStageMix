// SPDX-License-Identifier: Apache-2.0
import {ScoreViewer} from './score-viewer.js';

export function mountScoreViewer(onEvent) {
  const get = id => document.getElementById(`score-${id}`);
  if (!get('panel')) return null;
  return new ScoreViewer(Object.fromEntries(
    ['toggle','panel','layout','previous','next','zoomOut','zoomIn','follow','followLabel',
     'description','page','zoom','retry','status','viewport','sheet','imageSlot','highlight'].map(key => [key, get(key)])
  ), undefined, onEvent);
}
