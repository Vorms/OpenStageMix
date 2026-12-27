// SPDX-License-Identifier: Apache-2.0
const DEMO_NAMES = ['click.m4a', 'melody.m4a', 'octave.m4a'];

/**
 * Fetch the three bundled demonstration tracks from the same static server.
 * Returns File objects so the regular decoding and validation path is reused.
 * @param {typeof fetch} fetcher HTTP fetch function (injectable for tests).
 * @returns {Promise<File[]>} Tracks in click, melody, octave order.
 */
export async function loadDemoFiles(fetcher = fetch) {
  return fetchFiles('./examples/public-domain/', DEMO_NAMES, fetcher);
}

// Test-only profiles use the existing generator's numbered mono WAV files.
const TEST_PROFILES = Object.freeze({
  '8x60': {directory: 'device-60s', count: 8},
  '16x30': {directory: 'device-30s', count: 16},
});

/**
 * Fetch a fixed, locally generated device-test profile from the static server.
 * @param {'8x60'|'16x30'} profile Test profile identifier.
 * @param {typeof fetch} fetcher HTTP fetch function (injectable for tests).
 * @returns {Promise<File[]>} Numbered WAV tracks in ascending order.
 */
export async function loadTestFiles(profile, fetcher = fetch) {
  if (!Object.hasOwn(TEST_PROFILES, profile)) throw new RangeError('Unknown test profile.');
  const {directory, count} = TEST_PROFILES[profile];
  const names = Array.from({length: count}, (_, i) => `track-${String(i + 1).padStart(2, '0')}.wav`);
  return fetchFiles(`./fixtures/${directory}/`, names, fetcher);
}

async function fetchFiles(directory, names, fetcher) {
  const files = [];
  for (const name of names) {
    const response = await fetcher(directory + name);
    if (!response.ok) throw new Error(`Cannot load ${name} (HTTP ${response.status}).`);
    const blob = await response.blob();
    files.push(new File([blob], name, {type: blob.type}));
  }
  return files;
}
