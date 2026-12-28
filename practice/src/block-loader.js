// SPDX-License-Identifier: Apache-2.0
import {BLOCK_RATE, BLOCK_SECONDS} from './block-engine.js';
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
    format: 'WAV',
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

/** Shared sequential acquisition and timing. Format-specific normalization
 * must return a buffer on the engine's exact PCM grid or throw.
 */
export async function loadFixtureBlock(context, index, tracks, signal, fetcher,
    {log, now}, spec) {
  const timing = typeof log === 'function' ? new BlockLoadDiagnostics(index, tracks, log, now) : null;
  const onAbort = () => timing.interrupt('aborted');
  if (timing) signal.addEventListener('abort', onAbort, {once: true});
  const buffers = [];
  try {
    for (let i = 1; i <= tracks; i++) {
      signal.throwIfAborted();
      const path = spec.path(index,i);
      timing?.beginTrack(i);
      const response = await fetcher(path, {signal, cache: 'no-store'});
      timing?.transition('headers-validation');
      if (!response.ok) throw new Error(`Cannot load block ${index + 1}, track ${i}: HTTP ${response.status}`);
      const size = response.headers.get('Content-Length');
      if (size !== null && !spec.validSize(Number(size))) throw new Error(`Wrong ${spec.format} size in block ${index + 1}, track ${i}`);
      timing?.transition('body');
      const encoded = await response.arrayBuffer();
      timing?.transition('body-validation');
      signal.throwIfAborted();
      const bytes = encoded.byteLength;
      if (!spec.validSize(bytes) || (size !== null && Number(size) !== bytes)) throw new Error(`Wrong ${spec.format} size in block ${index + 1}, track ${i}`);
      timing?.transition('decode');
      const buffer = await context.decodeAudioData(encoded);
      timing?.transition('decoded-validation');
      signal.throwIfAborted();
      try { buffers.push(spec.normalize(buffer)); }
      catch (error) { throw new Error(`${error.message} in block ${index + 1}, track ${i}`); }
      timing?.complete(bytes);
    }
    timing?.finish();
    return buffers;
  } catch (error) {
    timing?.interrupt(signal.aborted ? 'aborted' : 'failed');
    throw error;
  } finally {
    if (timing) signal.removeEventListener('abort', onAbort);
  }
}
