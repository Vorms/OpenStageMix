// SPDX-License-Identifier: Apache-2.0
import {ScoreViewer} from './score-viewer.js';
const get = id => document.getElementById(`score-${id}`);
new ScoreViewer(Object.fromEntries(
  ['toggle','panel','layout','previous','next','zoomOut','zoomIn',
   'page','zoom','retry','status','viewport'].map(key => [key, get(key)])
));
