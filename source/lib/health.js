'use strict';

// Periodic health report for the wiki. This is a report, not a publish gate.
// `wiki lint` still blocks publishing. Run `node source/bin/wiki.js health`.

const fs = require('node:fs');
const path = require('node:path');
const {
  isResearchArticle,
  isResearchOverview,
  isResearchSynthesis,
  isIndexableResearch,
  extractPostLinks,
  extractPartOfTitles,
  extractExternalUrls,
  articleSlug,
  coverageForUrl,
  checkOverviewCounts,
  checkSynthesisCounts,
  day
} = require('./research-checks');
const { readLog, listArtifactFiles, verifyLogIntegrity } = require('./ingest-log');

const DEFAULT_STALE_DAYS = 180;

function staleDaysAgo(days, now = new Date()) {
  const then = new Date(now.getTime() - Number(days) * 24 * 60 * 60 * 1000);
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Los_Angeles',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(then);
}

function articleFile(article) {
  return article.source || article.file;
}

function rawFor(article, rawBySource) {
  return rawBySource.get(article.source) || article.markdown || '';
}

function buildHealthReport({ articles, rawBySource, repoRoot, now, staleDays = DEFAULT_STALE_DAYS, fetched = [] }) {
  const issues = [];
  const push = (level, rule, file, message, extra = {}) => {
    issues.push({ level, rule, file, message, ...extra });
  };

  const overview = articles.find(isResearchOverview);
  const syntheses = articles.filter(isResearchSynthesis);
  const rawMap = rawBySource || new Map();
  const log = repoRoot ? readLog(repoRoot) : { entries: [], problems: [], text: '' };
  const artifacts = repoRoot ? listArtifactFiles(repoRoot) : new Map();
  const cutoff = staleDaysAgo(staleDays, now);
  const titles = new Map(articles.map(article => [article.title, article]));

  log.problems.forEach(problem => {
    push('warn', 'ingest-log-format', 'source/data/ingest-log.md', problem.message, { line: problem.line });
  });

  if (overview) {
    const indexable = articles.filter(article => isIndexableResearch(article, rawFor(article, rawMap)));
    const counts = checkOverviewCounts(rawFor(overview, rawMap), indexable.map(article => article.title), syntheses.length);
    counts.problems.forEach(problem => push('warn', problem.rule, articleFile(overview), problem.message));
    const listed = new Set(extractPostLinks(rawFor(overview, rawMap)));
    indexable.forEach(article => {
      if (!listed.has(article.title)) {
        push('warn', 'overview-membership', articleFile(article), `Research article is not listed in the research overview: "${article.title}"`);
      }
    });
    counts.listed.forEach(title => {
      if (!titles.has(title)) {
        push('warn', 'overview-membership', articleFile(overview), `Overview lists "${title}", which does not match a published article title.`);
      }
    });
  }

  syntheses.forEach(article => {
    const result = checkSynthesisCounts(rawFor(article, rawMap));
    result.problems.forEach(problem => push('warn', problem.rule, articleFile(article), problem.message));
    result.children.forEach(title => {
      if (!titles.has(title)) {
        push('warn', 'part-of-target', articleFile(article), `Child table lists "${title}", which does not match a published article title.`);
      }
    });
  });

  articles.filter(isResearchArticle).forEach(article => {
    if (isResearchOverview(article) || isResearchSynthesis(article)) return;
    const raw = rawFor(article, rawMap);
    const partOf = extractPartOfTitles(raw);
    if (!partOf.length && isIndexableResearch(article, raw)) {
      push('warn', 'missing-part-of', articleFile(article), `Research article has no "Part of" backlink to a synthesis.`);
    }
    partOf.forEach(title => {
      const target = titles.get(title);
      if (!target) {
        push('warn', 'part-of-target', articleFile(article), `"Part of" points at "${title}", which does not match a published article title.`);
        return;
      }
    });

    const slug = articleSlug(article);
    const entries = log.entries.filter(entry => entry.article === slug);
    const missing = extractExternalUrls(raw).filter(url => !coverageForUrl(url, entries, artifacts).ok);
    if (missing.length) {
      push('warn', 'citation-coverage', articleFile(article),
        `${missing.length} external citation(s) have no ingest-log artifact or fetch-failure record.`,
        { count: missing.length, urls: missing });
    }
  });

  if (repoRoot) verifyLogIntegrity(repoRoot, log.entries).forEach(problem => {
    push(problem.level || 'error', problem.rule, 'source/data/ingest-log.md', problem.message, { line: problem.line });
  });

  articles.forEach(article => {
    const updated = day(article.updated);
    if (updated && updated <= cutoff) {
      const current = String(article.status || '').toLowerCase() === 'current';
      push('warn', current ? 'stale-current' : 'stale', articleFile(article),
        `Last updated ${updated}, older than ${staleDays} days.` + (current ? ' Front matter still says status: Current.' : ''));
    }
  });

  (fetched || []).forEach(item => {
    push(item.level || 'warn', item.rule || 'citation-drift', item.file || 'source/data/ingest-log.md', item.message);
  });

  const counts = {};
  issues.forEach(issue => {
    counts[issue.rule] = (counts[issue.rule] || 0) + 1;
  });

  return {
    generated: (now || new Date()).toISOString(),
    stale_days: Number(staleDays),
    ingest_entries: log.entries.length,
    summary: counts,
    issues
  };
}

function formatHealthReport(report, options = {}) {
  const lines = [];
  const total = report.issues.length;
  const coverage = report.issues.filter(issue => issue.rule === 'citation-coverage');
  const coverageUrls = coverage.reduce((sum, issue) => sum + (issue.count || 1), 0);
  lines.push(`Wiki health: ${total} issue(s) across ${Object.keys(report.summary).length} type(s). Stale window: ${report.stale_days} days. Ingest log entries: ${report.ingest_entries}.`);
  if (coverage.length) {
    lines.push(`Citation coverage: ${coverageUrls} uncovered URL(s) in ${coverage.length} article(s). Lint still fails new research articles dated 2026-11-26 or later.`);
  }
  if (!total) {
    lines.push('No issues found.');
    return lines.join('\n');
  }
  const groups = new Map();
  report.issues.forEach(issue => {
    const key = issue.rule;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(issue);
  });
  [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0])).forEach(([rule, items]) => {
    lines.push('');
    if (rule === 'citation-coverage' && !options.citations) {
      const urls = items.reduce((sum, issue) => sum + (issue.count || 1), 0);
      lines.push(`citation-coverage (${items.length} articles, ${urls} URLs)`);
      lines.push(`  WARN ${items.length} research articles have uncovered citations (${urls} URLs). Run \`wiki health --citations\` to list them.`);
      return;
    }
    const label = rule === 'citation-coverage'
      ? `${rule} (${items.length} articles, ${items.reduce((sum, issue) => sum + (issue.count || 1), 0)} URLs)`
      : `${rule} (${items.length})`;
    lines.push(label);
    items
      .sort((a, b) => (b.count || 0) - (a.count || 0) || a.file.localeCompare(b.file))
      .forEach(issue => {
        lines.push(`  ${issue.level.toUpperCase()} ${issue.file}  ${issue.message}`);
      });
  });
  return lines.join('\n');
}

function loadRawBySource(articles, repoRoot) {
  const map = new Map();
  articles.forEach(article => {
    if (!article.source) return;
    const full = path.isAbsolute(article.source) ? article.source : path.join(repoRoot, article.source);
    if (fs.existsSync(full)) map.set(article.source, fs.readFileSync(full, 'utf8'));
  });
  return map;
}

module.exports = {
  DEFAULT_STALE_DAYS,
  staleDaysAgo,
  buildHealthReport,
  formatHealthReport,
  loadRawBySource
};
