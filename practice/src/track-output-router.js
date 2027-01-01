// SPDX-License-Identifier: Apache-2.0
import {setSmooth} from './mixer-law.js';
export const TRACK_ROUTES = Object.freeze(['left','centre','right']);

/** Persistent post-gain stereo output routing for mono tracks.
 * Centre duplicates the existing mono gain to each output at unity.
 * One shared two-input merger; no decoded PCM copies or new source nodes.
 * For an explicitly mono AudioDestinationNode, retain the old mono path.
 */
export class TrackOutputRouter {
  constructor(context, gains, destination=context.destination) {
    this.context=context;
    this.destination=destination;
    this.gains=gains;
    this.routes=gains.map(()=> 'centre');
    this.stereo=context.destination.channelCount>=2 && typeof context.createChannelMerger==='function';
    this.branches=[];
    this.merger=null;
    if (!this.stereo) {
      gains.forEach(gain=>gain.connect(destination));
      return;
    }
    this.merger=context.createChannelMerger(2);
    try {
      for(const gain of gains) {
        const left=context.createGain(),right=context.createGain();
        this.branches.push({gain,left,right});
        const now=context.currentTime;
        setSmooth(left.gain,1,context,now);
        setSmooth(right.gain,1,context,now);
        gain.connect(left);gain.connect(right);
        left.connect(this.merger,0,0);
        right.connect(this.merger,0,1);
      }
      this.merger.connect(destination);
    } catch (error) {
      this.dispose();
      throw error;
    }
  }
  setRoute(index, route) {
    if(!Number.isInteger(index)||index<0||index>=this.routes.length||!TRACK_ROUTES.includes(route))
      throw new RangeError('Invalid track output route');
    if(!this.stereo && route!=='centre') throw new Error('Stereo output unavailable');
    if(this.routes[index]===route)return;
    this.routes[index]=route;
    if(!this.stereo)return;
    const {left,right}=this.branches[index];
    const now=this.context.currentTime;
    const apply=(param,value)=>setSmooth(param,value,this.context,now);
    apply(left.gain,route==='right'?0:1);
    apply(right.gain,route==='left'?0:1);
  }
  dispose() {
    for(const {gain,left,right} of this.branches) {
      gain.disconnect();
      left.disconnect();right.disconnect();
    }
    if(this.merger)this.merger.disconnect();
    else this.gains.forEach(gain=>gain.disconnect());
    this.branches=[];
    this.merger=null;
  }
}
