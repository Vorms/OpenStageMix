// SPDX-License-Identifier: Apache-2.0
import {BLOCK_RATE, BLOCK_SECONDS} from './block-engine.js';
import {TransientHttpError, isTransientStatus, withHttpRetry} from './http-recovery.js';
import {BlockLoadDiagnostics} from './block-load-diagnostics.js';

const WAV_BYTES = 44 + BLOCK_RATE * BLOCK_SECONDS * 2;

/** Load one generated block, track by track, never the complete song.
 * Decoding is not abortable, so check cancellation before/after each decode.
 * Optional diagnostics.log and diagnostics.now (monotonic milliseconds)
 * observe fetch/body/decode timing without changing the load sequence.
 */
export function loadWavBlock(context, index, tracks, signal, fetcher = fetch, diagnostics = {}) {
  return loadFixtureBlock(context, index, tracks, signal, fetcher, diagnostics, {
    path: (block, track) => fixturePath('blocks', 'wav', block, track),
    validSize: size => size === WAV_BYTES,
    format: 'WAV', maxBytes: WAV_BYTES,
    normalize: buffer => {
      if (buffer.length !== BLOCK_RATE * BLOCK_SECONDS || buffer.sampleRate !== BLOCK_RATE || buffer.numberOfChannels !== 1)
        throw new Error('Wrong decoded format');
      return buffer;
    }
  });
}

/** Fixed fixture path (zero-based block, one-based track). */
export function fixturePath(directory, extension, index, track) {
  return `./fixtures/${directory}/block-${String(index).padStart(3,'0')}/track-${String(track).padStart(2,'0')}.${extension}`;
}

/** Read a real response in bounded chunks for parallel acquisition.
 * Keep the existing arrayBuffer path for the sequential reference and mocks.
 */
async function readEncoded(response, signal, maxBytes, bounded) {
  if (!bounded || !response.body?.getReader) return response.arrayBuffer();
  const reader = response.body.getReader(), chunks = [];
  let length = 0;
  try {
    while (true) {
      signal.throwIfAborted();
      const {done,value} = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > maxBytes) throw new Error('Encoded track exceeds size limit');
      chunks.push(value);
    }
    const data = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) { data.set(chunk,offset); offset += chunk.byteLength; }
    return data.buffer;
  } finally {
    try { await reader.cancel(); } catch { /* response already closed or aborted */ }
    reader.releaseLock();
  }
}

async function networkOperation(operation, signal, description) {
  try { return await operation(); }
  catch (error) {
    signal.throwIfAborted();
    if (error instanceof TypeError || error?.name === 'NetworkError')
      throw new TransientHttpError(description);
    throw error;
  }
}

async function acquire(index, track, signal, fetcher, spec, timing, bounded) {
  signal.throwIfAborted();
  timing?.beginTrack(track);
  const response = await networkOperation(()=>fetcher(spec.path(index,track), {signal, cache:'no-store'}),signal,'HTTP headers network failure');
  signal.throwIfAborted();
  timing?.transition(track,'headers-validation');
  if (!response.ok) {
    const message = `Cannot load block ${index+1}, track ${track}: HTTP ${response.status}`;
    throw isTransientStatus(response.status) ? new TransientHttpError(message) : new Error(message);
  }
  const size = response.headers.get('Content-Length');
  if (size !== null && !spec.validSize(Number(size))) throw new Error(`Wrong ${spec.format} size in block ${index+1}, track ${track}`);
  timing?.transition(track,'body');
  const encoded = await networkOperation(()=>readEncoded(response,signal,spec.maxBytes,bounded),signal,'HTTP body network failure');
  timing?.transition(track,'body-validation');
  signal.throwIfAborted();
  const bytes = encoded.byteLength;
  if (!spec.validSize(bytes) || (size !== null && Number(size) !== bytes))
    throw new Error(`Wrong ${spec.format} size in block ${index+1}, track ${track}`);
  return {track,encoded,bytes};
}

async function decode(context,index,item,signal,spec,timing) {
  signal.throwIfAborted();
  timing?.transition(item.track,'decode');
  const buffer = await context.decodeAudioData(item.encoded);
  timing?.transition(item.track,'decoded-validation');
  signal.throwIfAborted();
  let normalized;
  try { normalized = spec.normalize(buffer); }
  catch (error) { throw new Error(`${error.message} in block ${index+1}, track ${item.track}`); }
  timing?.complete(item.track,item.bytes);
  return normalized;
}

/** Download one bounded batch at a time; decode strictly in track order.
 * The default (1) retains the reference HTTP/decode sequence. For N>1,
 * no more than N requests or N encoded payloads are held in the batch.
 * Abort siblings on first failure and await settlement before releasing
 * the block reservation. No asynchronous decoding of multiple tracks.
 */
export async function loadFixtureBlock(context,index,tracks,signal,fetcher,
    {log,now=()=>performance.now(),parallel=1,progress,httpRetry},spec) {
  if (![1,2,4,8].includes(parallel)) throw new RangeError('Invalid HTTP parallelism');
  const timing = typeof log==='function' ? new BlockLoadDiagnostics(index,tracks,log,now,parallel) : null;
  const controller = parallel>1 ? new AbortController() : null;
  const boundedSignal = controller ? AbortSignal.any([signal,controller.signal]) : signal;
  const onAbort = () => timing?.interrupt('aborted');
  if (timing) signal.addEventListener('abort',onAbort,{once:true});
  const buffers = [];
  const receive = (track, requestSignal) => httpRetry ?
    withHttpRetry(attemptSignal=>acquire(index,track,attemptSignal,fetcher,spec,timing,true),requestSignal,{
      ...httpRetry,onRetry:(attempt,reason)=>{
        timing?.write(`[load] Block ${index+1} track ${track}: HTTP retry ${attempt}; ${reason}.`);
        httpRetry.onRetry?.(attempt,reason);
      }
    }) : acquire(index,track,requestSignal,fetcher,spec,timing,parallel>1);
  const notify = () => { try { progress?.({index,decoded:buffers.length,tracks}); } catch { /* observer only */ } };
  try {
    notify();
    for (let first=1;first<=tracks;first+=parallel) {
      boundedSignal.throwIfAborted();
      if (parallel===1) {
        const started = now();
        const item = await receive(first,signal);
        timing?.batch(now()-started,item.bytes);
        buffers.push(await decode(context,index,item,signal,spec,timing));
        notify();
        continue;
      }
      const started = now();
      let firstError;
      const batch = Array.from({length:Math.min(parallel,tracks-first+1)},(_,i)=>
        receive(first+i,boundedSignal).then(item=>{
          timing?.transition(item.track,'queued');
          return item;
        }).catch(error=>{
          if (!firstError) {
            firstError=error;
            timing?.interrupt(signal.aborted ? 'aborted' : 'failed');
            controller.abort(error);
          }
          throw error;
        }));
      const settled = await Promise.allSettled(batch);
      signal.throwIfAborted();
      if (firstError) throw firstError;
      const items = settled.map(result=>result.value);
      timing?.batch(now()-started,items.reduce((sum,item)=>sum+item.bytes,0));
      for (const item of items) {
        buffers.push(await decode(context,index,item,boundedSignal,spec,timing));
        item.encoded=null;
        notify();
      }
    }
    timing?.finish();
    return buffers;
  } catch (error) {
    timing?.interrupt(signal.aborted ? 'aborted' : 'failed');
    controller?.abort(error);
    throw error;
  } finally {
    if (timing) signal.removeEventListener('abort',onAbort);
  }
}

