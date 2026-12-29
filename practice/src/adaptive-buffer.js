// SPDX-License-Identifier: Apache-2.0
const MAX_CHANGES=32;
export const ADAPTIVE_POLICY=Object.freeze({
  slowLoadMs:3000, lowLeadMs:1500, fastLoadMs:2000, safeLeadMs:3000,
  stableSamples:12, stableSeconds:60
});

/** Deterministic policy. Wall-clock preparation duration and scheduled
 * lead are milliseconds; stability uses advancing audio-clock seconds.
 * One change per observation, no renewal of memory or playback resources.
 */
export class AdaptiveBuffer {
  constructor(maximum=4) {
    if(!Number.isInteger(maximum)||maximum<2||maximum>4)throw new RangeError('Invalid adaptive limit');
    this.maximum=maximum;this.reset(2);
  }
  reset(initial) {
    if(!Number.isInteger(initial)||initial<2||initial>this.maximum)throw new RangeError('Invalid initial target');
    this.target=initial;this.initial=initial;this.grows=0;this.shrinks=0;
    this.changes=[];this.dropped=0;this.interrupt();
  }
  interrupt() {this.stableFrom=null;this.stableSamples=0;}
  change(to,reason,loadMs=null,leadMs=null) {
    this.interrupt();
    if(to===this.target)return null;
    const decision={from:this.target,to,reason,loadMs,leadMs};
    if(to>this.target)this.grows++;else this.shrinks++;
    this.target=to;this.changes.push(decision);
    if(this.changes.length>MAX_CHANGES){this.changes.shift();this.dropped++;}
    return decision;
  }
  incident() {return this.change(Math.min(this.maximum,this.target+1),'network-incident');}
  observe({loadMs,leadMs,audioTime}) {
    if(!Number.isFinite(loadMs)||loadMs<0||!Number.isFinite(leadMs)||!Number.isFinite(audioTime))
      throw new RangeError('Invalid buffer observation');
    const p=ADAPTIVE_POLICY;
    if(loadMs>=p.slowLoadMs||leadMs<p.lowLeadMs)
      return this.change(Math.min(this.maximum,this.target+1),leadMs<p.lowLeadMs?'low-lead':'slow-load',loadMs,leadMs);
    if(loadMs>p.fastLoadMs||leadMs<p.safeLeadMs){this.interrupt();return null;}
    if(this.stableFrom===null||audioTime<this.stableFrom){this.interrupt();this.stableFrom=audioTime;}
    this.stableSamples++;
    if(this.target>2&&this.stableSamples>=p.stableSamples&&audioTime-this.stableFrom>=p.stableSeconds)
      return this.change(this.target-1,'stable-playback',loadMs,leadMs);
    return null;
  }
  snapshot() {
    return {bufferTarget:this.target,bufferInitialTarget:this.initial,bufferGrows:this.grows,
      bufferShrinks:this.shrinks,bufferChanges:this.changes.map(x=>({...x})),bufferChangesDropped:this.dropped};
  }
}
