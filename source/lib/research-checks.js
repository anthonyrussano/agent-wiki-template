'use strict';

// Pure checks for research overview membership, Part-of backlinks, stated
// counts, and citation coverage. lint.js and health.js both use these.
// Hard failures apply to research articles first published on or after
// RESEARCH_RULE_START, or to new files in a change set. Older gaps are
// reported by `wiki health`, not by `wiki lint --all --strict`.

const RESEARCH_RULE_START = '2026-11-26';
const OVERVIEW_FILE = 'tech-research-notes-overview.md';
const SKIP_HOSTS = new Set(['localhost', '127.0.0.1', 'example.com', 'www.example.com', 'example.org', 'www.example.org']);
const SKIP_HOST_SUFFIXES = ['.example.com', '.example.org'];
const SITE_HOSTS = new Set(['wiki.internal']);
const TRACKING_PARAMS = new Set([
  'utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'utm_id',
  'a', 's', 't', 'si', 'ref', 'ref_src', 'fbclid', 'gclid', 'mc_cid', 'mc_eid'
]);

function isResearchArticle(article) {
  return Array.isArray(article.categories) && article.categories[0] === 'Research';
}

function isResearchOverview(article) {
  return isResearchArticle(article) && (article.overview === true || article.file === OVERVIEW_FILE);
}

function isResearchSynthesis(article) {
  return isResearchArticle(article) && article.categories[1] === 'Syntheses';
}

function researchIndexOptOut(raw) {
  const flag = String(raw || '');
  const block = /^---\r?\n([\s\S]*?)\r?\n---/.exec(flag);
  if (!block) return false;
  const match = /^research_index:[ \t]*(.*)$/m.exec(block[1]);
  if (!match) return false;
  const value = match[1].trim().replace(/^(['"])(.*)\1$/, '$2').toLowerCase();
  return value === 'false' || value === 'no';
}

function isIndexableResearch(article, raw) {
  if (!isResearchArticle(article) || isResearchOverview(article) || isResearchSynthesis(article)) return false;
  return !researchIndexOptOut(raw);
}

function calendarDay(value, timeZone = 'America/Los_Angeles') {
  if (!value) return '';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return String(value).slice(0, 10);
  return new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(date);
}

function articleIsEnforced(article, options = {}) {
  if (options.isNewFile) return true;
  const created = calendarDay(article.created);
  return Boolean(created && created >= RESEARCH_RULE_START);
}

function extractPostLinks(markdown) {
  const titles = [];
  const pattern = /{%\s*post_link\s+"([^"]+)"\s*%}/g;
  let match;
  while ((match = pattern.exec(markdown || ''))) titles.push(match[1]);
  return titles;
}

function extractOverviewIndexTitles(markdown) {
  const titles = [];
  let inIndex = false;
  (markdown || '').split('\n').forEach(line => {
    if (/^##\s+/.test(line) && !/^###\s+/.test(line)) {
      inIndex = /^##\s+Articles\s*$/.test(line);
      return;
    }
    if (/^###\s+/.test(line)) {
      inIndex = true;
      return;
    }
    if (!inIndex) return;
    const match = /^- {%\s*post_link\s+"([^"]+)"\s*%}/.exec(line);
    if (match) titles.push(match[1]);
  });
  return titles;
}

function extractOverviewSynthesisTitles(markdown) {
  const titles = [];
  let inSection = false;
  (markdown || '').split('\n').forEach(line => {
    if (/^##\s+/.test(line) && !/^###\s+/.test(line)) {
      inSection = /^##\s+Research syntheses\s*$/.test(line);
      return;
    }
    if (!inSection) return;
    const match = /^- {%\s*post_link\s+"([^"]+)"\s*%}/.exec(line);
    if (match) titles.push(match[1]);
  });
  return titles;
}

function parseOverviewStatus(markdown) {
  const match = /\*\*Status as of\s+(\d{4}-\d{2}-\d{2}):\s*active,\s*(\d+)\s+indexed articles and\s+(\d+)\s+research syntheses\.\*\*/.exec(markdown || '');
  if (!match) return null;
  return { asOf: match[1], indexed: Number(match[2]), syntheses: Number(match[3]) };
}

function parseSynthesisStatus(markdown) {
  const match = /\*\*Status as of\s+(\d{4}-\d{2}-\d{2}):\s*synthesis of\s+(\d+)\s+research articles?\.\*\*/.exec(markdown || '');
  if (!match) return null;
  return { asOf: match[1], children: Number(match[2]) };
}

function extractPartOfTitles(markdown) {
  const titles = [];
  const pattern = /\*\*Part of:?\*\*\s*{%\s*post_link\s+"([^"]+)"\s*%}/g;
  let match;
  while ((match = pattern.exec(markdown || ''))) titles.push(match[1]);
  return titles;
}

function extractChildTableTitles(markdown) {
  const titles = [];
  const seen = new Set();
  (markdown || '').split('\n').forEach(line => {
    if (!/^\s*\|/.test(line)) return;
    const pattern = /{%\s*post_link\s+"([^"]+)"\s*%}/g;
    let match;
    while ((match = pattern.exec(line))) {
      if (seen.has(match[1])) continue;
      seen.add(match[1]);
      titles.push(match[1]);
    }
  });
  return titles;
}

function extractSiteLinkArtifacts(markdown) {
  const paths = [];
  const pattern = /{%\s*site_link\s+(artifacts\/[^\s}]+)/g;
  let match;
  while ((match = pattern.exec(markdown || ''))) {
    paths.push(match[1].replace(/\/+$/, ''));
  }
  return paths;
}

function extractSha256Values(markdown) {
  const values = new Set();
  const pattern = /\b(?:sha-?256[:\s`*]*)([0-9a-f]{64})\b/gi;
  let match;
  while ((match = pattern.exec(markdown || ''))) values.add(match[1].toLowerCase());
  return [...values];
}

function stripTrailingUrlJunk(url) {
  return url.replace(/[.,;:!?)]+$/, '');
}

function normalizeUrl(url) {
  let value = stripTrailingUrlJunk(String(url || '').trim());
  try {
    const parsed = new URL(value);
    parsed.hash = '';
    [...TRACKING_PARAMS].forEach(name => parsed.searchParams.delete(name));
    const query = parsed.searchParams.toString();
    parsed.search = query ? `?${query}` : '';
    let href = parsed.toString();
    if (href.endsWith('/') && parsed.pathname !== '/') href = href.slice(0, -1);
    return href;
  } catch {
    return value;
  }
}

function shouldSkipUrl(url) {
  try {
    const parsed = new URL(url);
    if (!/^https?:$/.test(parsed.protocol)) return true;
    const host = parsed.hostname.toLowerCase();
    if (SKIP_HOSTS.has(host) || SITE_HOSTS.has(host)) return true;
    if (SKIP_HOST_SUFFIXES.some(suffix => host.endsWith(suffix))) return true;
    if (host === 'github.com' && /^\/example-org\/agent-wiki(?:\/|$)/i.test(parsed.pathname)) return true;
    return false;
  } catch {
    return true;
  }
}

function extractExternalUrls(markdown) {
  const withoutCode = String(markdown || '').replace(/```[\s\S]*?```/g, '\n');
  const found = new Set();
  const pattern = /\bhttps?:\/\/[^\s<>"'`)\]]+/gi;
  let match;
  while ((match = pattern.exec(withoutCode))) {
    const url = normalizeUrl(match[0]);
    if (url && !shouldSkipUrl(url)) found.add(url);
  }
  return [...found];
}

function day(value) {
  return value ? String(value).slice(0, 10) : '';
}

function articleSlug(article) {
  const fromPath = String(article.path || '')
    .replace(/index\.html$/, '')
    .replace(/\/$/, '')
    .split('/')
    .filter(Boolean)
    .pop();
  if (fromPath) return fromPath;
  return String(article.file || '').replace(/\.md$/, '');
}


function coverageForUrl(url, entries, existingArtifacts) {
  const normalized = normalizeUrl(url);
  const matches = (entries || []).filter(entry => normalizeUrl(entry.url) === normalized);
  if (!matches.length) return { ok: false, reason: 'no-log-entry' };
  const failed = matches.find(entry => entry.status === 'fetch-failed' && entry.reason);
  if (failed) return { ok: true, entry: failed, kind: 'fetch-failed' };
  const ingested = [...matches].reverse().find(entry => entry.status === 'ingest' && entry.artifact);
  if (!ingested) return { ok: false, reason: 'no-usable-entry' };
  if (existingArtifacts && !existingArtifacts.has(ingested.artifact) && !existingArtifacts.has(ingested.artifact.replace(/\/+$/, ''))) {
    return { ok: false, reason: 'missing-artifact', entry: ingested };
  }
  return { ok: true, entry: ingested, kind: 'ingest' };
}

function checkOverviewCounts(overviewMarkdown, indexableTitles, synthesisCount) {
  const problems = [];
  const status = parseOverviewStatus(overviewMarkdown);
  const listed = extractOverviewIndexTitles(overviewMarkdown);
  if (!status) {
    problems.push({
      rule: 'overview-count',
      message: 'Research overview is missing a status line of the form "active, N indexed articles and M research syntheses."'
    });
    return { status, listed, problems };
  }
  if (status.indexed !== listed.length) {
    problems.push({
      rule: 'overview-count',
      message: `Research overview states ${status.indexed} indexed articles, but the index lists ${listed.length}.`
    });
  }
  if (status.syntheses !== synthesisCount) {
    problems.push({
      rule: 'overview-count',
      message: `Research overview states ${status.syntheses} research syntheses, but the wiki has ${synthesisCount}.`
    });
  }
  const synthesisListed = extractOverviewSynthesisTitles(overviewMarkdown);
  if (synthesisListed.length && synthesisListed.length !== synthesisCount) {
    problems.push({
      rule: 'overview-count',
      message: `Research overview lists ${synthesisListed.length} syntheses, but the wiki has ${synthesisCount}.`
    });
  }
  return { status, listed, problems };
}

function checkSynthesisCounts(markdown) {
  const status = parseSynthesisStatus(markdown);
  const children = extractChildTableTitles(markdown);
  const problems = [];
  if (!status) return { status, children, problems };
  if (status.children !== children.length) {
    problems.push({
      rule: 'synthesis-count',
      message: `Synthesis states ${status.children} research articles, but the child table lists ${children.length}.`
    });
  }
  return { status, children, problems };
}

module.exports = {
  RESEARCH_RULE_START,
  OVERVIEW_FILE,
  isResearchArticle,
  isResearchOverview,
  isResearchSynthesis,
  researchIndexOptOut,
  isIndexableResearch,
  calendarDay,
  articleIsEnforced,
  extractPostLinks,
  extractOverviewIndexTitles,
  extractOverviewSynthesisTitles,
  parseOverviewStatus,
  parseSynthesisStatus,
  extractPartOfTitles,
  extractChildTableTitles,
  extractSiteLinkArtifacts,
  extractSha256Values,
  normalizeUrl,
  shouldSkipUrl,
  extractExternalUrls,
  day,
  articleSlug,
  coverageForUrl,
  checkOverviewCounts,
  checkSynthesisCounts
};
