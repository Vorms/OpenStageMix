// SPDX-License-Identifier: Apache-2.0
export const LEGACY_DB = -30.1;
export const amplitude = db => 10 ** (db / 20);
export const fader = x => x <= .5 ? (2*x)**3 : amplitude(12*(x-.5));
export const masterGain = db => db === -Infinity ? 0 : amplitude(db);

const targets = new WeakMap();
/** Hold ongoing automation at this context time. Never restart unchanged ramps. */
export function setSmooth(param, value, context, now = context.currentTime) {
  const initial = !targets.has(param);
  if (targets.get(param) === value) return;
  targets.set(param, value);
  if (initial || context.state !== 'running' || !param.linearRampToValueAtTime) {
    param.cancelScheduledValues?.(now);
    param.setValueAtTime(value, now);
    return;
  }
  if (param.cancelAndHoldAtTime) param.cancelAndHoldAtTime(now);
  else {
    const current = param.value;
    param.cancelScheduledValues(now);
    param.setValueAtTime(current, now);
  }
  param.linearRampToValueAtTime(value, now + .005);
}
