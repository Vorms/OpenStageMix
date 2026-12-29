// SPDX-License-Identifier: Apache-2.0
import {abortableDelay} from './http-recovery.js';

export const NETWORK_WINDOW_MS = 30_000;
export const NETWORK_PROBE_INTERVAL_MS = 2_000;
export const NETWORK_PROBE_TIMEOUT_MS = 1_000;

/** No audio download or server-side API change: HEAD a tiny same-origin
 * page with cache bypass and no redirects. Browser online state is not proof
 * of reachability. An individual probe has an independent one-second limit.
 */
export async function probePracticeServer(signal, fetcher=fetch) {
  const attempt = AbortSignal.any([signal,AbortSignal.timeout(NETWORK_PROBE_TIMEOUT_MS)]);
  try {
    const response = await fetcher('./blocks.html',{method:'HEAD',cache:'no-store',redirect:'error',signal:attempt});
    attempt.throwIfAborted();
    return response.status===200;
  } catch {
    signal.throwIfAborted();
    return false;
  }
}

/** One wall-clock window shared by all probes and rebuilds of an incident.
 * No audio requests during a failed probe; one probe in flight at a time.
 * An injected probe must honor the supplied signal, as native Fetch does.
 */
export class NetworkWindow {
  constructor({timeoutMs=NETWORK_WINDOW_MS,intervalMs=NETWORK_PROBE_INTERVAL_MS,now=()=>performance.now()}={}) {
    if (!Number.isInteger(timeoutMs) || timeoutMs<=0 || !Number.isFinite(intervalMs) || intervalMs<0)
      throw new RangeError('Invalid network wait policy');
    this.now=now;
    this.started=now();
    this.intervalMs=intervalMs;
    this.signal=AbortSignal.timeout(timeoutMs);
    this.timeoutMs=timeoutMs;
    this.lastProbeAt=null;
    this.probes=0;
  }
  combined(signal) {return AbortSignal.any([signal,this.signal]);}
  elapsed() {return Math.max(0,this.now()-this.started);}
  async waitForServer(probe, signal, onProbe=()=>{}) {
    const bounded=this.combined(signal);
    for (;;) {
      bounded.throwIfAborted();
      if (this.lastProbeAt!==null) {
        const delay=Math.max(0,this.intervalMs-(this.now()-this.lastProbeAt));
        await abortableDelay(delay,bounded);
      }
      bounded.throwIfAborted();
      this.lastProbeAt=this.now();
      this.probes++;
      onProbe();
      const ready=await probe(bounded);
      bounded.throwIfAborted();
      if (ready) return;
    }
  }
}
