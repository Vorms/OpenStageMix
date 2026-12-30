// SPDX-License-Identifier: Apache-2.0
// Experimental stereo waveform-similarity overlap-add at 48 kHz.
// Input runs at tempo t; read each grain at pitch/t. Anchor every hop
// to the input clock. Never carry a source offset across successive hops.
export const DELAY = 2560;
const HOP = 1024, SIZE = 8192, MASK = SIZE-1, SEARCH = 320;

export class StereoShift {
  constructor(rate) {
    if (!(rate>=0.56 && rate<=2.83)) throw new RangeError('Unsupported correction ratio');
    this.rate=rate;
    this.left=new Float32Array(SIZE);
    this.right=new Float32Array(SIZE);
    this.fade=new Float32Array(HOP);
    for(let i=0;i<HOP;i++) this.fade[i]=0.5-0.5*Math.cos(Math.PI*i/HOP);
    this.reset();
  }
  reset() {
    this.left.fill(0);
    this.right.fill(0);
    this.frame=0;
    this.a=this.b=0;
  }
  // Compare both channels at the same lag, even with anti-phase material.
  // Sparse coarse search followed by local refinement bounds work per hop.
  match(old,center) {
    let best=center, cost=Infinity;
    for(let pass=0;pass<2;pass++) {
      const step=pass?1:8, span=pass?7:SEARCH, base=best;
      for(let x=base-span;x<=base+span;x+=step) {
        let sum=1e-14*(x-center)**2;
        for(let j=0;j<192;j+=8) {
          const k=(old+j)&MASK, m=(x+j)&MASK;
          const l=this.left[k]-this.left[m], r=this.right[k]-this.right[m];
          sum+=l*l+r*r;
          if(sum>=cost) break;
        }
        if(sum<cost) {cost=sum;best=x;}
      }
    }
    return best;
  }
  process(l,r,outL,outR) {
    for(let i=0;i<outL.length;i++) {
      const n=this.frame++;
      this.left[n&MASK]=l?.[i]??0;
      this.right[n&MASK]=r?.[i]??0;
      if(n<DELAY) {outL[i]=outR[i]=0;continue;}
      const phase=(n-DELAY)%HOP;
      if(!phase) {
        this.a=n===DELAY?0:this.b;
        const center=n-DELAY+Math.round((1-this.rate)*HOP);
        this.b=this.match(Math.round(this.a),center);
      }
      const f=this.fade[phase];
      outL[i]=read(this.left,this.a)*(1-f)+read(this.left,this.b)*f;
      outR[i]=read(this.right,this.a)*(1-f)+read(this.right,this.b)*f;
      this.a+=this.rate;
      this.b+=this.rate;
    }
  }
}
function read(data,x) {
  const k=Math.floor(x), f=x-k;
  return data[k&MASK]*(1-f)+data[(k+1)&MASK]*f;
}
