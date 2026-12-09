'use strict';
// Remote mode of the canonical wiki CLI reuses exactly the browser/CLI ranker.
const { search } = require('../themes/wiki/source/js/search-core');
async function remoteSearch(origin, query, limit = 5) {
  const url = new URL(origin);
  if (url.protocol !== 'https:' && !(url.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(url.hostname))) throw new Error('HTTPS required');
  if (url.username || url.password || url.search || url.hash || url.pathname !== '/') throw new Error('Expected wiki origin');
  const response = await fetch(new URL('search.json', url), { signal: AbortSignal.timeout(5000), redirect: 'error' });
  if (!response.ok) throw new Error('Wiki index unavailable');
  const reader = response.body.getReader(); let size = 0; const chunks = [];
  while (true) {
    const { done, value } = await reader.read(); if (done) break;
    size += value.length; if (size > 8 * 1024 * 1024) { await reader.cancel(); throw new Error('Wiki index too large'); }
    chunks.push(Buffer.from(value));
  }
  const data = JSON.parse(Buffer.concat(chunks).toString());
  const entries = Array.isArray(data) ? data : data.articles;
  if (!Array.isArray(entries)) throw new Error('Invalid wiki index');
  return search(entries, query, { limit: Math.max(1, Math.min(Number(limit) || 5, 10)) }).map(({ entry, score }) => ({
    title: entry.title, url: new URL(entry.url || entry.href || entry.path, url).href,
    description: entry.description, categories: entry.categories, updated: entry.updated,
    score, source: entry.source
  }));
}
module.exports = { remoteSearch };
