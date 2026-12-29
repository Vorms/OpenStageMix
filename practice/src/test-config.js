// SPDX-License-Identifier: Apache-2.0
/** Engineering overrides are only accepted with an explicit test format.
 * Invalid/duplicate values cannot increase memory or concurrency.
 */
export function parseTestConfig(search='') {
  const params = new URLSearchParams(search);
  const one = key => params.getAll(key).length === 1 ? params.get(key) : null;
  const test = one('test');
  if (!['wav','m4a'].includes(test))
    return {format:null,buffer:null,parallel:1,debug:false};
  const buffer = one('buffer'), parallel = one('parallel');
  return {format:test,buffer:buffer==='auto' ? null : ['2','3','4'].includes(buffer) ? Number(buffer) : 2,
    parallel:['1','2','4','8'].includes(parallel) ? Number(parallel) : 1,debug:one('debug')==='1'};
}

