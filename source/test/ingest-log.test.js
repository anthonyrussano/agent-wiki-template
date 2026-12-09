'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { HEADER, parseLog, formatEntry, appendEntry, sha256File, verifyLogIntegrity } = require('../lib/ingest-log');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'wiki-ingest-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

function writeArtifact(root, relative, body) {
  const full = path.join(root, 'source/content', relative);
  fs.mkdirSync(path.dirname(full), { recursive: true });
  fs.writeFileSync(full, body);
  return crypto.createHash('sha256').update(body).digest('hex');
}

test('parseLog reads ingest and fetch-failed headings and flags a bad one', () => {
  const hash = 'a'.repeat(64);
  const text = `${HEADER}
## [2026-11-25] ingest | https://example.org/a | sha256:${hash} | artifacts/demo/a.md.txt | demo
## [2026-11-25] fetch-failed | https://example.org/b | HTTP 502 | demo
## [2026-11-25] notes | this is not a legal heading
`;
  const { entries, problems } = parseLog(text);
  assert.equal(entries.length, 2);
  assert.equal(entries[0].status, 'ingest');
  assert.equal(entries[0].sha256, hash);
  assert.equal(entries[1].status, 'fetch-failed');
  assert.equal(entries[1].reason, 'HTTP 502');
  assert.equal(problems.length, 1);
  assert.match(problems[0].message, /Unrecognized ingest-log heading/);
});

test('appendEntry is append-only and skips an exact duplicate', t => {
  const root = fixture(t);
  const body = 'unchanged gist\n';
  const hash = writeArtifact(root, 'artifacts/demo/llm-wiki.md.txt', body);
  const entry = {
    status: 'ingest',
    date: '2026-11-25',
    url: 'https://gist.github.com/karpathy/abc',
    sha256: hash,
    artifact: 'artifacts/demo/llm-wiki.md.txt',
    article: 'demo'
  };
  const first = appendEntry(root, entry);
  assert.equal(first.appended, true);
  const log = fs.readFileSync(first.path, 'utf8');
  assert.ok(log.startsWith('# Wiki ingest log'));
  assert.equal(log.split(formatEntry(entry)).length - 1, 1);
  const second = appendEntry(root, entry);
  assert.equal(second.appended, false);
  const again = fs.readFileSync(first.path, 'utf8');
  assert.equal(again, log);
  const failed = appendEntry(root, {
    status: 'fetch-failed',
    date: '2026-11-25',
    url: 'https://api.github.com/gists/abc',
    reason: 'HTTP 502',
    article: 'demo'
  });
  assert.equal(failed.appended, true);
  const updated = fs.readFileSync(first.path, 'utf8');
  assert.ok(updated.startsWith(log.trimEnd()));
  assert.ok(updated.includes('fetch-failed'));
  assert.equal(sha256File(path.join(root, 'source/content/artifacts/demo/llm-wiki.md.txt')), hash);
});

test('verifyLogIntegrity reports a missing file and a changed hash', t => {
  const root = fixture(t);
  const hash = writeArtifact(root, 'artifacts/demo/ok.txt', 'ok\n');
  fs.mkdirSync(path.join(root, 'source/data'), { recursive: true });
  fs.writeFileSync(path.join(root, 'source/data/ingest-log.md'), `${HEADER}
## [2026-11-25] ingest | https://example.org/ok | sha256:${hash} | artifacts/demo/ok.txt | demo
## [2026-11-25] ingest | https://example.org/gone | sha256:${'b'.repeat(64)} | artifacts/demo/gone.txt | demo
## [2026-11-25] ingest | https://example.org/changed | sha256:${'c'.repeat(64)} | artifacts/demo/ok.txt | demo
`);
  const { entries } = parseLog(fs.readFileSync(path.join(root, 'source/data/ingest-log.md'), 'utf8'));
  const problems = verifyLogIntegrity(root, entries);
  const rules = problems.map(problem => problem.rule).sort();
  assert.deepEqual(rules, ['citation-drift', 'ingest-artifact-missing']);
});
