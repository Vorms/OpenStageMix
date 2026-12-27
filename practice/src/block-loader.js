// SPDX-License-Identifier: Apache-2.0
import {BLOCK_RATE, BLOCK_SECONDS} from './block-engine.js';

const WAV_BYTES = 44 + BLOCK_RATE * BLOCK_SECONDS * 2;

/** Load one generated block, track by track, never the complete song.
 * Decoding is not abortable, so check cancellation before/after each decode.
 */
export async function loadWavBlock(context, index, tracks, signal, fetcher = fetch) {
  const buffers = [];
  for (let i = 1; i <= tracks; i++) {
    signal.throwIfAborted();
    const path = `./fixtures/blocks/block-${String(index).padStart(3,'0')}/track-${String(i).padStart(2,'0')}.wav`;
    const response = await fetcher(path, {signal, cache: 'no-store'});
    if (!response.ok) throw new Error(`Cannot load block ${index + 1}, track ${i}: HTTP ${response.status}`);
    const size = response.headers.get('Content-Length');
    if (size !== null && Number(size) !== WAV_BYTES) throw new Error(`Wrong WAV size in block ${index + 1}, track ${i}`);
    const encoded = await response.arrayBuffer();
    signal.throwIfAborted();
    if (encoded.byteLength !== WAV_BYTES) throw new Error(`Wrong WAV size in block ${index + 1}, track ${i}`);
    const buffer = await context.decodeAudioData(encoded);
    signal.throwIfAborted();
    if (buffer.length !== BLOCK_RATE * BLOCK_SECONDS || buffer.sampleRate !== BLOCK_RATE || buffer.numberOfChannels !== 1)
      throw new Error(`Wrong decoded format in block ${index + 1}, track ${i}`);
    buffers.push(buffer);
  }
  return buffers;
}
