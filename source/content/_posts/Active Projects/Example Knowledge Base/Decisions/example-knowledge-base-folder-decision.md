---
title: "Example Knowledge Base Folder Decision"
description: "A fictional decision record showing context, alternatives, consequences and links."
tags:
  - Documentation
  - Sample Project
status: Sample
---
## Decision context

**Fictional decision record, dated 2026-10-01.** The Example Knowledge Base project needs both a traceable project history and procedures that stay useful after the project ends.

This record illustrates a decision format. It is not approval for an actual organization's information architecture.

## Selected approach

Keep project scope, decisions and meeting notes together under `Active Projects/Example Knowledge Base/`. Keep the reusable validation runbook under `Operations/Runbooks/`. Link that runbook from the project overview.

## Alternatives considered

| Alternative | Advantage | Tradeoff |
| --- | --- | --- |
| Put everything in one project folder | Simple project browsing | Reusable procedures are harder to find after the project ends |
| Split everything by technology | Familiar subject navigation | One project's decisions become scattered |
| Keep project records together and cross-link reusable guides | Preserves project context and canonical procedures | Requires a maintained overview and links |

## Consequences

- The overview must link every supporting project article.
- A procedure should have one authoritative copy.
- Nested folders are created when they contain useful records; an empty folder tree adds no value.
- Globally specific titles protect the site's shared title-based permalink namespace.

## Evidence and follow-up

The {% post_link "Example Knowledge Base Overview" %} and {% post_link "Sample Documentation Health Check" %} demonstrate the layout. The {% post_link "Example Knowledge Base Meeting Notes 2026-10-01" %} records the fictional follow-up.

For real decisions, cite the reviewed proposal, evidence and approval record. Record superseding decisions explicitly rather than silently rewriting why the original choice was made.
