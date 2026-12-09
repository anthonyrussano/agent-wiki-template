---
name: agent-wiki-research
description: Investigate supplied URLs, repositories, papers, documentation, videos, and other sources in depth, independently check material claims, and prepare evidence-backed research articles in the single Agent Wiki. Use for technical deep dives and source research intended for the wiki, not a standalone summary or session-findings capture. Publish only with explicit authorization.
---

# Agent Wiki Research

Turn supplied sources into deep dives a future reader can understand without
the chat. Explain the subject, verify material claims and connect existing wiki
knowledge while preserving access limits and uncertainty.

## Shared documentation dependency

Load [agent-wiki-documentation](../agent-wiki-documentation/SKILL.md) before wiki
edits. It owns the canonical destination, contribution instructions, evidence
reconciliation, article placement, safe assets, validation and authorized delivery.
Use its writing and visual references when relevant. If the complete dependency
is missing, continue independent read-only research and report it before wiki
edits or publication. Do not guess another wiki or duplicate its workflow here.

There is exactly one destination: `example-org/agent-wiki`, normally
`~/Projects/agent-wiki`, regardless of the active project. A different working
checkout does not change that destination. Research's `Research/` category and
project articles are part of this same wiki. Never create a project wiki, select
a template, or redirect content to another repository.

Skill invocation or automatic discovery grants no external-mutation authority.
Use actual user/session authorization and the documentation skill's shared
[publication procedure](../agent-wiki-documentation/references/publication.md).
Honor draft-only, local-only and no-merge limits. Named invocation alone does not
authorize committing, pushing, opening PRs, merging or host administration.

## Find the owning research articles

Read the canonical wiki's research overview and nearby article bodies. The
current general research entry point is **Tech Research Notes Overview**.
Search by title, source URL, author, repository and claims. Update an owning
article when the source extends it. Group related inputs coherently; split
unrelated topics or audiences when useful. Cover every supplied source,
including access gaps. Keep project-specific documentation in its established
project category and maintain appropriate overview navigation.

## Read and investigate

Read [references/source-access.md](references/source-access.md) for source access,
linked-resource coverage, and screenshot/image handling. Use it before retrieval.

Read each supplied source in full, including relevant figures, appendices, code,
or the available video transcript. Do not equate an excerpt, abstract, screenshot,
search result, or partial transcript with complete access. If full access fails,
state the precise gap and its effect on the article. Ask for missing source text
only when it is necessary to support the requested result.

Maintain a working source ledger with canonical URL, title, author/handle,
publication date, access date, version/revision where relevant, reading coverage,
and supported claims. It can stay in scratch space. Publish only the useful,
sanitized source inventory and citations, not a raw browser or account dump.

Inventory every resource cited, embedded, or discussed by each supplied source.
Read those needed to understand or check its claims. Record remaining resources
with an honest status such as unavailable, reviewed, or listed but not reviewed.
Exclude navigation, login, advertising, tracking, and unrelated recommendations.
Do not recursively crawl every outbound link. Follow further references when a
material claim needs them.

Research the subject beyond the supplied links. Prefer original papers, official
docs, source code, specifications, release notes, and reproducible experiments.
Use credible discussion for objections or experience, with its limits clear.
Read retrieved pages before citing them. Check time-sensitive facts and identify
versions, publication dates, and observation dates separately.

Concentrate verification on central claims, disputed results, and practical
recommendations. Follow the available evidence, not a fixed source-count quota.
Retain credible disagreement, weak methodology, and missing evidence. Do not
turn vendor claims into verified results by repeating them across sources.

Research is read-only by default. Run relevant, bounded examples only when safe
and within the task. Do not execute untrusted repository scripts, provision
services, change production state, or incur charges just to validate an article.

## Write a standalone deep dive

Use a specific, unique title that names the subject and useful angle. Preserve
published titles when updating an article. Scaffold with Agent Wiki's CLI.
The research overview owns its current folder and format conventions.

Use this shape, adapting section names and depth to the material:

1. **TL;DR:** the main finding, why it matters, and the most important limitation.
2. **Source:** original URLs, author/handle, publication and access dates, and the
   linked-resource inventory with reading status where needed.
3. **Background:** enough context to understand the subject and terminology.
4. **Key ideas:** explain the argument in plain language, including tradeoffs.
5. **Technical details:** mechanisms, evidence, diagrams, and useful code or
   commands. Identify exact versions and whether examples were actually run.
6. **Relevance to existing wiki knowledge:** link the owning articles and explain
   the connection. Label proposed applications as ideas or untested follow-up.
7. **Open questions / things to try:** unresolved evidence and concrete next checks.
8. **Glossary:** only terms the intended reader needs explained.
9. **Sources:** footnotes near the claims they support, with descriptive links.

Separate **Source claims**, **Verified**, and **Analysis** near the relevant
claims. State what verification established: a documented interface, an inspected
implementation, a reproduced result, or live behavior. Reading documentation does
not establish that a command ran successfully. Keep benchmarks, sample sizes,
baselines, scope, costs, and uncertainty with their claims.

Quote short excerpts only. Synthesize in original prose. Do not republish complete
articles, transcripts, papers, or repository documentation as wiki artifacts.
Add useful source-page screenshots and images through the access reference.
Use diagrams only when they clarify structure or behavior, following `agent-wiki-documentation`.

Make related-wiki links substantive. Explain agreement, contradiction, a changed
assumption, or a plausible application. Do not invent a connection to every input
or rewrite unrelated articles merely to add backlinks. Keep operational procedures
in their owning runbooks and link them rather than duplicating them.

## Research experience

On the trusted personal setup, this skill invocation authorizes the usual sanitized research outcome capture through the documentation skill's [agent-learning](../agent-learning/SKILL.md)
delegation for session outcomes. Record source-access coverage, citation checks,
unsupported claims, retrieval failures, human corrections and unresolved limits.
Do not upload source packets or private prompts. Retrieval at task start is a
separate agent-level integration; end-of-session capture does not install it.

## Integrate, validate, and deliver

Add or update the article's link and concise description in the research overview.
Adjust counts or dated status there only when verified. Join the best-fitting
research synthesis with a **Part of:** `{% post_link "Exact Synthesis Title" %}`
backlink, and add the article to that synthesis child table. Use
`research_index: false` only for operational working notes that should not appear
in the research overview. Use native `post_link`, `site_link`, and image tags as
Agent Wiki requires. Link every retained asset from an owning article.

Save a local copy of each cited source under
`source/content/artifacts/ARTICLE_SLUG/` when the fetch succeeds. Store
downloadable Markdown as `.md.txt`. Then record the source in the append-only
ingest log (not a chat archive):

```bash
node source/bin/wiki.js ingest --url URL --artifact artifacts/ARTICLE_SLUG/file
```

If a source cannot be fetched, record the failure instead of inventing a copy:

```bash
node source/bin/wiki.js ingest --url URL --failed --reason "HTTP 502" --article ARTICLE_SLUG
```

`wiki lint` requires this coverage when a research article file is first added.
Run `node source/bin/wiki.js health` to see gaps in articles already on main.

Review coverage before publication: each supplied URL has an outcome, important
claims have supporting evidence or an explicit gap, and visuals have provenance
and a privacy review. Check the prose against agent-wiki-documentation's writing guide.

Delegate validation, source delivery and reader-visible verification to
`agent-wiki-documentation` and its shared publication reference. Do not maintain
a research-specific contribution or publishing sequence.

Return each article's title, verified live URL when available, and a few sentences
of key takeaways. Include PR links, actual delivery state, and material access or
verification limits. For drafts, provide local article paths instead of an
unverified live link. Do not turn the handoff into a research transcript.
