// SPDX-License-Identifier: Apache-2.0
import {BLOCK_RATE, BLOCK_SECONDS} from './block-engine.js';
import {fixturePath, loadFixtureBlock} from './block-loader.js';

const FRAMES = BLOCK_RATE * BLOCK_SECONDS;
const PAD_FRAMES = (1024 - FRAMES % 1024) % 1024;
const ENCODED_FRAMES = FRAMES + PAD_FRAMES;
const MAX_BYTES = 256 * 1024;
const MARKERS = [BLOCK_RATE, 4 * BLOCK_RATE];
const SEARCH_RADIUS = 4096;
const MAX_MARKER_ERROR = 48; // 1 ms at 48 kHz
const validSize = bytes => Number.isInteger(bytes) && bytes > 0 && bytes <= MAX_BYTES;

function validatePadded(buffer) {
  if (buffer.sampleRate !== BLOCK_RATE || buffer.numberOfChannels !== 1 || buffer.length !== ENCODED_FRAMES)
    throw new Error(`M4A decoded grid: got ${buffer.length} frames, ${buffer.sampleRate} Hz, ${buffer.numberOfChannels} ch; expected ${ENCODED_FRAMES} frames, ${BLOCK_RATE} Hz, mono`);
  return buffer;
}

/** Validate the two energy centroids of the generated AAC alignment probe.
 * This detects a decoder that includes encoder priming or shifts the grid.
 * It does not establish sample-identical waveforms or seam transparency.
 */
export function validateM4aProbe(buffer) {
  const data = validatePadded(buffer).getChannelData(0);
  return MARKERS.map(center => {
    let energy = 0, moment = 0;
    for (let offset = -SEARCH_RADIUS; offset <= SEARCH_RADIUS; offset++) {
      const power = data[center + offset] ** 2;
      energy += power;
      moment += offset * power;
    }
    const error = moment / energy;
    if (energy < 1 || !Number.isFinite(error) || Math.abs(error) >= MAX_MARKER_ERROR)
      throw new Error(`M4A alignment probe marker at frame ${center} failed (energy=${energy.toFixed(3)}, offset=${error.toFixed(2)} frames)`);
    return error;
  });
}

/** Per-run loader for the explicitly padded fixture set, not generic AAC.
 * Before loading any playback block, validate the current decoder with a
 * separate probe encoded using the same AAC profile and explicit padding.
 * Only the known 640-frame tail is discarded, never unknown priming.
 */
export function createM4aLoader(context, tracks, fetcher = fetch, diagnostics = {}) {
  let verified = false;
  const spec = {
    path: (block, track) => fixturePath('blocks-m4a', 'm4a', block, track),
    format: 'M4A', validSize, maxBytes: MAX_BYTES,
    normalize: buffer => {
      validatePadded(buffer);
      const trimmed = context.createBuffer(1, FRAMES, BLOCK_RATE);
      trimmed.copyToChannel(buffer.getChannelData(0).subarray(0, FRAMES), 0);
      return trimmed;
    }
  };
  const write = message => { try { diagnostics.log?.(message); } catch { /* diagnostic only */ } };
  return async (index, signal) => {
    if (!verified) {
      if (index !== 0) throw new Error('M4A requires an alignment probe before block 1.');
      write('M4A alignment probe: testing decoder before playback.');
      try {
        const [probe] = await loadFixtureBlock(context, 0, 1, signal, fetcher, {httpRetry:diagnostics.httpRetry}, {
          ...spec, path: () => './fixtures/blocks-m4a/probe.m4a', normalize: validatePadded
        });
        const offsets = validateM4aProbe(probe);
        verified = true;
        write(`M4A alignment probe passed: marker offsets=${offsets.map(x=>x.toFixed(2)).join(', ')} frames; decoder=${ENCODED_FRAMES} frames, explicit tail=${PAD_FRAMES} frames.`);
      } catch (error) {
        signal.throwIfAborted();
        throw new Error(`M4A alignment probe failed: ${error.message ?? error}`);
      }
    }
    return loadFixtureBlock(context, index, tracks, signal, fetcher, diagnostics, spec);
  };
}

