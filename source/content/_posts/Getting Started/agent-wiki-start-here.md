---
title: "Agent Wiki Start Here"
description: "Explore the starter, understand its layout, and replace the fictional examples with your team knowledge."
tags:
  - Documentation
  - Knowledge Base
  - Workflow
status: Current
---
## Welcome

This starter turns Markdown files into a shared knowledge base that people can browse and agents can read. The sample project, meeting and evidence files are **fictional demonstrations**, not records of an actual department or deployment.

Use the repository README to configure your team name, repository URL and site address before serving the wiki on your LAN. Docker Compose is the recommended hosting option; GitHub Pages is not used. You can use the site without connecting any AI service.

## Explore the site

| Feature | Try it |
| --- | --- |
| Nested folders | Open **Index**, then expand **Reference → Authoring** and **Active Projects → Example Knowledge Base → Decisions** |
| Keywords | Open **Keywords**, then choose **Documentation**; tags connect articles across categories |
| Search | Search `tag:Markdown`, `"fictional"`, `in:"Active Projects"`, or `title:overview` |
| Article catalog | Open **All articles**, filter by a word, and sort by title or updated date |
| Article outline | Use the outline above this body to jump to a section |
| Project context | Read {% post_link "Example Knowledge Base Overview" %} and follow its supporting articles |
| Formatting | Browse {% post_link "Agent Wiki Markdown Showcase" %} |
| Related knowledge | Scroll to **Referenced by**, **Related**, or **More in…** when present |
| Source and history | Article actions open the configured repository; they work after the files are committed there |

The home change feed, revision counts and last-commit messages need your own article commits. A fresh, uncommitted template has no history to display. Dates fall back to local file times until the content has Git history. Badges and stale notices use elapsed time; do not fabricate historical dates to make a demo badge appear.

## Capture your first finding

1. Search for an article that already owns the topic.
2. Load any existing project context.
3. Put project decisions, research and notes under `Active Projects/PROJECT NAME/`. Put reusable procedures in a subject folder.
4. Give the article a specific title, description and focused tags.
5. State the evidence date, environment, what you observed and what remains uncertain.
6. Add safe reproduction steps, useful source links and follow-up ownership.
7. Lint and build before review and publication.

For a concrete procedure, see {% post_link "Sample Documentation Health Check" %}. For field definitions and search syntax, see {% post_link "Agent Wiki Metadata and Discovery" %}.

## Work locally with an agent

From the repository root, after installing dependencies:

```bash
node source/bin/wiki.js search "folder decision"
node source/bin/wiki.js context "Example Knowledge Base"
node source/bin/wiki.js projects --json
node source/bin/wiki.js recent --days 14
```

Read `AGENTS.md` and `CONTRIBUTING.md` in the repository before editing. Agents should improve existing articles and record reusable findings rather than dump chat transcripts.

## Replace the examples

The seven sample articles can be removed after you have explored them. The README lists their files and supporting assets. Keep `_posts/template`, the wiki application and the contributor guidance; then add your own first article. Replace tag definitions with your team's vocabulary.

Do not publish personal information, confidential exports or credentials. Hosting visibility determines who can read both the HTML and the agent exports.
