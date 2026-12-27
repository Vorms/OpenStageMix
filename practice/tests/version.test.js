import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {PRACTICE_VERSION, PRACTICE_VERSION_LABEL} from '../src/version.js';

test('Practice version is valid, matches package metadata and both pages have a visible label', async () => {
  const metadata = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));
  assert.match(PRACTICE_VERSION, /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/);
  assert.equal(PRACTICE_VERSION, metadata.version);
  assert.equal(PRACTICE_VERSION_LABEL, `Practice v${metadata.version}`);
  for (const page of ['index.html', 'blocks.html']) {
    const html = await readFile(new URL(`../${page}`, import.meta.url), 'utf8');
    assert.equal((html.match(/id="practice-version"/g) ?? []).length, 1);
    assert.match(html, /<small id="practice-version">Version unavailable<\/small>/);
  }
});
