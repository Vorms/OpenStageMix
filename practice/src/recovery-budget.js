// SPDX-License-Identifier: Apache-2.0
export const RECOVERY_STABLE_SECONDS = 3;
export const RECOVERY_WINDOW_MS = 60_000;
export const RECOVERY_WINDOW_LIMIT = 6;

/** Separate consecutive incident budget from cumulative diagnostics.
 * Audio clock seconds determine stable playback; monotonic wall-clock
 * milliseconds bound recovery attempts in a sliding time window.
 */
export class RecoveryBudget {
  constructor({maxAttempts=2, now=()=>performance.now()}={}) {
    if (!Number.isInteger(maxAttempts) || maxAttempts < 0 || maxAttempts > 2 ||
        typeof now !== 'function') throw new RangeError('Invalid recovery budget');
    this.maxAttempts = maxAttempts;
    this.now = now;
    this.reset();
  }
  reset() {
    this.incidentAttempts = 0;
    this.window = [];
    this.stableFrom = null;
    this.rearms = 0;
  }
  /** Start a fresh continuity interval at the scheduled audible start.
   * A seek or rebuild must not by itself restore attempts. */
  playbackStarted(audioClock) {
    this.stableFrom = this.incidentAttempts ? audioClock : null;
  }
  resetIncident() {this.incidentAttempts=0;this.stableFrom=null;}
  interrupted() { this.stableFrom = null; }
  /** A retry is a transient fault even if audio did not stop. */
  httpRetry(audioClock) {
    if (this.incidentAttempts) this.stableFrom = audioClock;
  }
  observe(audioClock, scheduledUntil) {
    if (!this.incidentAttempts || this.stableFrom === null) return false;
    const playedUntil = Math.min(audioClock,scheduledUntil);
    if (playedUntil-this.stableFrom < RECOVERY_STABLE_SECONDS) return false;
    this.incidentAttempts = 0;
    this.stableFrom = null;
    this.rearms++;
    return true;
  }
  prune() {
    const now = this.now();
    this.window = this.window.filter(t=>now-t < RECOVERY_WINDOW_MS);
    return now;
  }
  remaining() {
    this.prune();
    return {incident:Math.max(0,this.maxAttempts-this.incidentAttempts),
      window:Math.max(0,RECOVERY_WINDOW_LIMIT-this.window.length)};
  }
  /** Record the attempt before beginning async work. No refund if cancelled. */
  take() {
    const now = this.prune();
    if (this.incidentAttempts >= this.maxAttempts)
      return {allowed:false,reason:'incident attempt limit'};
    if (this.window.length >= RECOVERY_WINDOW_LIMIT)
      return {allowed:false,reason:'rolling 60-second attempt limit'};
    this.window.push(now);
    this.incidentAttempts++;
    this.interrupted();
    return {allowed:true,attempt:this.incidentAttempts};
  }
}
