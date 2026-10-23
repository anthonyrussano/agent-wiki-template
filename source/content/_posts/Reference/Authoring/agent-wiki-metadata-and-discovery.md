---
title: "Agent Wiki Metadata and Discovery"
description: "How front matter, keywords, folders, Git history and agent exports make articles discoverable."
tags:
  - Documentation
  - Metadata
  - Knowledge Base
status: Current
---
## Front matter is article metadata

Each article begins with YAML. This example uses all recommended article fields plus optional presentation fields:

```yaml
---
title: Team Knowledge Base Access Review
description: Scope, evidence and follow-up for the team access review.
status: Planned
overview: true
tags:
  - Documentation
  - Metadata
image: img/sample-knowledge-flow.svg
image_alt: Articles flow through validation to a browsable wiki and agent exports.
---
```

| Field | Behavior |
| --- | --- |
| `title` | Required; supplies the heading and title-based permalink |
| `description` | Recommended; appears in article summaries, search and agent indexes |
| `tags` | Displayed as **Keywords**; creates shared keyword pages across folders |
| `status` | Optional short badge, such as Current, Planned, Historical or Superseded |
| `overview` | Optional Boolean; identifies the overview when the title or filename does not already contain “overview” |
| `image` | Optional image path or external HTTP(S) URL; a filename alone refers to `img/` |
| `image_alt` | Describes meaningful image content for readers using assistive technology |

The showcase demonstrates `image` and `image_alt`. The {% post_link "Example Knowledge Base Overview" %} uses `overview: true` and a **Planned** status. A status label does not verify completion: state its meaning and evidence date in the article body.

## Folders supply categories

The file `Reference/Authoring/agent-wiki-markdown-showcase.md` appears under **Reference → Authoring**. The project decision has three category levels: **Active Projects → Example Knowledge Base → Decisions**.

Do not duplicate those folders in a `categories` front-matter field. Files need descriptive lowercase kebab-case names ending in `.md`. Titles must be globally distinct: two files named differently but both titled “Overview” still compete for the same URL.

## Keywords and descriptions

Use `tags` for article keywords. Reuse canonical spelling, such as **Documentation**, rather than creating `documentation` or `Docs` for the same concept. Tag definitions in `source/content/_data/description.yml` provide explanatory text on keyword pages.

The `keywords` setting in `source/_config.yml` is site-wide configuration. It is not a replacement for article tags, and a per-article `keywords` field does not create keyword pages in this template.

## Search syntax

| Query | Meaning |
| --- | --- |
| `folder decision` | Search relevant title, keyword, heading and body matches |
| `"knowledge base"` | Match the phrase |
| `documentation -meeting` | Exclude matches containing meeting |
| `tag:Markdown` | Filter by keyword |
| `in:"Active Projects"` | Filter by folder path |
| `title:overview` | Filter by title |
| `tag:Documentation in:Reference` | Combine keyword and folder filters |

The browser and CLI share search ranking. Press `/` to focus browser search. A browser search query is kept in the URL for sharing.

```bash
node source/bin/wiki.js search 'tag:Documentation in:Reference'
node source/bin/wiki.js search '"knowledge base" -meeting' --json
node source/bin/wiki.js context "Example Knowledge Base" --list
```

## Dates, history and relationships

Created/updated timestamps, revision count and last commit come from Git history. Use a full checkout; shallow history limits those facts. Uncommitted edits may show a local badge. Do not maintain `date` or `updated` front matter for ordinary articles.

Git update time is not a review or verification date. Record a factual observation's **as-of date and environment in the body**, even when the page was edited more recently. The meeting sample includes its fictional meeting date without falsifying the Git dates.

Internal article links generate backlinks. Shared project membership, categories, tags and direct links help identify related articles. Use the overview as a project's navigation entry point and keep it linked to all its supporting articles.

## Agent-readable outputs

A build includes an {% site_link llms.txt "article index" %}, {% site_link llms-full.txt "full Markdown collection" %}, {% site_link api/articles.json "article manifest" %} and {% site_link api/changes.json "change manifest" %}. Each article has an `index.md` version linked from its **Markdown** action.

Those outputs carry article metadata and content, not independent verification of the claims. Downloaded Markdown retains Hexo source tags; use the manifest's links or the rendered HTML when resolving them outside Hexo. See {% post_link "Agent Wiki Markdown Showcase" %} for portable authoring links and sample artifacts.
