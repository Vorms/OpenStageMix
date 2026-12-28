// SPDX-License-Identifier: Apache-2.0
import {PRACTICE_VERSION} from './version.js';

const DEFAULT_MAX_CHARS = 240000;
const MAX_ENTRIES = 4096;
const MAX_POST_BYTES = 1024 * 1024;

/** Per-run bounded archive separate from the visible rolling log.
 * Clearing the panel does not discard the diagnostic report. */
export class ReportLog {
  constructor(limit = DEFAULT_MAX_CHARS) {
    this.limit = limit;
    this.reset();
  }
  reset() { this.lines = []; this.chars = 0; this.dropped = 0; }
  append(line) {
    if (typeof line !== 'string') return;
    if (line.length > this.limit) { this.dropped++; return; }
    this.lines.push(line);
    this.chars += line.length + 1;
    while (this.chars > this.limit || this.lines.length > MAX_ENTRIES) {
      this.chars -= this.lines.shift().length + 1;
      this.dropped++;
    }
  }
  snapshot() { return {log: this.lines.join('\n'), droppedLines: this.dropped}; }
}

/** Same-origin local POST; retries and scheduling belong to ReportQueue. */
export async function sendReport(report, fetcher = fetch, timeoutMs = 15000) {
  const body = JSON.stringify({schema: 1, version: PRACTICE_VERSION, ...report});
  if (new TextEncoder().encode(body).length > MAX_POST_BYTES) throw new Error('Report is too large.');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetcher('./api/diagnostics', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body, signal: controller.signal, cache: 'no-store', redirect: 'error'
    });
    if (!response.ok) throw new Error(`Report not saved (HTTP ${response.status}). Start the diagnostic server.`);
    const result = await response.json();
    if (typeof result.id !== 'string' || !/^[a-f0-9]{32}$/.test(result.id))
      throw new Error('Invalid server receipt.');
    return result.id;
  } finally { clearTimeout(timeout); }
}
