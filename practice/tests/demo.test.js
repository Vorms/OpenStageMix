import test from 'node:test';
import assert from 'node:assert/strict';
import {loadDemoFiles} from '../src/demo.js';

test('loads exactly the three bundled tracks in mixer order', async () => {
  const urls = [];
  const files = await loadDemoFiles(async url => {
    urls.push(url);
    return new Response('fixture-' + urls.length, {headers: {'Content-Type': 'audio/mp4'}});
  });
  const names = ['click.m4a', 'melody.m4a', 'octave.m4a'];
  assert.deepEqual(urls, names.map(name => './examples/public-domain/' + name));
  assert.deepEqual(files.map(file => file.name), names);
  assert.ok(files.every(file => file instanceof File && file.type === 'audio/mp4'));
  assert.deepEqual(await Promise.all(files.map(file => file.text())),
    ['fixture-1', 'fixture-2', 'fixture-3']);
});

test('reports a missing demonstration file without returning partial tracks', async () => {
  let requests = 0;
  await assert.rejects(loadDemoFiles(async () => {
    requests++;
    return requests === 2 ? new Response(null, {status: 404}) : new Response('fixture');
  }), /melody\.m4a \(HTTP 404\)/);
  assert.equal(requests, 2);
});

test('propagates network failures for the UI to report', async () => {
  await assert.rejects(loadDemoFiles(async () => {
    throw new Error('Network unavailable');
  }), /Network unavailable/);
});
