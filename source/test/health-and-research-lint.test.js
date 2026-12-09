'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { HEADER, appendEntry } = require('../lib/ingest-log');
const { buildHealthReport, formatHealthReport, staleDaysAgo } = require('../lib/health');
const { researchLintProblems } = require('../lib/research-lint');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'wiki-health-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

function article(overrides) {
  return {
    title: 'Demo Research Article',
    path: 'demo-research-article/index.html',
    source: 'source/content/_posts/Research/AI/Agents/demo-research-article.md',
    file: 'demo-research-article.md',
    categories: ['Research', 'AI', 'Agents'],
    created: '2026-11-26T18:00:00.000Z',
    updated: '2026-11-26T18:00:00.000Z',
    status: '',
    overview: false,
    markdown: '',
    ...overrides
  };
}

const overviewRaw = `---
title: Tech Research Notes Overview
overview: true
---

**Status as of 2026-11-26: active, 1 indexed articles and 1 research syntheses.**

### AI / Agents

- {% post_link "Demo Research Article" %} (2026-11-26): a checked note.
`;

const synthesisRaw = `---
title: "Agent Knowledge Upkeep Compared: Example"
---

**Status as of 2026-11-26: synthesis of 1 research articles.**

| Child article | What it adds |
| --- | --- |
| {% post_link "Demo Research Article" %} | The checked note |
`;

const articleRaw = `---
title: "Demo Research Article"
---

**Part of:** {% post_link "Agent Knowledge Upkeep Compared: Example" %}.

Source: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
`;

function set() {
  const overview = article({
    title: 'Tech Research Notes Overview',
    path: 'tech-research-notes-overview/index.html',
    source: 'source/content/_posts/Research/tech-research-notes-overview.md',
    file: 'tech-research-notes-overview.md',
    categories: ['Research'],
    overview: true,
    created: '2026-10-26'
  });
  const synthesis = article({
    title: 'Agent Knowledge Upkeep Compared: Example',
    path: 'agent-knowledge-upkeep-compared-example/index.html',
    source: 'source/content/_posts/Research/Syntheses/agent-knowledge-upkeep-compared-example.md',
    file: 'agent-knowledge-upkeep-compared-example.md',
    categories: ['Research', 'Syntheses'],
    created: '2026-11-22'
  });
  const child = article({});
  return { overview, synthesis, child };
}

test('lint errors on a new research article missing overview, Part-of and citation records', t => {
  const root = fixture(t);
  fs.mkdirSync(path.join(root, 'source/data'), { recursive: true });
  fs.writeFileSync(path.join(root, 'source/data/ingest-log.md'), HEADER);
  const { overview, synthesis, child } = set();
  child.markdown = 'Source: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f\n';
  const rawBySource = new Map([
    [overview.source, overviewRaw.replace('- {% post_link "Demo Research Article" %} (2026-11-26): a checked note.\n', '')],
    [synthesis.source, synthesisRaw],
    [child.source, '---\ntitle: "Demo Research Article"\n---\n\nSource: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f\n']
  ]);
  const problems = researchLintProblems({
    articles: [overview, synthesis, child],
    rawBySource,
    repoRoot: root,
    inScope: () => true,
    isNewFile: () => true
  });
  const rules = problems.map(problem => problem.rule).sort();
  assert.ok(rules.includes('overview-count') || rules.includes('overview-membership'));
  assert.ok(rules.includes('missing-part-of'));
  assert.ok(rules.includes('citation-coverage'));
  assert.ok(problems.every(problem => problem.level === 'error'));
});

test('lint stays silent on a pre-cutoff article with the same gaps', t => {
  const root = fixture(t);
  fs.mkdirSync(path.join(root, 'source/data'), { recursive: true });
  fs.writeFileSync(path.join(root, 'source/data/ingest-log.md'), HEADER);
  const { overview, synthesis, child } = set();
  child.created = '2026-10-29T00:00:00.000Z';
  child.title = 'Legacy Research Article';
  child.path = 'legacy-research-article/index.html';
  child.source = 'source/content/_posts/Research/AI/Agents/legacy-research-article.md';
  const rawBySource = new Map([
    [overview.source, overviewRaw.replace('Demo Research Article', 'Legacy Research Article')],
    [synthesis.source, synthesisRaw.replace('Demo Research Article', 'Legacy Research Article')],
    [child.source, '---\ntitle: "Legacy Research Article"\n---\n\nSource: https://gist.github.com/karpathy/legacy\n']
  ]);
  const problems = researchLintProblems({
    articles: [overview, synthesis, child],
    rawBySource,
    repoRoot: root,
    inScope: () => true,
    isNewFile: () => false
  });
  assert.deepEqual(problems, []);
});

test('lint accepts a complete new article and health still lists a stale page', t => {
  const root = fixture(t);
  const body = '# LLM Wiki\n';
  const hash = crypto.createHash('sha256').update(body).digest('hex');
  const artifact = 'artifacts/demo-research-article/llm-wiki.md.txt';
  const full = path.join(root, 'source/content', artifact);
  fs.mkdirSync(path.dirname(full), { recursive: true });
  fs.writeFileSync(full, body);
  appendEntry(root, {
    status: 'ingest',
    date: '2026-11-26',
    url: 'https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f',
    sha256: hash,
    artifact,
    article: 'demo-research-article'
  });
  const { overview, synthesis, child } = set();
  const stale = article({
    title: 'Old Operations Guide',
    path: 'old-operations-guide/index.html',
    source: 'source/content/_posts/Operations/Runbooks/old-operations-guide.md',
    file: 'old-operations-guide.md',
    categories: ['Operations', 'Runbooks'],
    created: '2026-01-01',
    updated: '2026-01-02',
    status: 'Current'
  });
  const rawBySource = new Map([
    [overview.source, overviewRaw],
    [synthesis.source, synthesisRaw],
    [child.source, articleRaw],
    [stale.source, '---\ntitle: Old Operations Guide\nstatus: Current\n---\n']
  ]);
  const problems = researchLintProblems({
    articles: [overview, synthesis, child, stale],
    rawBySource,
    repoRoot: root,
    inScope: () => true,
    isNewFile: () => true
  });
  assert.deepEqual(problems, [], problems.map(problem => `${problem.rule}: ${problem.message}`).join('\n'));

  const report = buildHealthReport({
    articles: [overview, synthesis, child, stale],
    rawBySource,
    repoRoot: root,
    now: new Date('2026-11-26T20:00:00-08:00'),
    staleDays: 180
  });
  assert.ok(report.summary['stale-current'] >= 1);
  assert.equal(report.summary['overview-membership'] || 0, 0);
  const text = formatHealthReport(report);
  assert.match(text, /stale-current \(1\)/);
  assert.match(text, /Front matter still says status: Current/);
  assert.ok(staleDaysAgo(180, new Date('2026-11-26T20:00:00-08:00')) <= '2026-05-30');
});

test('health reports an unlisted legacy article without turning it into a lint error', t => {
  const root = fixture(t);
  fs.mkdirSync(path.join(root, 'source/data'), { recursive: true });
  fs.writeFileSync(path.join(root, 'source/data/ingest-log.md'), HEADER);
  const { overview, synthesis, child } = set();
  child.created = '2026-10-29T00:00:00.000Z';
  child.title = 'Unlisted Legacy';
  child.path = 'unlisted-legacy/index.html';
  child.source = 'source/content/_posts/Research/AI/Agents/unlisted-legacy.md';
  const rawBySource = new Map([
    [overview.source, overviewRaw.replace('- {% post_link "Demo Research Article" %} (2026-11-26): a checked note.\n', '').replace('1 indexed articles', '0 indexed articles')],
    [synthesis.source, synthesisRaw],
    [child.source, '---\ntitle: "Unlisted Legacy"\n---\n\n**Part of:** {% post_link "Agent Knowledge Upkeep Compared: Example" %}.\n']
  ]);
  const lint = researchLintProblems({
    articles: [overview, synthesis, child],
    rawBySource,
    repoRoot: root,
    inScope: () => true,
    isNewFile: () => false
  });
  assert.equal(lint.some(problem => problem.rule === 'overview-membership'), false);
  const report = buildHealthReport({
    articles: [overview, synthesis, child],
    rawBySource,
    repoRoot: root,
    now: new Date('2026-11-26T20:00:00-08:00')
  });
  assert.ok(report.issues.some(issue => issue.rule === 'overview-membership' && issue.message.includes('Unlisted Legacy')));
});
