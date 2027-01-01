// SPDX-License-Identifier: Apache-2.0
export const CEILING = 10 ** (-2 / 20);

/** Linked sample ceiling, no lookahead. One continuous state across render calls.
 * The caller supplies one or two already mixed output channels. No true-peak claim.
 */
export class SampleGuard {
  constructor(rate) {
    this.holdFrames = Math.ceil(rate * .010);
    this.release = 1 - Math.exp(-1 / (.100 * rate));
    this.gain = 1;
    this.hold = 0;
    this.fault = false;
    this.clearMeters();
  }
  clearMeters() {
    this.frames = this.left = this.right = this.demand = this.sumL = this.sumR = 0;
    this.minimum = 1;
    this.intervened = false;
  }
  render(input, output) {
    const a = input[0], b = input[1], l = output[0], r = output[1];
    let g = this.gain;
    for (let i = 0; i < l.length; i++) {
      const x = a ? a[i] : 0, y = b ? b[i] : 0;
      const p = Math.max(Math.abs(x), Math.abs(y));
      if (!Number.isFinite(p) || this.fault) {
        this.fault = true;
        l[i] = 0;
        if (r) r[i] = 0;
        continue;
      }
      const required = p > CEILING ? CEILING / p : 1;
      if (required < 1 && required <= g) {
        g = required;
        this.hold = this.holdFrames;
        this.intervened = true;
      } else if (this.hold > 0) this.hold--;
      else if (g < 1) {
        const next = g + (1-g) * this.release;
        g = Math.min(required, next > 1-1e-8 ? 1 : next);
      }
      l[i] = x*g;
      if (r) r[i] = y*g;
      const left = l[i], right = r ? r[i] : 0;
      this.demand = Math.max(this.demand, p);
      this.minimum = Math.min(this.minimum, g);
      this.left = Math.max(this.left, Math.abs(left));
      this.right = Math.max(this.right, Math.abs(right));
      this.sumL += left*left;
      this.sumR += right*right;
    }
    this.frames += l.length;
    this.gain = g;
  }
}
