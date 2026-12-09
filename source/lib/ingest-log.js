'use strict';

// Append-only ingest log for research sources. One entry records a saved
// artifact (with sha256) or a fetch failure. This is not a chat archive.
// Path is relative to the repository root: source/data/ingest-log.md

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { normalizeUrl } = require('./research-checks');

const LOG_RELATIVE = 'source/data/ingest-log.md';

const HEADER = `# Wiki ingest log

Append-only record of research sources filed into this wiki. Do not use this
file as a chat archive. Add a new heading for each source; never edit or
delete earlier headings.

Format:

    ## [YYYY-MM-DD] ingest | <url> | sha256:<64-hex> | artifacts/<article-slug>/<file> | <article-slug>
    ## [YYYY-MM-DD] fetch-failed | <url> | <reason> | <article-slug>

The date is the access or save date in America/Los_Angeles. The article slug
is the published title slug, which matches the artifact folder name.
`;

const INGEST_RE = /^## \[(\d{4}-\d{2}-\d{2})\] ingest \| (\S+) \| sha256:([0-9a-f]{64}) \| (artifacts\/\S+) \| (\S+)\s*$/;
const FAIL_RE = /^## \[(\d{4}-\d{2}-\d{2})\] fetch-failed \| (\S+) \| (.+?) \| (\S+)\s*$/;

function logPath(repoRoot) {
  return path.join(repoRoot, ...LOG_RELATIVE.split('/'));
}

function parseLog(text) {
  const entries = [];
  const problems = [];
  String(text || '').split('\n').forEach((line, index) => {
    if (!line.startsWith('## [')) return;
    const ingest = INGEST_RE.exec(line);
    if (ingest) {
      entries.push({
        status: 'ingest',
        date: ingest[1],
        url: ingest[2],
        sha256: ingest[3],
        artifact: ingest[4].replace(/\/+$/, ''),
        article: ingest[5],
        line: index + 1,
        raw: line
      });
      return;
    }
    const failed = FAIL_RE.exec(line);
    if (failed) {
      entries.push({
        status: 'fetch-failed',
        date: failed[1],
        url: failed[2],
        reason: failed[3].trim(),
        article: failed[4],
        line: index + 1,
        raw: line
      });
      return;
    }
    problems.push({ line: index + 1, message: `Unrecognized ingest-log heading: ${line}` });
  });
  return { entries, problems };
}

function formatEntry(entry) {
  if (entry.status === 'fetch-failed') {
    return `## [${entry.date}] fetch-failed | ${entry.url} | ${entry.reason} | ${entry.article}`;
  }
  return `## [${entry.date}] ingest | ${entry.url} | sha256:${entry.sha256} | ${entry.artifact} | ${entry.article}`;
}

function readLog(repoRoot) {
  const file = logPath(repoRoot);
  if (!fs.existsSync(file)) return { path: file, text: '', ...parseLog('') };
  const text = fs.readFileSync(file, 'utf8');
  return { path: file, text, ...parseLog(text) };
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  hash.update(fs.readFileSync(filePath));
  return hash.digest('hex');
}

function artifactFullPath(repoRoot, artifact) {
  const relative = String(artifact || '').replace(/^\/+/, '');
  if (!relative.startsWith('artifacts/') || relative.split('/').includes('..')) {
    throw new Error(`Artifact path must start with artifacts/ and stay under that folder: ${artifact}`);
  }
  return path.join(repoRoot, 'source/content', relative);
}

function appendEntry(repoRoot, entry, options = {}) {
  const file = logPath(repoRoot);
  const current = readLog(repoRoot);
  const formatted = formatEntry(entry);
  if (current.entries.some(existing => existing.raw === formatted)) {
    return { appended: false, entry, path: file };
  }
  const body = current.text && current.text.trim() ? current.text.replace(/\s*$/, '\n') : HEADER;
  const next = `${body}\n${formatted}\n`;
  if (!options.dryRun) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, next);
  }
  return { appended: true, entry, path: file, line: formatted };
}

function entriesForArticle(entries, slug) {
  return (entries || []).filter(entry => entry.article === slug);
}

function latestEntryForUrl(entries, url, slug) {
  const normalized = normalizeUrl(url);
  const matches = (entries || []).filter(entry => {
    if (normalizeUrl(entry.url) !== normalized) return false;
    return !slug || entry.article === slug;
  });
  return matches.length ? matches[matches.length - 1] : null;
}

function listArtifactFiles(repoRoot) {
  const root = path.join(repoRoot, 'source/content/artifacts');
  const found = new Map();
  if (!fs.existsSync(root)) return found;
  const walk = directory => {
    fs.readdirSync(directory, { withFileTypes: true }).forEach(entry => {
      const full = path.join(directory, entry.name);
      if (entry.isDirectory()) walk(full);
      else {
        const relative = path.relative(path.join(repoRoot, 'source/content'), full).split(path.sep).join('/');
        found.set(relative, full);
      }
    });
  };
  walk(root);
  return found;
}

function verifyLogIntegrity(repoRoot, entries) {
  const artifacts = listArtifactFiles(repoRoot);
  const problems = [];
  (entries || []).forEach(entry => {
    if (entry.status !== 'ingest') return;
    const full = artifacts.get(entry.artifact);
    if (!full) {
      problems.push({
        rule: 'ingest-artifact-missing',
        level: 'error',
        line: entry.line,
        message: `Ingest log points at missing artifact ${entry.artifact} for ${entry.url}`
      });
      return;
    }
    const actual = sha256File(full);
    if (actual !== entry.sha256) {
      problems.push({
        rule: 'citation-drift',
        level: 'error',
        line: entry.line,
        message: `Artifact ${entry.artifact} hash is ${actual}, but the ingest log records ${entry.sha256}`
      });
    }
  });
  return problems;
}

async function fetchIngestSources(entries, options = {}) {
  const timeout = options.timeout || 15000;
  const issues = [];
  const list = (entries || []).filter(entry => entry.status === 'ingest' && entry.url);
  for (const entry of list) {
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeout);
      const response = await fetch(entry.url, {
        signal: controller.signal,
        redirect: 'follow',
        headers: { 'user-agent': 'AgentWikiHealth/1.0' }
      });
      clearTimeout(timer);
      if (response.status === 404 || response.status === 410) {
        issues.push({
          level: 'warn',
          rule: 'citation-drift',
          file: 'source/data/ingest-log.md',
          message: `${entry.url} now returns HTTP ${response.status}.`
        });
        continue;
      }
      if (!response.ok) {
        issues.push({
          level: 'info',
          rule: 'citation-fetch',
          file: 'source/data/ingest-log.md',
          message: `${entry.url} returned HTTP ${response.status} and was not compared.`
        });
        continue;
      }
      const buffer = Buffer.from(await response.arrayBuffer());
      if (buffer.length > 20 * 1024 * 1024) {
        issues.push({
          level: 'info',
          rule: 'citation-fetch',
          file: 'source/data/ingest-log.md',
          message: `${entry.url} was larger than 20 MiB and was not compared.`
        });
        continue;
      }
      const actual = crypto.createHash('sha256').update(buffer).digest('hex');
      if (actual !== entry.sha256) {
        issues.push({
          level: 'warn',
          rule: 'citation-drift',
          file: 'source/data/ingest-log.md',
          message: `${entry.url} content hash is ${actual}, but the ingest log records ${entry.sha256}.`
        });
      }
    } catch (error) {
      issues.push({
        level: 'info',
        rule: 'citation-fetch',
        file: 'source/data/ingest-log.md',
        message: `${entry.url} could not be fetched (${error.message}).`
      });
    }
  }
  return issues;
}

module.exports = {
  fetchIngestSources,

  LOG_RELATIVE,
  HEADER,
  logPath,
  parseLog,
  formatEntry,
  readLog,
  sha256File,
  artifactFullPath,
  appendEntry,
  entriesForArticle,
  latestEntryForUrl,
  listArtifactFiles,
  verifyLogIntegrity
};
