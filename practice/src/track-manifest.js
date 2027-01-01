// SPDX-License-Identifier: Apache-2.0
const DIRECTORY = Object.freeze({wav: 'blocks', m4a: 'blocks-m4a'});
const TRACK_COUNT = 16;
const MAX_BYTES = 64 * 1024;

/** Validate the exact numbered slots; never infer instruments or reorder. */
export function validateTrackManifest(manifest, format) {
  const dir = DIRECTORY[format];
  if (!Object.hasOwn(DIRECTORY, format) || !manifest ||
      ![1,2].includes(manifest.schema_version) ||
      manifest.sample_rate !== 48000 || manifest.channels !== 1 ||
      manifest.block_seconds !== 5 || manifest.formats?.[format]?.directory !== dir ||
      !Array.isArray(manifest.tracks) || manifest.tracks.length !== TRACK_COUNT)
    throw new Error('Invalid track manifest.');
  const labels = manifest.tracks.map((track, i) => {
    if (!track || track.number !== i+1 || typeof track.silent !== 'boolean' ||
        typeof track.name !== 'string' || !track.name.trim() || track.name.length > 255 ||
        /[\x00-\x1f\x7f]/.test(track.name))
      throw new Error('Invalid numbered track metadata.');
    const filename = track.source_filename;
    if (!track.silent && manifest.schema_version === 2 &&
        (typeof filename !== 'string' || !filename.trim() || filename.length > 255 ||
          /[\/\\\x00-\x1f\x7f]/.test(filename) ||
          filename.slice(0, filename.lastIndexOf('.')) !== track.name ||
          !/\.(wav|m4a|mp3|flac)$/i.test(filename)))
      throw new Error('Invalid source filename.');
    if (track.silent && manifest.schema_version === 2 && filename !== null)
      throw new Error('Silent slot must not identify a source.');
    return {number: track.number, name: track.name, silent: track.silent,
      sourceFilename: manifest.schema_version === 2 ? filename : null};
  });
  if (manifest.source_track_count !== labels.filter(t=>!t.silent).length ||
      manifest.source_track_count < 1)
    throw new Error('Invalid source track count.');
  return labels;
}

/** Validate the prepared duration against the same bounded playback grid. */
export function validatePlaybackManifest(manifest, format) {
  const tracks = validateTrackManifest(manifest, format);
  const blocks = manifest.block_count;
  const source = manifest.source_frames, played = manifest.played_source_frames;
  if (!Number.isInteger(blocks) || blocks < 2 || blocks > 120 ||
      manifest.duration_seconds !== blocks * 5 ||
      !Number.isSafeInteger(source) || source < 1 ||
      played !== Math.min(source, blocks * 240000))
    throw new Error('Invalid playback duration.');
  return {tracks, blockCount: blocks, bundleKey: JSON.stringify(manifest), sourceSeconds: source / 48000,
    playedSeconds: played / 48000};
}

/** Metadata only, no audio; same format directory and bounded response size. */
export async function loadTrackManifest(format, fetcher = fetch, signal, pin = null) {
  if (!Object.hasOwn(DIRECTORY, format)) throw new Error('Unknown fixture format.');
  const response = await fetcher(`./fixtures/${DIRECTORY[format]}/manifest.json`,
    {cache:'no-store', signal});
  if (response.status === 404) return null; // existing synthetic fixture
  if (!response.ok) throw new Error(`Metadata HTTP ${response.status}`);
  const raw=await readBounded(response, MAX_BYTES);
  const data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
  const manifest=validatePlaybackManifest(data,format);
  if (pin) {
    manifest.schema=data.schema_version;
    manifest.digest=await sha256(raw).catch(()=>null);
  }
  return manifest;
}

export async function sha256(bytes) {
  const hash=await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
}

export async function readBounded(response, limit) {
  const length = response.headers.get('Content-Length');
  if (length !== null && (!/^\d+$/.test(length) || Number(length) > limit))
    throw new Error('Manifest too large.');
  // Bound actual body too, including responses with missing Content-Length.
  const reader = response.body?.getReader();
  if (!reader) throw new Error('Missing manifest body.');
  const body=new Uint8Array(limit);
  let bytes=0;
  try {
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > limit) throw new Error('Manifest too large.');
      body.set(value,bytes-value.byteLength);
    }
    return body.subarray(0,bytes);
  } finally {
    try { await reader.cancel(); } catch { /* response already closed */ }
    reader.releaseLock();
  }
}
