// SPDX-License-Identifier: Apache-2.0
export const WAV_BUDGET_MS = 2500;
import {MAX_ADAPTIVE_BLOCKS} from "./block-engine.js";

/** Conservative startup target; a larger buffer cannot fix sustained slow links. */
export function initialBlockTarget(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds < 0) throw new RangeError('Invalid timing');
  return milliseconds <= 2500 ? 2 : milliseconds <= 4000 ? 3 : MAX_ADAPTIVE_BLOCKS;
}

/** Only interchangeable if both copies belong to the exact same prepared manifest. */
export function availableFormats(wav, m4a) {
  if (wav && m4a && typeof wav.bundleKey === 'string' && wav.bundleKey === m4a.bundleKey) return ['wav','m4a'];
  if (wav) return ['wav'];
  if (m4a) return ['m4a'];
  return [];
}

/** Select once, using the actual first decoded block; never mix formats in one run. */
export class AutomaticBlockLoader {
  constructor({formats, loaders, now = ()=>performance.now(), log = ()=>{}, selected = ()=>{}}) {
    if (!formats.length || formats.some(f=>typeof loaders[f] !== 'function'))
      throw new Error('No prepared audio format.');
    this.formats = formats;
    this.loaders = loaders;
    this.now = now;
    this.log = log;
    this.selected = selected;
    this.format = null;
    this.target = 2;
  }
  async attempt(format, index, signal) {
    signal.throwIfAborted();
    const t = this.now();
    // Bound startup attempts even when a weak link stalls. The decoder is
    // not abortable; its loader checks the signal before and after decode.
    const bounded = AbortSignal.any([signal, AbortSignal.timeout(15000)]);
    const buffers = await this.loaders[format](index,bounded);
    signal.throwIfAborted();
    const elapsed = this.now()-t;
    this.log(`Startup ${format.toUpperCase()}: first block prepared in ${elapsed.toFixed(0)} ms.`);
    return {buffers,elapsed};
  }
  choose(format, result) {
    this.format = format;
    this.target = initialBlockTarget(result.elapsed);
    this.log(`Automatic format: ${format.toUpperCase()}; initial PCM target=${this.target} blocks.`);
    this.selected(format,this.target);
    return result.buffers;
  }
  async load(index, signal) {
    if (this.format) return this.loaders[this.format](index,signal);
    if (index !== 0) throw new Error('Startup selection requires block 1.');
    if (this.formats.length === 1) {
      const format = this.formats[0];
      return this.choose(format,await this.attempt(format,index,signal));
    }
    let wav;
    try {
      wav = await this.attempt('wav',index,signal);
      if (wav.elapsed <= WAV_BUDGET_MS) return this.choose('wav',wav);
      this.log('WAV startup margin insufficient; testing AAC.');
    } catch (error) {
      signal.throwIfAborted();
      this.log('WAV startup failed; testing AAC: '+String(error.message??error));
    }
    // Release logical reference before decoding the alternative.
    wav = undefined;
    try {
      return this.choose('m4a',await this.attempt('m4a',index,signal));
    } catch (error) {
      signal.throwIfAborted();
      this.log('AAC startup failed; retrying WAV: '+String(error.message??error));
      return this.choose('wav',await this.attempt('wav',index,signal));
    }
  }
}
