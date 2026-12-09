'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const {
  RESEARCH_RULE_START,
  isIndexableResearch,
  articleIsEnforced,
  extractOverviewIndexTitles,
  parseOverviewStatus,
  parseSynthesisStatus,
  extractPartOfTitles,
  extractChildTableTitles,
  extractExternalUrls,
  normalizeUrl,
  articleSlug,
  coverageForUrl,
  checkOverviewCounts,
  checkSynthesisCounts,
  researchIndexOptOut
} = require('../lib/research-checks');

test('overview status and index bullets parse and detect a count mismatch', () => {
  const markdown = `---
title: Tech Research Notes Overview
---

**Status as of 2026-11-25: active, 2 indexed articles and 1 research syntheses.**

### AI / Agents

- {% post_link "First Article" %} (2026-11-25): summary.
- {% post_link "Second Article" %} (2026-11-25): summary.
  - {% post_link "Nested Skill Note" %} (2026-11-25): a child bullet, not a top-level index entry.

## Sources
`;
  const status = parseOverviewStatus(markdown);
  assert.deepEqual(status, { asOf: '2026-11-25', indexed: 2, syntheses: 1 });
  assert.deepEqual(extractOverviewIndexTitles(markdown), ['First Article', 'Second Article']);
  const ok = checkOverviewCounts(markdown, ['First Article', 'Second Article'], 1);
  assert.equal(ok.problems.length, 0);
  const bad = checkOverviewCounts(markdown, ['First Article', 'Second Article'], 9);
  assert.equal(bad.problems.length, 1);
  assert.match(bad.problems[0].message, /states 1 research syntheses, but the wiki has 9/);
});

test('synthesis status matches unique child-table titles, not footnote repeats', () => {
  const markdown = `---
title: "Agent Knowledge Upkeep Compared: Example"
---

**Status as of 2026-11-25: synthesis of 2 research articles.**

| Child article | What it adds |
| --- | --- |
| {% post_link "Child One" %} | Note |
| {% post_link "Child Two" %} | Note |

[^c1]: {% post_link "Child One" %}, first published 2026-11-01.
`;
  const status = parseSynthesisStatus(markdown);
  assert.equal(status.children, 2);
  assert.deepEqual(extractChildTableTitles(markdown), ['Child One', 'Child Two']);
  assert.equal(checkSynthesisCounts(markdown).problems.length, 0);
  const off = checkSynthesisCounts(markdown.replace('synthesis of 2', 'synthesis of 3'));
  assert.equal(off.problems[0].rule, 'synthesis-count');
});

test('Part-of titles and research_index opt-out', () => {
  const raw = `---
title: "Daily Sweep"
research_index: false
---

A working note, not a deep dive.
`;
  assert.equal(researchIndexOptOut(raw), true);
  assert.equal(isIndexableResearch({ categories: ['Research', 'Careers'] }, raw), false);
  const article = `---
title: "A Deep Dive"
---

**Part of:** {% post_link "Agent Knowledge Upkeep Compared: Curators, Memory Stores and Who Approves Changes" %}.
`;
  assert.deepEqual(extractPartOfTitles(article), [
    'Agent Knowledge Upkeep Compared: Curators, Memory Stores and Who Approves Changes'
  ]);
  assert.deepEqual(extractPartOfTitles('**Part of** {% post_link "Multi-Agent Teams Compared: When to Split, How to Coordinate and Where Humans Approve" %}.'), [
    'Multi-Agent Teams Compared: When to Split, How to Coordinate and Where Humans Approve'
  ]);
  assert.equal(isIndexableResearch({ categories: ['Research', 'AI', 'Agents'] }, article), true);
  assert.equal(isIndexableResearch({ categories: ['Research'], overview: true, file: 'tech-research-notes-overview.md' }, article), false);
  assert.equal(isIndexableResearch({ categories: ['Research', 'Syntheses'] }, article), false);
  assert.equal(isIndexableResearch({ categories: ['Reference'] }, article), false);
});

test('enforcement cutoff applies to new files and post-cutoff dates only', () => {
  assert.equal(RESEARCH_RULE_START, '2026-11-26');
  assert.equal(articleIsEnforced({ created: '2026-11-25T08:00:00.000Z' }), false);
  assert.equal(articleIsEnforced({ created: '2026-11-26T07:59:25.000Z' }), false);
  assert.equal(articleIsEnforced({ created: '2026-11-26T08:00:00.000Z' }), true);
  assert.equal(articleIsEnforced({ created: '2026-10-29' }, { isNewFile: true }), true);
  assert.equal(articleIsEnforced({ created: '' }), false);
});

test('external URL extraction skips examples, site links and tracking query fields', () => {
  const markdown = `
See [the gist](https://gist.githubusercontent.com/karpathy/442a6bf555914893e9891c11519de94f/raw/ac46de1ad27f92b28ac95459c782c07f6b8c964a/llm-wiki.md)
and https://x.com/karpathy/status/2040470801506541998?a=gUbYPjW7&s=19.
Ignore https://example.com/page and https://wiki.internal/some-article/.
Repo link: https://github.com/example-org/agent-wiki/blob/main/AGENTS.md
Other repo: https://github.com/tobi/qmd

\`\`\`
curl https://example.net/not-a-citation
\`\`\`
`;
  const urls = extractExternalUrls(markdown);
  assert.ok(urls.includes('https://gist.githubusercontent.com/karpathy/442a6bf555914893e9891c11519de94f/raw/ac46de1ad27f92b28ac95459c782c07f6b8c964a/llm-wiki.md'));
  assert.ok(urls.includes('https://x.com/karpathy/status/2040470801506541998'));
  assert.ok(urls.includes('https://github.com/tobi/qmd'));
  assert.ok(!urls.some(url => url.includes('example.com') || url.includes('wiki.internal') || url.includes('example.net') || url.includes('example-org/agent-wiki')));
  assert.equal(
    normalizeUrl('https://x.com/karpathy/status/2040470801506541998?a=gUbYPjW7&s=19'),
    'https://x.com/karpathy/status/2040470801506541998'
  );
});

test('citation coverage accepts a hashed artifact or a fetch-failure record', () => {
  const url = 'https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f';
  const artifacts = new Set(['artifacts/demo/llm-wiki.md.txt']);
  assert.equal(coverageForUrl(url, [], artifacts).ok, false);
  assert.equal(coverageForUrl(url, [{
    status: 'ingest',
    url,
    artifact: 'artifacts/demo/llm-wiki.md.txt',
    sha256: 'a'.repeat(64)
  }], artifacts).ok, true);
  assert.equal(coverageForUrl(url, [{
    status: 'ingest',
    url,
    artifact: 'artifacts/demo/missing.md.txt',
    sha256: 'a'.repeat(64)
  }], artifacts).ok, false);
  assert.equal(coverageForUrl(url, [{
    status: 'fetch-failed',
    url,
    reason: 'HTTP 502'
  }], artifacts).ok, true);
  assert.equal(articleSlug({ path: 'karpathy-s-llm-wiki-gist-at-ac46de1-compared-with-agent-wiki-today/index.html' }),
    'karpathy-s-llm-wiki-gist-at-ac46de1-compared-with-agent-wiki-today');
});
