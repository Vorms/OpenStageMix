// SPDX-License-Identifier: Apache-2.0
const DEMO_NAMES = ['click.m4a', 'melody.m4a', 'octave.m4a'];

/**
 * Fetch the three bundled demonstration tracks from the same static server.
 * Returns File objects so the regular decoding and validation path is reused.
 * @param {typeof fetch} fetcher HTTP fetch function (injectable for tests).
 * @returns {Promise<File[]>} Tracks in click, melody, octave order.
 */
export async function loadDemoFiles(fetcher = fetch) {
  const files = [];
  for (const name of DEMO_NAMES) {
    const response = await fetcher('./examples/public-domain/' + name);
    if (!response.ok) throw new Error(`Cannot load ${name} (HTTP ${response.status}).`);
    const blob = await response.blob();
    files.push(new File([blob], name, {type: blob.type}));
  }
  return files;
}
