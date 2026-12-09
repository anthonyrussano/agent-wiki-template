---
name: agent-wiki-documentation
description: Capture and maintain durable, evidence-backed documentation from coding sessions, implementations, investigations, troubleshooting, and project work in the single Agent Wiki. Reconcile existing knowledge, maintain project context, validate changes, and publish only within explicit authorization. Not a source-research deep dive.
---

# Agent Wiki Documentation

Turn session evidence into knowledge another human or agent can reuse without
access to the chat or private scratchpad.

## Quick start (5 steps)

1. Check git status and search first: `node source/bin/wiki.js search "TOPIC"`, `context "PROJECT"`, and `tags` (reuse canonical tag spelling).
2. Update the owning article when one exists; otherwise scaffold with `node source/bin/wiki.js new --title "..." --project "..." --tags "..."`.
3. Retain evidence dates, commands, exact errors, sources, and limitations; never commit credentials or private exports.
4. Validate before delivery: `node source/bin/wiki.js lint --strict`, `npm --prefix source test`, `clean`/`build`/`verify`.
5. Delegate sanitized personal session outcome capture to `agent-learning` when on the personal LAN/VPN setup, then follow [publication.md](references/publication.md).

## One destination, from every project

The sole authoritative documentation repository is
`https://github.com/example-org/agent-wiki`, normally at
`~/Projects/agent-wiki`. All projects use it. The active project's repository
does not own its wiki documentation. There is no project-wiki selection,
template fallback, or alternate documentation destination.

Start with that fixed checkout. Inspect its Git ownership, remote, status,
upstream freshness and worktrees. Preserve unrelated work there and in the
active project. If it is missing or its remote identifies another repository,
report the mismatch. Do not create a replacement wiki or repurpose the active
project. An instruction to work in another checkout does not silently redirect
canonical wiki content. Clarify a conflicting destination while continuing
independent investigation or implementation that does not depend on it.

An isolated worktree of this same canonical repository is appropriate for a
focused change when the primary checkout has unrelated edits. Check its remote
and branch, and preserve existing worktrees. It is an editing workspace, not
another wiki. Do not select a sibling merely because it is newer.

Use absolute paths or change directory explicitly for wiki operations. From
another project's working directory:

```bash
git -C "$HOME/Projects/agent-wiki" status --short --branch
cd "$HOME/Projects/agent-wiki"
node source/bin/wiki.js search "TOPIC SYSTEM EXACT ERROR"
node source/bin/wiki.js context "PROJECT NAME"
```

Read the canonical repository's `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, and
`source/content/_posts/template`. Contribution standards and article placement
are authoritative in `CONTRIBUTING.md`; do not duplicate them in project repos.
For unavailable checkouts, the served `https://wiki.internal/llms.txt`,
`api/articles.json`, `api/changes.json`, and selected `ARTICLE_URL/index.md`
support read-only reconciliation. They do not establish local Git freshness or
authorize creating a different destination.

For a personal host without a canonical checkout, use the installed learning
client's global wiki retrieval and the served read-only exports. Supported sanitized
personal episode capture can still complete without a local Git checkout. Report
any canonical article edits as pending access to the owning checkout. Do not create
a replacement wiki, copy publication credentials or block independent capture.

## Discover and reconcile

Search titles, project names, source URLs, commands and exact errors. Read the
owning article, project overview and related article bodies before drafting.
Use `node source/bin/wiki.js projects`, `context "PROJECT NAME" --list` and
`recent --days 14` when useful. Cached upstream counts do not prove remote
freshness; fetch before authorized publication.

For each important claim retain its evidence date, environment, version,
observation, scope and uncertainty. A Git update date does not reverify facts.
Distinguish live observations, inspected code, documented-but-untested commands,
proposals, historical evidence and model-only results. Replay a model defect
against real code before calling it confirmed. Do not rerun disruptive commands
just to collect documentation evidence.

Update the authoritative owning article when possible. Add a distinct article
only for a distinct task, boundary, decision or audience. Reconcile conflicts,
record supersession with dates, and preserve useful history. Repeated evidence
without a new finding can justify no change. Do not manufacture an article or PR.

## Write and integrate

Read [writing-style.md](references/writing-style.md) before prose changes.
Preserve precise commands, quoted errors, sources, dates and limitations.
Follow the wiki's established `Active Projects/PROJECT NAME/`, `Research/`,
`Reference/`, and `Operations/Runbooks/` conventions. Keep project context
together; maintain its overview, decisions, next actions and substantive links.
All procedures and documentation belong in Agent Wiki, including Research and
its tools. Code/configuration/tests can stay with executable projects; link to
their owning source revisions without maintaining competing documentation.

Use the wiki CLI to scaffold and check collisions. Preserve published titles,
slugs and canonical tag spelling. Link assets from their owning articles:

```markdown
{% post_link "Exact Article Title" %}
{% site_link artifacts/ARTICLE_SLUG/report.csv "Download report" %}
{% img /artifacts/ARTICLE_SLUG/diagram.png '"Architecture" "Meaningful alt text"' %}
```

Never commit credentials, authentication material, private keys, cookies,
private personal data, raw email/database records, confidential exports, or full
model prompts/source packets. Sanitize diagrams, screenshots and artifact
metadata as well as prose. Do not silently rewrite history if exposed material
is discovered; flag it for separate remediation.

## Visual evidence

Read [visuals.md](references/visuals.md) when diagrams, charts, behavioral models,
or screenshots materially help. Use the existing diagram, statechart and chart
tools with their own instructions and container policies. Keep sources, reviewed
renders, evidence and model limitations together under
`source/content/artifacts/ARTICLE_SLUG/`. A successful render is not visual review.
Missing optional tools do not block useful prose or justify invented evidence.

## Structured outcome capture

On the trusted personal LAN/VPN setup, invoking this skill also authorizes supported sanitized session-outcome capture. Load
[agent-learning](../agent-learning/SKILL.md) after the documentation work. Do not ask for another learning opt-in or require a project label. Delegate
structured outcomes, evidence validation, corrections and central ingestion to it.
Do not copy its collection or privacy procedure here. Preserve unknown outcomes
and distinguish completed documentation from verified task success. Unavailable
learning access does not block this documentation workflow.

## Validate and deliver

Read [publication.md](references/publication.md) for the shared validation,
GitHub authorization and live-delivery procedure. Both wiki skills use it.
Capture requests, skill invocation and automatic discovery do not authorize
commits, pushes, PRs, merges, sending messages, or host administration. Honor
existing explicit authorization without asking again. Wiki Keeper's scheduled
triage auto-merge is that existing authorization; publication.md states its
guardrails. Respect local-only, draft-only and no-merge limits; finish
independent authorized work first.

Report what changed, evidence and limitations, actual checks, local or live
article links, and the precise delivery state. Never equate green CI, source
merge and verified reader-visible publication.
