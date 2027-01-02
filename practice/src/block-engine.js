// SPDX-License-Identifier: Apache-2.0
import {TransientHttpError, abortableDelay} from './http-recovery.js';
import {RecoveryBudget, RECOVERY_STABLE_SECONDS} from './recovery-budget.js';
import {NetworkWindow, NETWORK_WINDOW_MS, REBUILD_WINDOW_MS, NETWORK_PROBE_INTERVAL_MS} from './server-availability.js';
import {setSmooth} from './mixer-law.js';
import {effectiveGains} from './engine.js';
import {TrackOutputRouter} from './track-output-router.js';
import {AdaptiveBuffer} from './adaptive-buffer.js';

export const BLOCK_SECONDS = 5;
export const BLOCK_RATE = 48000;
export const MAX_BLOCKS_IN_MEMORY = 2; // default baseline
export const MAX_ADAPTIVE_BLOCKS = 4;
const LEAD_SECONDS = 0.15;
const MIN_LEAD_SECONDS = 0.05;
// Allow at least one startup lead of sounding time even at 125%.
export const MIN_LOOP_SECONDS = LEAD_SECONDS * 1.25;
export function loopRange(a,b,duration) {
  if (![a,b,duration].every(Number.isFinite) || a<0 || b>duration || a>=b)
    throw new RangeError('Select A before B within the song.');
  const first=Math.round(a*BLOCK_RATE), end=Math.round(b*BLOCK_RATE);
  if (end-first < MIN_LOOP_SECONDS*BLOCK_RATE)
    throw new RangeError('Minimum loop: '+MIN_LOOP_SECONDS+' s.');
  return Object.freeze({a:first/BLOCK_RATE,b:end/BLOCK_RATE});
}
const SECOND_RECOVERY_BACKOFF = 10; // default 0.5 s, then 5 s

/**
 * Experimental bounded-buffer player. Fixed 48 kHz mono blocks, one shared
 * AudioContext clock, persistent per-track gain nodes. Pause is external (shared context suspension). Seeking rebuilds the
 * bounded prebuffer on the same sample grid; no codec conversion. loadBlock(index, signal) is injected; it must decode one block
 * of all tracks and honor abort between asynchronous operations.
 */
export class BlockEngine {
  constructor(context, {destination = context.createGain(), tracks = 16, totalBlocks, loadBlock, initialTarget = () => MAX_BLOCKS_IN_MEMORY, log = () => {}, maxRecoveries = 0, recoveryDelayMs = 500, recoveryNow = ()=>performance.now(),
      probeServer = null, networkTimeoutMs = NETWORK_WINDOW_MS, networkRebuildMs = REBUILD_WINDOW_MS, probeIntervalMs = NETWORK_PROBE_INTERVAL_MS, adaptiveBuffer=false, loadNow=()=>performance.now()}) {
    if (context.sampleRate !== BLOCK_RATE || !Number.isInteger(tracks) || tracks < 1 || tracks > 16 ||
        !Number.isInteger(totalBlocks) || totalBlocks < 2 || totalBlocks > 120 ||
        typeof loadBlock !== 'function' || typeof initialTarget !== 'function') throw new RangeError('Expected 48 kHz, 1–16 tracks and 2–120 blocks.');
    if (!Number.isInteger(maxRecoveries) || maxRecoveries < 0 || maxRecoveries > 2 ||
        !Number.isFinite(recoveryDelayMs) || recoveryDelayMs < 0) throw new RangeError('Invalid recovery policy');
    if (probeServer!==null && typeof probeServer!=='function') throw new TypeError('Invalid server probe');
    if (!Number.isInteger(networkTimeoutMs) || networkTimeoutMs<=0 || !Number.isInteger(networkRebuildMs) || networkRebuildMs<=0 ||
        !Number.isFinite(probeIntervalMs) || probeIntervalMs<0) throw new RangeError('Invalid network policy');
    this.loop=null;
    this.probeServer=probeServer;
    this.networkTimeoutMs=networkTimeoutMs;
    this.networkRebuildMs=networkRebuildMs;
    this.probeIntervalMs=probeIntervalMs;
    this.networkIncident=null;
    this.manualReconnectAvailable=false;
    this.manualReconnects=0;
    this.networkStats={networkIncidents:0,networkProbes:0,networkSeamless:0,networkDrains:0,networkWaitMs:0,networkDiscoveryTimeouts:0,networkRebuildTimeouts:0};
    this.maxRecoveries = maxRecoveries;
    this.recoveryBudget = new RecoveryBudget({maxAttempts:maxRecoveries,now:recoveryNow});
    this.recoveryDelayMs = recoveryDelayMs;
    this.context = context;
    this.tracks = tracks;
    this.totalBlocks = totalBlocks;
    this.loadBlock = loadBlock;
    this.initialTarget = initialTarget;
    this.capacity = MAX_BLOCKS_IN_MEMORY;
    this.adaptive = adaptiveBuffer ? new AdaptiveBuffer(Math.min(MAX_ADAPTIVE_BLOCKS,totalBlocks)) : null;
    this.loadNow=loadNow;
    this.log = log;
    this.blockBytes = tracks * BLOCK_SECONDS * BLOCK_RATE * 4;
    this.levels = Array(tracks).fill(0.5);
    this.muted = Array(tracks).fill(false);
    this.solo = Array(tracks).fill(false);
    this.gains = Array.from({length: tracks}, () => context.createGain());
    this.outputRouter = new TrackOutputRouter(context,this.gains,destination);
    this.updateGains();
    this.state = 'idle';
    this.run = null;
    this.pending = null;
    this.stats = {completed: 0, scheduled: 0, peakPcmBytes: 0, underruns: 0};
    this.error = '';
    this.position = 0;
    this.completedIndices = new Set();
    this.seekCount = 0;
    this.recoveryAttempts = 0;
    this.recoveries = 0;
    this.lastIncident = '';
    this.preparedBeforePlay=false;
    this.preparationMs=null;
  }
  write(message) { try { this.log(message); } catch { /* diagnostics only */ } }
  updateGains() {
    const now=this.context.currentTime;
    effectiveGains(this.levels, this.muted, this.solo).forEach((value, i) =>
      setSmooth(this.gains[i].gain,value,this.context,now));
  }
  setTrack(i, property, value) {
    if (!Number.isInteger(i) || i < 0 || i >= this.tracks) throw new RangeError('Invalid track');
    if (property === 'pan') {this.outputRouter.setPan(i,value);return;}
    if (property === 'route') {this.outputRouter.setRoute(i,value);return;}
    if (property === 'level') {
      if (!Number.isFinite(value) || value < 0 || value > 1) throw new RangeError('Invalid level');
      this.levels[i] = value;
    } else if (property === 'mute') this.muted[i] = Boolean(value);
    else if (property === 'solo') this.solo[i] = Boolean(value);
    else throw new RangeError('Invalid control');
    this.updateGains();
  }
  /** Logical reserved decoded PCM, not browser memory or encoded bytes. */
  snapshot() {
    const r = this.run;
    const budget = this.recoveryBudget.remaining();
    const network=this.networkIncident;
    return {state: this.state, loop:this.loop, busy: Boolean(this.pending), ...this.stats, adaptiveBuffer:Boolean(this.adaptive), ...(this.adaptive?.snapshot()??{bufferTarget:this.capacity}), stereoAvailable:this.outputRouter.stereo, trackRoutes:[...this.outputRouter.routes], preparedBeforePlay:this.preparedBeforePlay, preparationMs:this.preparationMs,
      ...this.networkStats,networkWaiting:Boolean(network), networkPhase:network?.phase??null, manualReconnectAvailable:this.manualReconnectAvailable, manualReconnects:this.manualReconnects, networkWaitMs:this.networkStats.networkWaitMs+(network?.elapsed()??0),
      remainingAudio: r?.startTime == null ? 0 : Math.max(0,this.scheduledEnd(r)-Math.max(this.context.currentTime,r.startTime+r.firstTime)),
      residentBlocks: r?.blocks.size ?? 0, capacity: this.capacity,
      preparedBlocks: r ? [...r.blocks.values()].filter(b=>b.buffers!==null).length : 0,
      initialCapacityKnown: Boolean(r?.initialCapacityKnown),
      seekCount: this.seekCount, recoveryAttempts: this.recoveryAttempts, recoveries: this.recoveries,
      recoveryIncidentAttempts: this.recoveryBudget.incidentAttempts, recoveryAttemptsRemaining:Math.min(budget.incident,budget.window),
      recoveryWindowRemaining:budget.window, recoveryRearms:this.recoveryBudget.rearms,
      lastIncident: this.lastIncident, rebuilding: r?.rebuildKind ?? null, startBlock: r?.firstIndex ?? 0,
      reservedPcmBytes: (r?.blocks.size ?? 0) * this.blockBytes,
      elapsed: r?.startTime == null ? (r?.position ?? this.position) :
        Math.max(r.position, Math.min(r.nextScheduled * BLOCK_SECONDS, this.loop?.b ?? this.totalBlocks * BLOCK_SECONDS, (this.context.currentTime - r.startTime - (this.bus?.latency??0))*r.rate)),
      duration: this.totalBlocks * BLOCK_SECONDS, contextState: this.context.state, error: this.error};
  }
  start() {return this.prepareRun(true);}
  /** Decode the bounded startup target without resuming the AudioContext or
   * creating any source nodes. Only a later user gesture starts playback. */
  prepare() {return this.prepareRun(false);}
  prepareRun(playImmediately) {
    if (this.run || this.pending || this.state === 'disposed') throw new Error('Stop or wait for previous run.');
    this.bus=null;
    const r = this.newRun(0);
    this.position = 0;
    this.seekCount = 0;
    this.recoveryAttempts = 0;
    this.recoveries = 0;
    this.lastIncident = '';
    this.completedIndices.clear();
    this.recoveryBudget.reset();
    this.networkIncident=null;
    this.manualReconnectAvailable=false;
    this.manualReconnects=0;
    this.networkStats={networkIncidents:0,networkProbes:0,networkSeamless:0,networkDrains:0,networkWaitMs:0,networkDiscoveryTimeouts:0,networkRebuildTimeouts:0};
    this.run = r;
    this.stats = {completed: 0, scheduled: 0, peakPcmBytes: 0, underruns: 0};
    this.error = '';
    this.state = 'buffering';
    this.preparedBeforePlay=!playImmediately;
    this.preparationMs=null;
    const preparationStarted=performance.now();
    this.capacity = MAX_BLOCKS_IN_MEMORY;
    this.adaptive?.reset(2);
    this.write('Prebuffering first block.');
    // Invoke resume in the user gesture; the asynchronous pipeline waits for it.
    let resumed;
    try { resumed = playImmediately ? this.context.resume() : Promise.resolve(); }
    catch (error) { this.fail(r,error); return Promise.resolve(); }
    return this.launch(r, async () => {
      await resumed;
      if (!this.current(r)) return;
      await this.reserveAndLoad(r);
      if (!this.current(r)) return;
      const requested = this.initialTarget();
      if (!Number.isInteger(requested) || requested < 2 || requested > MAX_ADAPTIVE_BLOCKS)
        throw new RangeError('Invalid startup buffer target.');
      this.capacity = Math.min(requested,this.totalBlocks);
      this.adaptive?.reset(this.capacity);
      r.initialCapacityKnown = true;
      this.write(`Prebuffer target: ${this.capacity} blocks.`);
      while (r.next < this.capacity) {
        await this.reserveAndLoad(r);
        if (!this.current(r)) return;
      }
      this.preparationMs=Math.round(performance.now()-preparationStarted);
      if (playImmediately) this.beginPlayback(r);
      else {
        this.state='ready';
        this.write('Prebuffer ready: '+this.capacity+' blocks; awaiting Play.');
      }
    });
  }
  /** Resume directly from Play's user gesture, then schedule prepared data. */
  playPrepared(tempo=100,semitones=0,startSeconds=0) {
    const r=this.run;
    if (!r || this.state!=='ready' || this.pending) throw new Error('Music not prepared.');
    const position=Math.round(startSeconds*BLOCK_RATE)/BLOCK_RATE;
    if (!Number.isFinite(startSeconds) || startSeconds<0 || position>=this.totalBlocks*BLOCK_SECONDS)
      throw new RangeError('Invalid start position.');
    let resumed;
    try {resumed=this.context.resume();}
    catch (error) {this.fail(r,error);return Promise.resolve();}
    let initialRebuild;
    const playing=this.launch(r,async()=>{
      await resumed;
      if (!this.current(r)) return;
      if (this.context.state!=='running') throw new Error('AudioContext did not resume.');
      this.bus=null;
      // No DSP import, worklet registration or graph rewiring at unity.
      if(tempo!==100 || semitones!==0) {
        const {prepareBus}=await import('./practice-bus.js');
        if(!this.current(r)) return;
        const bus=await prepareBus(this.context,this.outputRouter,tempo,semitones);
        if(!this.current(r)) return;
        this.bus=bus;
        this.write('Rehearsal: '+tempo+'%, '+semitones+' st, delay '+bus.latency+' s.');
      }
      // A rebuild waits for this launch to settle. Never await it inside the launch.
      if (this.loop) initialRebuild=this.rebuild(r,this.loop.a,'loop');
      else if (position>0) {
        this.seekCount++;
        this.write('Starting at '+position.toFixed(3)+' s.');
        initialRebuild=this.rebuild(r,position,'seek');
      } else this.beginPlayback(r);
    });
    return playing.then(()=>initialRebuild);
  }
  /** Arm before Play or jump to A now. Null restores ordinary playback.
   * Source seconds, independent of speed. Marks belong to the calling view. */
  setLoop(range) {
    const r=this.run;
    if (range===null && !this.loop) return Promise.resolve();
    if (range!==null && (!r || r.network || (this.state!=='ready' &&
        this.state!=='playing' && !r.rebuildKind)))
      throw new Error('Wait for a prepared song or network recovery.');
    const next=range===null ? null : loopRange(range.a,range.b,this.totalBlocks*BLOCK_SECONDS);
    const position=this.snapshot().elapsed;
    this.loop=next;
    this.write(next ? 'Loop enabled: '+next.a+' to '+next.b+' s.' : 'Loop disabled.');
    // A pending network incident owns the next rebuild. It cannot be
    // fetching beyond B because both load paths stop at the final block.
    if (!r || r.network || this.state==='ready') return Promise.resolve();
    return next ? this.rebuild(r,next.a,'loop') : this.seek(position);
  }
  blockLimit() {
    return this.loop ? Math.ceil(this.loop.b/BLOCK_SECONDS) : this.totalBlocks;
  }
  scheduledEnd(r) {
    const end=r.startTime+r.nextScheduled*r.blockTime;
    return this.loop ? Math.min(end,r.startTime+this.loop.b/r.rate) : end;
  }
  /** A new timeline segment; position is rounded to the common 48 kHz grid. */
  newRun(position) {
    const firstIndex = Math.floor(position / BLOCK_SECONDS);
    return {controller: new AbortController(), blocks: new Map(), next: firstIndex,
      nextScheduled: firstIndex, firstIndex, position, startTime: null};
  }
  /** Reuse the probed loader, release the startup blocks before seeking.
   * Called only after local Arm has resumed this context. */
  prepareGroup(frame, tempo, pitch) {
    if (!Number.isSafeInteger(frame) || frame<0 || frame>=this.totalBlocks*BLOCK_SECONDS*BLOCK_RATE)
      throw new RangeError('Invalid source frame');
    if (this.context.state!=='running' || this.state!=='ready' || this.loop || this.pending)
      throw new Error('Not ready to arm');
    const old=this.run;
    const position=frame/BLOCK_RATE;
    let r=old;
    if (position!==old.position) {
      this.stopRun(old,'buffering');
      r=this.run=this.newRun(position);
      r.initialCapacityKnown=true;
    }
    this.state='buffering';
    this.bus=null;
    return this.launch(r,async()=>{
      const limit=Math.min(this.totalBlocks,r.firstIndex+this.capacity);
      while(r.next<limit) {
        await this.reserveAndLoad(r);
        if(!this.current(r))return;
      }
      if(tempo!==100 || pitch!==0) {
        const {prepareBus}=await import('./practice-bus.js');
        if(!this.current(r))return;
        const bus=await prepareBus(this.context,this.outputRouter,tempo,pitch);
        if(!this.current(r))return;
        this.bus=bus;
        // Creating the worklet can interrupt the clock. Do it before group readiness.
        this.connectBus(r);
      }
      if(this.context.state!=='running')throw new Error('Audio clock suspended');
      r.groupPrepared=true;
      this.state='ready';
    });
  }
  /** Absolute first-source deadline on this context, in seconds. */
  startGroupAt(deadline) {
    const r=this.run;
    if(!r?.groupPrepared || this.state!=='ready' || this.pending || this.loop ||
       this.context.state!=='running' || !Number.isFinite(deadline) ||
       deadline-this.context.currentTime<MIN_LEAD_SECONDS)
      throw new Error('Invalid or late group start');
    try {
      this.beginPlayback(r,deadline);
      this.pump(r);
    } catch(error) {
      this.stop();
      throw error;
    }
  }
  connectBus(r) {
    r.release=this.bus.connect(()=>{
      if(this.current(r)) this.fail(r,new Error('Stereo processing failed. Reset to normal playback.'));
    });
  }
  beginPlayback(r,deadline) {
    // Position and seek offsets are musical seconds. Deadlines, buffer
    // lead and network budgets always use the unscaled audio clock.
    r.rate=this.bus?.rate??1;
    r.blockTime=BLOCK_SECONDS/r.rate;
    r.firstTime=r.position/r.rate;
    if(this.bus && !r.release)this.connectBus(r);
    r.startTime = deadline===undefined
      ? this.context.currentTime + LEAD_SECONDS - r.firstTime
      : deadline - r.firstTime;
    for (const entry of r.blocks.values()) this.schedule(r, entry);
    this.state = 'playing';
    this.recoveryBudget.playbackStarted(r.startTime+r.firstTime);
    this.write(`Playback started at audio clock ${(r.startTime+r.firstTime).toFixed(3)} s.`);
  }
  /** Seek while playing or rebuilding. Keep the externally suspended clock
   * suspended; only the original Play gesture resumes it. Old decoder work
   * must settle before another reservation. Last request (or Stop) wins. */
  seek(seconds) {
    const old = this.run;
    if (!old?.initialCapacityKnown || !(this.state === 'playing' || (this.state === 'buffering' && old.rebuildKind)))
      throw new Error('Seek requires a selected audio format.');
    if (!Number.isFinite(seconds) || seconds < 0 || seconds > this.totalBlocks*BLOCK_SECONDS)
      throw new RangeError('Invalid seek position.');
    const position = Math.round(seconds*BLOCK_RATE)/BLOCK_RATE;
    if (this.loop && (position<this.loop.a || position>=this.loop.b)) this.loop=null;
    this.observeRecoveryStability(old);
    this.adaptive?.interrupt();
    this.finishNetwork(false);
    this.seekCount++;
    this.write(`Seek requested: ${position.toFixed(3)} s (request ${this.seekCount}).`);
    if (position === this.totalBlocks*BLOCK_SECONDS) {
      this.stopRun(old, 'ended');
      this.position = position;
      this.write('Seek reached song end; not an uninterrupted endurance run.');
      return this.pending ?? Promise.resolve();
    }
    return this.rebuild(old,position,'seek');
  }
  /** Shared seek/recovery pipeline; old work must settle before new allocation. */
  rebuild(old,position,kind,network=null) {
    const previous = this.pending;
    this.stopRun(old,'buffering',Boolean(network));
    this.position = position;
    const r = this.newRun(position);
    r.rebuildKind = kind;
    r.network=network;
    r.initialCapacityKnown = true;
    this.run = r;
    return this.launch(r, async () => {
      if (previous) await previous;
      if (!this.current(r)) return;
      if (kind==='recovery' && !network) {
        const delay = this.recoveryDelayMs*(this.recoveryBudget.incidentAttempts===1 ? 1 : SECOND_RECOVERY_BACKOFF);
        await abortableDelay(delay,r.controller.signal);
      }
      if (!this.current(r)) return;
      const limit = Math.min(this.blockLimit(), r.firstIndex+this.capacity);
      while (r.next < limit) {
        await this.reserveAndLoad(r);
        if (!this.current(r)) return;
      }
      if (network) network.combined(r.controller.signal).throwIfAborted();
      this.beginPlayback(r);
      r.rebuildKind = null;
      if (network) {r.network=null;this.finishNetwork(false);}
      if (kind==='recovery') {
        this.recoveries++;
        this.write(`Recovery ready: ${position.toFixed(3)} s.`);
      } else if (kind==='loop') this.write('Loop ready: '+position.toFixed(3)+' s.');
      else this.write(`Seek ready: ${position.toFixed(3)} s.`);
    });
  }
  current(r) { return this.run === r && !r.controller.signal.aborted; }
  launch(r, work) {
    // Defer execution so pending is set before asynchronous work can settle.
    const task = Promise.resolve().then(work).catch(error => {
      if (this.current(r)) this.fail(r, error);
    }).finally(() => {
      if (this.pending === task) this.pending = null;
      if (this.current(r) && this.state === 'playing') this.pump(r);
    });
    this.pending = task;
    return task;
  }
  async reserveAndLoad(r) {
    if (r.blocks.size >= this.capacity) throw new Error('Decoded block capacity exceeded.');
    const index = r.next++;
    const entry = {index, buffers: null, sources: new Set()};
    r.blocks.set(index, entry);
    this.stats.peakPcmBytes = Math.max(this.stats.peakPcmBytes, r.blocks.size * this.blockBytes);
    const started = this.loadNow();
    const signal=r.network ? r.network.combined(r.controller.signal) : r.controller.signal;
    const buffers = await this.loadBlock(index, signal);
    signal.throwIfAborted();
    if (!this.current(r)) return null;
    if (!Array.isArray(buffers) || buffers.length !== this.tracks ||
        buffers.some(b => b.sampleRate !== BLOCK_RATE || b.length !== BLOCK_SECONDS * BLOCK_RATE ||
          b.numberOfChannels !== 1)) throw new Error(`Invalid decoded block ${index + 1}.`);
    entry.buffers = buffers;
    entry.loadMs=Math.max(0,this.loadNow()-started);
    this.write(`Block ${index + 1}/${this.totalBlocks} loaded in ${(entry.loadMs/1000).toFixed(2)} s; reserved ${(r.blocks.size*this.blockBytes/1048576).toFixed(2)} MiB PCM.`);
    return entry;
  }
  schedule(r, entry) {
    const offset = Math.max(0, r.position-entry.index*BLOCK_SECONDS);
    const when = r.startTime + (entry.index * BLOCK_SECONDS + offset)/r.rate;
    // Every source is created before calling start; do not log in the start loop.
    for (let i = 0; i < this.tracks; i++) {
      const source = this.context.createBufferSource();
      source.buffer = entry.buffers[i];
      if(r.rate!==1) source.playbackRate.value=r.rate;
      entry.sources.add(source);
      source.connect(this.gains[i]);
      source.onended = () => this.sourceEnded(r, entry, source);
    }
    const lead = when - this.context.currentTime;
    if (lead < MIN_LEAD_SECONDS) throw new Error(`Underrun: block ${entry.index + 1} missed its scheduling deadline. Lead=${(lead * 1000).toFixed(1)} ms; minimum=${MIN_LEAD_SECONDS * 1000} ms.`);
    for (const source of entry.sources) source.start(when, offset);
    // Common audio-clock cutoff. No block beginning at or after B is scheduled.
    if (this.loop && entry.index+1===this.blockLimit()) {
      const cutoff=r.startTime+this.loop.b/r.rate;
      for (const source of entry.sources) source.stop(cutoff);
    }
    const remaining = when - this.context.currentTime;
    if (remaining < 0) throw new Error(`Underrun: block ${entry.index + 1} start calls crossed deadline. Lead=${(remaining * 1000).toFixed(1)} ms.`);
    entry.buffers = null; // BufferSources now own the decoded samples.
    this.stats.scheduled++;
    r.nextScheduled = entry.index+1;
    this.write(`Block ${entry.index + 1} scheduled at ${when.toFixed(3)} s; lead ${(when-this.context.currentTime).toFixed(3)} s; ${this.tracks} sources.`);
  }
  sourceEnded(r, entry, source) {
    source.onended = null;
    source.disconnect();
    entry.sources.delete(source);
    if (!this.current(r) || entry.sources.size) return;
    r.blocks.delete(entry.index);
    this.syncAdaptiveCapacity(r);
    if (entry.index*BLOCK_SECONDS >= r.position &&
        (!this.loop || (entry.index+1)*BLOCK_SECONDS<=this.loop.b)) this.completedIndices.add(entry.index);
    this.stats.completed = this.completedIndices.size;
    this.write(`Block ${entry.index + 1} ended; ${this.stats.completed}/${this.totalBlocks} complete.`);
    if (this.loop && r.nextScheduled===this.blockLimit() && !r.blocks.size) {
      // onended can precede the last processed output. Only drain the
      // existing stereo tail here, never time the cutoff with a UI clock.
      const end=this.scheduledEnd(r)+(this.bus?.latency??0);
      const wrap=()=>{
        if (!this.current(r) || !this.loop) return;
        const wait=end-this.context.currentTime;
        if (wait>0) {setTimeout(wrap,Math.max(5,wait*1000));return;}
        this.observeRecoveryStability(r);
        this.write('Loop wrap at '+this.loop.b+' s.');
        this.rebuild(r,this.loop.a,'loop');
      };
      wrap();
      return;
    }
    if (r.nextScheduled === this.totalBlocks && r.blocks.size === 0) {
      if(r.release) {
        // Keep the last overlap alive until the audio clock drains it.
        const end=r.startTime+this.totalBlocks*r.blockTime+this.bus.latency+0.05;
        const drain=()=>{
          if(!this.current(r)) return;
          if(this.context.currentTime<end) {setTimeout(drain,20);return;}
          r.release();
          this.finishPlayback();
        };
        drain();
      } else this.finishPlayback();
      return;
    }
    this.pump(r);
  }
  finishPlayback() {
      this.position = this.totalBlocks * BLOCK_SECONDS;
      this.run = null;
      this.state = 'ended';
      this.write(this.seekCount ? 'Playback reached end after seek.' :
        this.recoveryAttempts ? 'Playback reached end after recovery.' : 'Test complete; all blocks ended.');
  }
  pump(r) {
    if (!this.current(r) || this.pending || r.network || r.next >= this.blockLimit() || r.blocks.size >= this.capacity) return;
    this.launch(r, async () => {
      if (!this.current(r)) return;
      const entry = await this.reserveAndLoad(r);
      if (this.current(r)) {
        this.schedule(r, entry);
        if (this.adaptive && this.context.state==='running' && !r.network && !r.rebuildKind) {
          const leadMs=(r.startTime+entry.index*r.blockTime-this.context.currentTime)*1000;
          this.applyBufferDecision(r,this.adaptive.observe({loadMs:entry.loadMs,leadMs,
            audioTime:this.context.currentTime}));
        } else this.adaptive?.interrupt();
      }
    });
  }
  /** Never evict scheduled audio. A shrink stops new reservations until
   * the existing sources end; a grow allows the existing pump to refill. */
  syncAdaptiveCapacity(r) {
    if(this.adaptive)this.capacity=Math.max(this.adaptive.target,r?.blocks.size??0);
  }
  applyBufferDecision(r,decision) {
    if(!decision)return;
    this.syncAdaptiveCapacity(r);
    this.write(`Adaptive buffer: ${decision.from}->${decision.to} blocks; reason=${decision.reason}; load=${decision.loadMs??'n/a'} ms; lead=${decision.leadMs??'n/a'} ms.`);
  }
  /** Only actual scheduled audio-clock advancement counts. Pause freezes
   * the context; buffering, seek jumps and late watchdog time do not count. */
  observeRecoveryStability(r) {
    if (this.state!=='playing' || !r || r.network || r.startTime === null ||
        this.context.state!=='running') return;
    if (this.recoveryBudget.observe(this.context.currentTime,this.scheduledEnd(r)))
      this.write(`Recovery budget rearmed after ${RECOVERY_STABLE_SECONDS} s of stable playback.`);
  }
  /** HTTP retry notifications are diagnostic-only for the audio graph.
   * Do not let an unstable connection silently rearm the incident budget. */
  noteHttpRetry() {
    this.adaptive?.interrupt();
    const r = this.run;
    this.observeRecoveryStability(r);
    if (this.state==='playing' && r && r.startTime!==null)
      this.recoveryBudget.httpRetry(Math.max(this.context.currentTime,r.startTime+r.firstTime));
  }
  /** Called by a UI timer as a watchdog; scheduling itself uses audio time. */
  check() {
    if(this.context.state!=='running')this.adaptive?.interrupt();
    const r = this.run;
    this.observeRecoveryStability(r);
    if (r?.network && this.current(r)) this.updateDrainState(r);
    if (this.state === 'playing' && r && !r.network && r.nextScheduled < this.blockLimit()) {
      const when = r.startTime + r.nextScheduled * r.blockTime;
      const clock = this.context.currentTime;
      if (clock >= when - (this.probeServer ? 0 : MIN_LEAD_SECONDS))
        this.fail(r, new Error(`Underrun: next block ${r.nextScheduled + 1} was not ready. Lead=${((when-clock)*1000).toFixed(1)} ms; minimum=${MIN_LEAD_SECONDS * 1000} ms.`));
    }
    return this.snapshot();
  }
  /** Unscheduled failed/partial blocks are never reused. Old scheduled
   * sources stay connected; the next transfer starts at the missing index. */
  discardUnscheduled(r) {
    for (const [index,entry] of r.blocks) {
      if (index<r.nextScheduled) continue;
      for (const source of entry.sources) {
        source.onended=null;
        try {source.stop();} catch { /* not yet started */ }
        source.disconnect();
      }
      entry.buffers=null;entry.sources.clear();r.blocks.delete(index);
    }
    r.next=r.nextScheduled;
  }
  finishNetwork(seamless) {
    const network=this.networkIncident;
    if (!network) return;
    this.networkStats.networkWaitMs+=network.elapsed();
    if (seamless) this.networkStats.networkSeamless++;
    this.networkIncident=null;
  }
  updateDrainState(r) {
    if (r.startTime===null || this.state!=='playing') return;
    if (this.context.currentTime >= r.startTime+r.nextScheduled*r.blockTime) {
      this.state='buffering';
      r.rebuildKind='network';
      this.networkStats.networkDrains++;
      this.write(`Network buffer exhausted at ${(r.nextScheduled*BLOCK_SECONDS).toFixed(3)} s.`);
    }
  }
  networkFailure(r,error) {
    if (!this.current(r)) return;
    const prior=this.pending;
    const network=this.networkIncident ?? new NetworkWindow({
      timeoutMs:this.networkTimeoutMs,rebuildMs:this.networkRebuildMs,intervalMs:this.probeIntervalMs
    });
    if (!this.networkIncident) {
      this.networkIncident=network;
      this.networkStats.networkIncidents++;
      this.applyBufferDecision(r,this.adaptive?.incident());
      this.write(`Network waiting: ${this.snapshot().remainingAudio.toFixed(3)} s scheduled audio remaining.`);
    }
    this.lastIncident=String(error.message??error);
    this.error='';
    this.recoveryBudget.interrupted();
    r.network=network;
    if (r.startTime===null) r.rebuildKind='network';
    this.updateDrainState(r);
    // A watchdog can arrive during a non-abortable load. If the grid has
    // already run out, cancel that segment and wait for settlement before
    // probing; don't race a second loader against it.
    if (prior && r.startTime!==null && this.state==='buffering') {
      // For an error thrown by that very load, the promise is already
      // settling. For a watchdog, a pending load must be canceled.
      if (String(error.message??error).startsWith('Underrun: next block')) {
        const position=r.nextScheduled*BLOCK_SECONDS;
        this.stopRun(r,'buffering',true);
        this.position=position;
        const next=this.newRun(position);
        next.initialCapacityKnown=true;next.rebuildKind='network';next.network=network;
        this.run=next;
        this.launch(next,async()=>{
          await prior;
          if (this.current(next)) await this.awaitNetwork(next,network);
        });
        return;
      }
    }
    this.launch(r,async()=>{
      if (prior) await prior;
      if (!this.current(r)) return;
      this.discardUnscheduled(r);
      await this.awaitNetwork(r,network);
    });
  }
  async awaitNetwork(r,network) {
    for (;;) {
      await network.waitForServer(this.probeServer,r.controller.signal,()=>{
        this.networkStats.networkProbes++;
        this.write('Network probe: checking server.');
      });
      if (!this.current(r)) return;
      const signal=network.combined(r.controller.signal);
      this.write('Network probe: server reachable.');
      this.write('Network reconstruction window: '+this.networkRebuildMs/1000+' s maximum from first reachable probe.');
      const boundary=r.startTime===null ? null : r.startTime+r.nextScheduled*r.blockTime;
      // If enough of the original timeline remains, retry only the missing
      // block, not the already scheduled audio. Check lead again after load.
      if (boundary!==null && this.state==='playing' &&
          boundary-this.context.currentTime>=MIN_LEAD_SECONDS) {
        try {
          const entry=await this.reserveAndLoad(r);
          if (!this.current(r)) return;
          if (boundary-this.context.currentTime>=MIN_LEAD_SECONDS) {
            this.schedule(r,entry);
            r.network=null;r.rebuildKind=null;
            this.finishNetwork(true);
            this.recoveryBudget.playbackStarted(this.context.currentTime);
            this.write('Network recovered without interrupting playback.');
            return;
          }
          this.discardUnscheduled(r);
        } catch (error) {
          signal.throwIfAborted();
          if (!(error instanceof TransientHttpError) && !String(error.message??error).startsWith('Underrun')) throw error;
          this.lastIncident=String(error.message??error);
          if (this.lastIncident.startsWith('Underrun')) this.stats.underruns++;
          this.write(this.lastIncident);
          this.discardUnscheduled(r);
          continue;
        }
      }
      // Wait through the remaining (possibly very short) audible tail.
      // Paused context does not advance; Stop/seek/deadline cancels the wait.
      if (boundary!==null) {
        while (this.context.state==='running' && this.context.currentTime<boundary) await abortableDelay(50,signal);
        this.updateDrainState(r);
      }
      signal.throwIfAborted();
      if (!this.current(r)) return;
      const position=boundary===null?r.position:this.context.currentTime<boundary
        ? Math.floor(this.snapshot().elapsed*BLOCK_RATE)/BLOCK_RATE : r.nextScheduled*BLOCK_SECONDS;
      const budget=this.recoveryBudget.take();
      if (!budget.allowed) {this.manualReconnectAvailable=true;throw new Error(`Recovery refused: ${budget.reason}.`);}
      this.recoveryAttempts++;
      this.write(`Recovery requested: ${position.toFixed(3)} s (attempt ${budget.attempt}/${this.maxRecoveries}; cumulative=${this.recoveryAttempts}).`);
      // Do not await: rebuild waits for the current task to settle.
      this.rebuild(r,position,'recovery',network);
      return;
    }
  }
  fail(r, error) {
    if (!this.current(r)) return;
    this.observeRecoveryStability(r);
    this.error = String(error.message ?? error);
    const underrun = this.error.startsWith('Underrun');
    if (underrun) this.stats.underruns++;
    this.write(this.error);
    const transient = underrun || error instanceof TransientHttpError;
    if (this.networkIncident?.expired) {
      this.manualReconnectAvailable=true;
      if(this.networkIncident.phase==='discovery')this.networkStats.networkDiscoveryTimeouts++;
      else this.networkStats.networkRebuildTimeouts++;
      this.error='Network recovery timed out during '+this.networkIncident.phase+' ('+this.networkIncident.elapsed().toFixed(0)+' ms incident).';
      this.write(this.error);
      this.stopRun(r,'error');
      return;
    }
    if (this.probeServer && this.maxRecoveries && transient && r.initialCapacityKnown &&
        (this.state==='playing' || r.rebuildKind || r.network)) {
      this.networkFailure(r,error);
      return;
    }
    // A late watchdog may run after the scheduled grid ran out. Never skip
    // unplayed audio: cap the restart position at the next unscheduled block.
    if (transient && r.initialCapacityKnown && (this.state==='playing' || r.rebuildKind)) {
      const elapsed = this.snapshot().elapsed;
      const boundary = r.nextScheduled*BLOCK_SECONDS;
      const position = Math.floor(Math.min(elapsed,Math.max(boundary,r.position))*BLOCK_RATE)/BLOCK_RATE;
      if (position < this.totalBlocks*BLOCK_SECONDS) {
        const budget = this.recoveryBudget.take();
        if (!budget.allowed) {
          this.write(`Recovery refused: ${budget.reason}.`);
          this.stopRun(r,'error');
          return;
        }
        this.lastIncident = this.error;
        this.error = '';
        this.recoveryAttempts++;
        this.write(`Recovery requested: ${position.toFixed(3)} s (attempt ${budget.attempt}/${this.maxRecoveries}; cumulative=${this.recoveryAttempts}).`);
        // Do not await here: rebuild waits for the failed task to settle.
        this.rebuild(r,position,'recovery');
        return;
      }
    }
    this.stopRun(r, 'error');
  }
  stopRun(r, state, preserveNetwork=false) {
    r.release?.();
    if (!preserveNetwork) this.finishNetwork(false);
    this.recoveryBudget.interrupted();
    this.position = this.snapshot().elapsed;
    this.run = null;
    r.controller.abort();
    for (const entry of r.blocks.values()) {
      for (const source of entry.sources) {
        source.onended = null;
        try { source.stop(); } catch { /* not started/already ended */ }
        source.disconnect();
      }
      entry.sources.clear();
      entry.buffers = null;
    }
    r.blocks.clear();
    this.syncAdaptiveCapacity(null);
    this.adaptive?.interrupt();
    this.state = state;
  }
  /** Explicit user action after a terminal network wait; reuse the chosen
   * codec, gains, pause and position. New incident window, same rolling cap.
   */
  reconnect() {
    if (!this.manualReconnectAvailable || this.state!=='error' || this.pending || this.run)
      throw new Error('No interrupted network run to reconnect.');
    this.manualReconnectAvailable=false;
    this.manualReconnects++;
    this.recoveryBudget.resetIncident();
    this.error='';
    const r=this.newRun(this.position);
    r.initialCapacityKnown=true;r.rebuildKind='network';
    this.run=r;this.state='buffering';
    this.write(`Manual reconnect requested at ${this.position.toFixed(3)} s.`);
    this.networkFailure(r,new TransientHttpError('Manual reconnect'));
    return this.pending;
  }
  stop() {
    this.manualReconnectAvailable=false;
    if (this.run) this.stopRun(this.run, 'stopped');
    this.loop=null;
  }
  dispose() {
    this.stop();
    this.outputRouter.dispose();
    this.state = 'disposed';
  }
}

