'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { remoteSearch } = require('../bin/wiki-remote');
test('remote CLI reuses the canonical ranker across categories and preserves real hrefs', async () => {
  const entries = [
    { title: 'Cooling evidence', href: '/research-cooling/', text: 'Synthetic cooling', categories: ['Research'], tags: [], headings: [] },
    { title: 'Cooling operations', href: '/cooling-runbook/', text: 'Synthetic cooling', categories: ['Operations'], tags: [], headings: [] }
  ];
  const server = http.createServer((req, res) => { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify(entries)); });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const origin = `http://127.0.0.1:${server.address().port}/`;
    const results = await remoteSearch(origin, 'cooling', 5);
    assert.equal(results.length, 2);
    assert.equal(results[0].url, origin + 'research-cooling/');
    assert.equal(results[1].categories[0], 'Operations');
    await assert.rejects(remoteSearch('http://example.com/', 'cooling'), /HTTPS/);
  } finally { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }
});
