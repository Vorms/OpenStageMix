// SPDX-License-Identifier: Apache-2.0
import {PRACTICE_VERSION} from './version.js';
import {sendReport} from './report-log.js';

const ID_KEY = 'practice.client.v1';
const QUEUE_KEY = 'practice.reports.v1';
const MAX_REPORTS = 4;
const ID = /^[0-9a-f]{32}$/;

/** Random origin-local pseudonym; getRandomValues also works on a trusted HTTP LAN. */
export function randomId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), b=>b.toString(16).padStart(2,'0')).join('');
}
export function getClientId(storage, create = randomId) {
  try {
    const existing = storage?.getItem(ID_KEY);
    if (ID.test(existing)) return existing;
  } catch { /* storage may be denied */ }
  const id = create();
  try { storage?.setItem(ID_KEY,id); } catch { /* session-only identity */ }
  return id;
}

/** Bounded FIFO with coalesced checkpoints, persisted before each delivery.
 * Only successful receipts remove reports. A report ID makes retries idempotent.
 */
export class ReportQueue {
  constructor({storage, send = sendReport, create = randomId, now = ()=>Date.now()} = {}) {
    this.storage = storage; this.send = send; this.create = create; this.now = now;
    this.items = []; this.pending = false; this.nextRetry = 0; this.storageFailed = false;
    try {
      const saved = JSON.parse(storage?.getItem(QUEUE_KEY)??'[]');
      if (Array.isArray(saved)) this.items = saved.filter(r=>r && ID.test(r.reportId) &&
        typeof r.log === 'string' && r.log.length <= 240000).slice(-MAX_REPORTS);
    } catch { this.storageFailed = true; }
  }
  persist() {
    try { this.storage?.setItem(QUEUE_KEY,JSON.stringify(this.items)); }
    catch { this.storageFailed = true; }
  }
  enqueue(report) {
    const item = {version:PRACTICE_VERSION,...report,reportId:this.create()};
    // Do not replace a report already in flight; retain final reports preferentially.
    const first = this.pending ? 1 : 0;
    for (let i=this.items.length-1;i>=first;i--) {
      if (this.items[i].runId===item.runId && this.items[i].reportKind!=='final')
        this.items.splice(i,1);
    }
    this.items.push(item);
    while (this.items.length>MAX_REPORTS) {
      const checkpoint = this.items.findIndex((r,i)=>i>=first && r.reportKind!=='final');
      this.items.splice(checkpoint>=0 ? checkpoint : first,1);
    }
    this.persist();
    return item;
  }
  /** Reopen the same run; its cumulative trace supersedes an unsent final. */
  reopen(runId) {
    if (this.pending) throw new Error('Report delivery in progress.');
    this.items=this.items.filter(item=>item.runId!==runId);
    this.persist();
  }
  async flushOne(send = this.send) {
    if (this.pending || !this.items.length || this.now()<this.nextRetry) return null;
    this.pending = true;
    const item = this.items[0];
    try {
      const id = await send(item);
      this.items.shift();
      this.nextRetry = 0;
      this.persist();
      return {id};
    } catch (error) {
      this.nextRetry = this.now()+15000;
      return {error:String(error.message??error)};
    } finally { this.pending = false; }
  }
}

