---
title: "Sample Documentation Health Check"
description: "A reusable local validation runbook with prerequisites, expected results and recovery guidance."
tags:
  - Documentation
  - Operations
  - Workflow
status: Current
---
## Purpose and scope

Use this runbook to validate local article edits before review. The commands operate on this repository; they do not publish a site or query a production service. The paths and scripts below are part of the template. External system procedures should also state an evidence date and the environment in which they were verified.

## Prerequisites

- A local checkout and Node.js 24, matching `source/.nvmrc`.
- npm and network access for the initial dependency installation.
- Your changes saved under `source/content/`.
- The repository's `AGENTS.md` and `CONTRIBUTING.md` reviewed.

## Procedure

From the repository root:

```bash
git status --short --branch
npm --prefix source ci
node source/bin/wiki.js lint --all --strict
npm --prefix source test
npm --prefix source run clean
npm --prefix source run build
npm --prefix source run verify
git diff --check
```

Expected results: zero lint errors and warnings, passing setup tests, a successful Hexo build, and a verifier result naming the generated article/page counts. After replacing the sample content, the counts should reflect your own collection. `docs/` and `node_modules/` are ignored build/dependency directories.

## Inspect the rendered result

```bash
npm --prefix source run server
```

Open the local address with the `root` from `source/_config.yml`. Check the article's category path, metadata, keywords, outline, code, images and downloads. Use search with a distinctive phrase from your edit. Test a narrow viewport if you changed layout or presentation.

Confirm that source/history/editor links point at your repository. In a new local starter they will not resolve remotely until those files are committed and published there.

## Recovery

| Symptom | Check |
| --- | --- |
| The server opens a 404 at `/` | Open the configured site root, such as `/` or `/wiki/` |
| An internal article link fails | Use the exact existing title in `post_link`; inspect the target permalink |
| An asset works locally but fails under a renamed repository | Use `site_link` for downloads and the portable image tag |
| Lint reports a duplicate URL | Give articles globally distinct titles; folders do not isolate title-based URLs |
| Keyword spelling warnings appear | Reuse a canonical tag spelling |
| Git dates or change feed are missing | Create your own article commits and use a full clone; do not copy private history into a starter |
| A Markdown download renders as another page | Rename the download to `.md.txt` and update its owning link |

## Evidence and handoff

Record the validation commands and results in the pull request. State what you did not test, especially live deployment or user access. A local build establishes local rendering, not publication.

The {% post_link "Example Knowledge Base Overview" %} links to this reusable procedure instead of duplicating it. For formatting cases, use {% post_link "Agent Wiki Markdown Showcase" %}.
