// SPDX-License-Identifier: Apache-2.0
import {abortableDelay} from './http-recovery.js';

export const NETWORK_WINDOW_MS = 60_000; // discovery
export const REBUILD_WINDOW_MS = 15_000;
export const NETWORK_PROBE_INTERVAL_MS = 2_000;
export const NETWORK_PROBE_TIMEOUT_MS = 3_000;

/** Same-origin tiny static resource, also served by the diagnostic server
 * with a private correlated receipt. One method per poll, alternating in
 * the UI; no concurrent probe requests. Outcome never exposes exception text.
 */
export async function probePracticeServer(signal, fetcher=fetch, {
  method='HEAD',runId=null,seq=1,timeoutMs=NETWORK_PROBE_TIMEOUT_MS,onResult=()=>{},now=()=>performance.now()
}={}) {
  if (!['HEAD','GET'].includes(method) || !Number.isInteger(seq) || seq<1 ||
      (runId!==null && !/^[a-f0-9]{32}$/.test(runId))) throw new RangeError('Invalid probe');
  const path='./connectivity.txt'+(runId ? `?run=${runId}&probe=${seq}` : '');
  const timeout=AbortSignal.timeout(timeoutMs);
  const attempt=AbortSignal.any([signal,timeout]);
  const started=now(), utc=new Date().toISOString();
  let status=null,outcome='network-error';
  try {
    const response=await fetcher(path,{method,cache:'no-store',redirect:'error',signal:attempt});
    status=response.status;
    if (status!==200) {outcome='http-error';return false;}
    if (method==='GET') {
      // Tiny fixed response; reject a substituted or oversized payload.
      const length=response.headers.get('Content-Length');
      if (length!==null && Number(length)>16) {outcome='invalid-body';return false;}
      if (!response.body?.getReader) {outcome='invalid-body';return false;}
      const reader=response.body.getReader();let total=0,text='';
      try {
        while (true) {
          attempt.throwIfAborted();
          const {done,value}=await reader.read();
          if(done)break;
          total+=value.byteLength;if(total>16){outcome='invalid-body';return false;}
          text+=new TextDecoder().decode(value);
        }
      } finally {try{await reader.cancel();}catch{}reader.releaseLock();}
      if(text!=='ok\n'){outcome='invalid-body';return false;}
    }
    attempt.throwIfAborted();
    outcome='ok';return true;
  } catch {
    outcome=signal.aborted?'cancelled':timeout.aborted?'timeout':'network-error';
    signal.throwIfAborted();
    return false;
  } finally {
    try {onResult({seq,method,status,outcome,utc,durationMs:Math.round(now()-started)});}catch{}
  }
}

/** Small bounded diagnostic records independent of the textual log. */
export class ConnectivityTrace {
  constructor(runId,{log=()=>{},online=()=>globalThis.navigator?.onLine}={}) {
    this.runId=runId;this.log=log;this.online=online;
    this.sequence=0;this.probes=[];this.events=[];this.droppedProbes=0;this.droppedEvents=0;
  }
  event(kind) {
    const online=this.online();
    this.events.push({kind,utc:new Date().toISOString(),online:typeof online==='boolean'?online:null});
    if(this.events.length>128){this.events.shift();this.droppedEvents++;}
    this.log(`Connectivity event: ${kind}; browser online=${online??'unknown'}.`);
  }
  async probe(signal,fetcher=fetch) {
    const seq=++this.sequence,method=seq%2?'HEAD':'GET';
    return probePracticeServer(signal,fetcher,{runId:this.runId,seq,method,onResult:row=>{
      this.probes.push(row);
      if(this.probes.length>256){this.probes.shift();this.droppedProbes++;}
      this.log(`Connectivity probe #${seq} ${method}: ${row.outcome}; HTTP=${row.status??'unknown'}; elapsed=${row.durationMs} ms.`);
    }});
  }
  snapshot() {
    return {probes:this.probes.map(x=>({...x})),events:this.events.map(x=>({...x})),
      droppedProbes:this.droppedProbes,droppedEvents:this.droppedEvents};
  }
}

/** Discovery and reconstruction have separate limits, with one absolute
 * deadline; the first successful probe grants at most one rebuild window.
 * No audio requests during a failed probe; one probe in flight at a time.
 * An injected probe must honor the supplied signal, as native Fetch does.
 */
export class NetworkWindow {
  constructor({timeoutMs=NETWORK_WINDOW_MS,rebuildMs=REBUILD_WINDOW_MS,intervalMs=NETWORK_PROBE_INTERVAL_MS,now=()=>performance.now()}={}) {
    if (!Number.isInteger(timeoutMs) || timeoutMs<=0 || !Number.isInteger(rebuildMs) || rebuildMs<=0 || !Number.isFinite(intervalMs) || intervalMs<0)
      throw new RangeError('Invalid network wait policy');
    this.now=now;
    this.started=now();
    this.intervalMs=intervalMs;
    this.discoverySignal=AbortSignal.timeout(timeoutMs);
    this.absoluteSignal=AbortSignal.timeout(timeoutMs+rebuildMs);
    this.rebuildMs=rebuildMs;
    this.rebuildSignal=null;
    this.timeoutMs=timeoutMs;
    this.reachableAt=null;
    this.lastProbeAt=null;
    this.probes=0;
  }
  get phase() {return this.rebuildSignal?'reconstruction':'discovery';}
  get signal() {return this.rebuildSignal ?? this.discoverySignal;}
  combined(signal) {return AbortSignal.any([signal,this.absoluteSignal,this.signal]);}
  get expired() {return this.absoluteSignal.aborted || this.signal.aborted;}
  beginReconstruction() {
    // No repeated probe or failed rebuild can extend the incident.
    if (this.rebuildSignal) return;
    this.discoverySignal.throwIfAborted();
    this.absoluteSignal.throwIfAborted();
    this.reachableAt=this.now();
    this.rebuildSignal=AbortSignal.timeout(this.rebuildMs);
  }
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
      if (ready) {this.beginReconstruction();return;}
    }
  }
}
