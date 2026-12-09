# Focus Triage and Daily Digest Structure

Weekly file: `source/content/_posts/Briefings/agent-wiki-focus-triage-YYYY-MM-DD.md`

Daily file: `source/content/_posts/Briefings/agent-wiki-daily-digest-YYYY-MM-DD.md`

Omit empty filler. Daily reports stay short. Weekly reports keep the fuller
lists.

## Front matter

Weekly:

```yaml
---
title: "Agent Wiki Focus Triage YYYY-MM-DD"
description: "Prioritized focus triage across all Agent Wiki articles as of YYYY-MM-DD."
status: Current
triage_report: true
triage_scope: corpus
tags:
  - Workflow
  - Operations
---
```

Daily uses title `Agent Wiki Daily Digest YYYY-MM-DD` and a description that
says it is the daily digest. A scoped report sets `triage_scope` to a name
other than `corpus` (for example `career`) and does not carry the corpus ledger.

- Reuse tags from `source/content/_data/description.yml`. `Workflow` and
  `Operations` are the usual pair. A career scope may use `Careers` as well.
- Never set `categories`, `date`, or `updated`.
- `triage_report: true` keeps the article out of the primary signal lists.
- Use `{% post_link "Exact Article Title" %}` for every internal article link.

## Daily sections

1. **What to focus on next.** Three items. For each: why now, the next action,
   the source article and evidence date, and whether the urgency is stated or
   inferred.
2. **What changed in the last 24 hours.** Commits and new, edited, or moved
   pages, grouped by the contributor or bot the scanner names. Say when the
   window is quiet.
3. **To-dos.** Three subsections: new, still open, done. Use the ledger rules
   below.
4. **Gaps.** Empty or thin categories, stubs, `TODO`/`FIXME` markers, and
   broken internal links. Keep this shorter than the focus list.
5. **Coverage.** Date, HEAD, articles scanned, and whether `agent-learning`
   was available.

## Weekly sections

1. **Executive Summary: What to Focus On Next.** Top 3–5. Columns: item, why
   now, concrete next action, source and evidence date, and confidence
   (stated deadline, observed open loop, or inferred).
2. **What Changed in the Last 24 Hours.** Same grouping as the daily report.
3. **Time-Sensitive Items and Deadlines.** Immediate (now through 14 days),
   near-term (15–60 days), and later. Label each date as a stated external
   deadline, a dated operational window, or inferred urgency.
4. **Active Projects Momentum and Unfinished Loops.** Recently active work
   (14–30 days) with the open loop that blocks done, and projects idle 30 days
   or more that still have a follow-up.
5. **High-Priority Issues, Blockers, and Risks.** Include the last observed
   date. Say when runtime status was not checked again.
6. **To-dos.** New, still open, and done, from the ledger.
7. **Interpretation.** Where attention is split, what recent work unlocks, and
   what is safe to defer. Include changes since the previous weekly report.
8. **Gaps and Wiki Health.** Category gaps from the scanner, then a compact
   `wiki health` summary (stale Current pages, index drift, citation gaps).
   Keep this separate from the focus list.
9. **Coverage, Method, and Limitations.** Date, HEAD, counts scanned and
   deep-read, prior reports checked, excluded sample and inactive articles,
   `agent-learning` availability, and the limit that the wiki can lag live
   systems.

## Ledger fence

Put this fence at the end of every corpus report. It is the source the next
scan compares. The reader table above it must match these ids and states.

```triage-todos
- id: short-stable-id
  state: open
  opened: YYYY-MM-DD
  closed:
  source: "Exact Article Title"
  text: One sentence that says the unfinished work.
```

- `state` is `open` or `done`.
- `source` is the exact published title, or empty when the item has no single article.
- `closed` is blank while the item is open.
- Keep `id` stable across reports.
- On a done item, set `closed` and add `reason` with the evidence.

The scanner's **still open** list is copied forward. **Done since previous**
becomes `done`. **New candidates** are optional; add one only after the deep
read. Do not invent a deadline in the item text.

## Privacy and quality

Before committing:

- No credentials, tokens, private keys, cookies, raw personal contact details,
  or raw transcripts.
- Every `{% post_link %}` uses an exact published title.
- `node source/bin/wiki.js lint --all --strict` passes with zero errors and
  zero warnings on the changed articles.
- The report separates observed evidence from synthesis and does not invent
  live verification.
