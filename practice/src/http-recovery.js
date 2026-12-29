// SPDX-License-Identifier: Apache-2.0
/** Retry only transport failures; invalid audio, cancellation and permanent
 * HTTP errors must be handled by the caller, never hidden by retry. */
export class TransientHttpError extends Error {
  constructor(message) { super(message); this.name = 'TransientHttpError'; }
}

export function isTransientStatus(status) {
  return [408, 500, 502, 503, 504].includes(status);
}

/** Wait no longer than the selected delay, with immediate cancellation. */
export function abortableDelay(ms, signal) {
  signal.throwIfAborted();
  return new Promise((resolve,reject)=>{
    const finish = () => { signal.removeEventListener('abort',abort); resolve(); };
    const timer = setTimeout(finish,ms);
    const abort = () => { clearTimeout(timer); signal.removeEventListener('abort',abort); reject(signal.reason); };
    signal.addEventListener('abort',abort,{once:true});
  });
}

/** An attempt's deadline covers both response headers and its complete body.
 * The underlying Fetch request must honor AbortSignal (native browser Fetch
 * does); await settlement before retrying, never leave orphan transfers.
 * A playback segment's cancellation always takes precedence over timeout.
 */
export async function withHttpRetry(attempt, signal, {
  timeoutMs=3000, retries=1, delayMs=200, onRetry=()=>{}
}={}) {
  if (!Number.isFinite(timeoutMs) || timeoutMs<=0 || !Number.isInteger(retries) ||
      retries<0 || retries>1 || !Number.isFinite(delayMs) || delayMs<0)
    throw new RangeError('Invalid HTTP retry policy');
  for (let n=0;;n++) {
    signal.throwIfAborted();
    const controller = new AbortController();
    const bounded = AbortSignal.any([signal,controller.signal]);
    const timer = setTimeout(()=>controller.abort(new TransientHttpError('HTTP attempt timed out')),timeoutMs);
    let failure;
    try {
      const result = await attempt(bounded);
      bounded.throwIfAborted();
      return result;
    } catch (error) {
      signal.throwIfAborted();
      failure = controller.signal.aborted ? controller.signal.reason : error;
      if (!(failure instanceof TransientHttpError) || n>=retries) throw failure;
    } finally {
      clearTimeout(timer);
      controller.abort(); // also release any unread HTTP response body
    }
    try { onRetry(n+1,failure.message); } catch { /* diagnostic only */ }
    await abortableDelay(delayMs,signal);
  }
}
