'use strict';

const {
  isResearchArticle,
  isResearchOverview,
  isResearchSynthesis,
  isIndexableResearch,
  articleIsEnforced,
  extractPostLinks,
  extractPartOfTitles,
  extractExternalUrls,
  articleSlug,
  coverageForUrl,
  checkOverviewCounts,
  checkSynthesisCounts
} = require('./research-checks');
const { readLog, listArtifactFiles, verifyLogIntegrity } = require('./ingest-log');

function researchLintProblems({ articles, rawBySource, repoRoot, inScope, isNewFile }) {
  const problems = [];
  const report = (level, rule, file, line, message) => {
    problems.push({ level, rule, file, line: line || 1, message });
  };
  const rawOf = article => rawBySource.get(article.source) || article.markdown || '';
  const titles = new Map(articles.map(article => [article.title, article]));
  const overview = articles.find(isResearchOverview);
  const syntheses = articles.filter(isResearchSynthesis);
  const log = repoRoot ? readLog(repoRoot) : { entries: [], problems: [] };
  const artifacts = repoRoot ? listArtifactFiles(repoRoot) : new Map();

  log.problems.forEach(problem => {
    if (inScope('source/data/ingest-log.md')) {
      report('error', 'ingest-log-format', 'source/data/ingest-log.md', problem.line, problem.message);
    }
  });

  if (overview && inScope(overview.source)) {
    const indexable = articles.filter(article => isIndexableResearch(article, rawOf(article)));
    const counts = checkOverviewCounts(rawOf(overview), indexable.map(article => article.title), syntheses.length);
    counts.problems.forEach(problem => report('error', problem.rule, overview.source, 1, problem.message));
    counts.listed.forEach(title => {
      if (!titles.has(title)) {
        report('error', 'overview-membership', overview.source, 1, `Overview lists "${title}", which does not match a published article title.`);
      }
    });
  }

  articles.filter(isResearchSynthesis).forEach(article => {
    if (!inScope(article.source)) return;
    const result = checkSynthesisCounts(rawOf(article));
    result.problems.forEach(problem => report('error', problem.rule, article.source, 1, problem.message));
  });

  articles.filter(isResearchArticle).forEach(article => {
    if (isResearchOverview(article) || isResearchSynthesis(article)) return;
    const raw = rawOf(article);
    const scoped = inScope(article.source);
    const enforced = Boolean(isNewFile && isNewFile(article.source));
    const indexable = isIndexableResearch(article, raw);

    if (overview && indexable) {
      const listed = new Set(extractPostLinks(rawOf(overview)));
      if (!listed.has(article.title) && (enforced && scoped)) {
        report('error', 'overview-membership', article.source, 1, `New or post-2026-11-26 research article is not listed in the research overview: "${article.title}".`);
      }
    }

    const partOf = extractPartOfTitles(raw);
    if (scoped && enforced && indexable && !partOf.length) {
      report('error', 'missing-part-of', article.source, 1, 'New or post-2026-11-26 research article needs a "Part of" backlink to a research synthesis.');
    }
    if (scoped) {
      partOf.forEach(title => {
        const target = titles.get(title);
        if (!target) {
          report('error', 'part-of-target', article.source, 1, `"Part of" points at "${title}", which does not match a published article title.`);
        }
      });
    }

    if (scoped && enforced && indexable) {
      const slug = articleSlug(article);
      const entries = log.entries.filter(entry => entry.article === slug);
      extractExternalUrls(raw).forEach(url => {
        const result = coverageForUrl(url, entries, artifacts);
        if (!result.ok) {
          const detail = result.reason === 'missing-artifact'
            ? `saved artifact ${result.entry.artifact} is missing`
            : 'no ingest-log artifact or fetch-failure record';
          report('error', 'citation-coverage', article.source, 1, `Citation ${url} has ${detail}.`);
        }
      });
    }
  });

  if (repoRoot) {
    const logInScope = inScope('source/data/ingest-log.md');
    verifyLogIntegrity(repoRoot, log.entries).forEach(problem => {
      if (logInScope || problem.rule === 'citation-drift') {
        report(problem.level || 'error', problem.rule, 'source/data/ingest-log.md', problem.line, problem.message);
      }
    });
  }

  return problems;
}

module.exports = { researchLintProblems };
