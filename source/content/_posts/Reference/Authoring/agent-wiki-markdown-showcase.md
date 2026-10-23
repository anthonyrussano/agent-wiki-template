---
title: "Agent Wiki Markdown Showcase"
description: "A rendered gallery of supported Markdown, images, portable links and downloadable sample files."
tags:
  - Documentation
  - Markdown
status: Current
image: img/sample-knowledge-flow.svg
image_alt: Markdown articles pass through validation to a website and agent-readable exports.
---
## About this gallery

Every example below is safe demonstration content. Compare the rendered article with its **Source** or **Markdown** action to see the authoring syntax. The small illustration and download files were authored for this template; they contain no operational evidence or real measurements.

## Text and emphasis

A paragraph can contain **bold text**, *emphasis*, ***both together***, ~~a retired phrase~~, and `inline code`. Escape punctuation when you want literal characters: \*this is not emphasis\*.

Separate paragraphs with a blank line. A hard line break can use a backslash at the end of a line.\
This sentence starts on the next line in the same paragraph.

### A third-level heading

Second-, third- and fourth-level headings appear in the article outline. Keep headings descriptive so search can link to the relevant section.

#### A fourth-level heading

Use deeper levels sparingly. The page title already supplies the top-level heading.

## Lists and checklists

- A short unordered list item.
- A second item with nested detail:
  - A child item.
  - Another child with `code`.

1. Gather the relevant context.
2. Record the finding and its limitations.
3. Validate the article and request review.

Markdown task-list syntax is not enabled in this renderer. For a static visual checklist, use simple HTML with disabled controls:

<ul>
<li><label><input type="checkbox" checked disabled> Sample article drafted</label></li>
<li><label><input type="checkbox" disabled> Department review pending</label></li>
</ul>

These controls are illustrative, not persisted project state. Keep actual work status in the team's issue tracker.

## Quotes and callouts

> **Observation:** A small, dated finding is easier to reuse than an unfiltered transcript.
>
> **Limit:** This is sample prose and does not establish a real system's state.

GitHub-specific alert syntax such as `[!NOTE]` is not specially styled. Use a normal blockquote with a bold label for portable callouts.

## Tables

| Article type | Main question | Evidence boundary |
| :--- | :--- | :--- |
| Runbook | How do I repeat this task? | List prerequisites and expected results |
| Investigation | What did we observe? | Separate facts, inferences and gaps |
| Decision | Why did we choose this? | Record alternatives and consequences |

Tables support alignment markers and inline formatting. Prefer short cells; put long explanations in paragraphs.

## Fenced code

Specify the language for highlighting. Commands should use obvious placeholders when they refer to external systems.

```bash
node source/bin/wiki.js search "topic"
example-command --account ACCOUNT_NAME --role ROLE_NAME
```

```yaml
service: SAMPLE_SERVICE
environment: example
review_required: true
```

```json
{
  "environment": "example",
  "checks": [{ "name": "internal-links", "result": "sample-only" }]
}
```

```sql
-- Illustrative query; no live database is implied.
SELECT status, COUNT(*) AS article_count
FROM EXAMPLE_ARTICLES
GROUP BY status;
```

```diff
- status: Planned
+ status: Current
```

For plain text, use a `text` fence. Literal Markdown can be shown inside a Markdown fence:

```markdown
## A useful section

**A finding** with a [descriptive link](https://example.org/).
```

## Links and anchors

- [Jump to the table examples](#Tables) within this article.
- {% post_link "Agent Wiki Metadata and Discovery" %} demonstrates a portable internal article link.
- [An external example](https://example.org/) uses normal Markdown.
- {% site_link artifacts/agent-wiki-markdown-showcase/sample-review.csv "Sample CSV" %} demonstrates a portable download link.

Use exact article titles with `post_link`; the renderer resolves the title and prefixes the configured site root. The custom `site_link` tag does the same for local downloads. Filenames or titles with spaces must be quoted in tags.

```text
{% post_link "Agent Wiki Metadata and Discovery" %}
{% site_link artifacts/agent-wiki-markdown-showcase/sample-review.csv "Sample CSV" %}
```

Do not link articles using filesystem-relative `.md` paths. Preserve published titles when possible because the title supplies the permalink. Use the rendered heading ID for anchors; here, `#Tables` matches the renderer's capitalization.

## Images

This article's front matter sets a small header image and descriptive `image_alt`. An image inside the body can use the built-in image tag, which prefixes the configured site root:

{% img /img/sample-knowledge-flow.svg "Knowledge flow" "Markdown articles pass through validation to a website and agent-readable exports." %}

```text
{% img /img/sample-knowledge-flow.svg "Knowledge flow" "Markdown articles pass through validation to a website and agent-readable exports." %}
```

The illustration is a local SVG maintained alongside the article source. Ordinary Markdown images also work; use a full URL or a correctly prefixed site URL for their path. Keep meaningful alt text and avoid using a remote image as the only copy of an important diagram.

## Footnotes and references

Footnotes keep supporting context close to a claim without interrupting the main explanation.[^evidence]

A reference-style link can name a source once and reuse it: [example source][example-source].

[^evidence]: This is a fictional evidence note. In a real article, identify the source, verification date and scope.

[example-source]: https://example.org/ "Example source only"

## Simple HTML

The renderer permits HTML. Use semantic elements when ordinary Markdown does not express the structure:

<details>
<summary>Expand a short diagnostic excerpt</summary>
<pre><code>sample check: complete
sample source: fictional
no live service was contacted</code></pre>
</details>

You can write <kbd>/</kbd> for a keyboard shortcut, <mark>highlight a phrase</mark>, or include simple notation such as H<sub>2</sub>O and x<sup>2</sup>. Keep active scripts, embedded applications and unreviewed HTML out of shared articles.

---

The horizontal rule above separates topics without adding another heading.

## Downloadable supporting files

All three files below were written specifically as synthetic examples for this gallery. They do not contain collected data. Each lives under the article's artifact folder and has an owning link here.

| File | Purpose |
| --- | --- |
| {% site_link artifacts/agent-wiki-markdown-showcase/sample-review.csv "Sample review CSV" %} | A small table that a reader can download |
| {% site_link artifacts/agent-wiki-markdown-showcase/sample-config.json "Sample configuration JSON" %} | A structured, non-secret configuration example |
| {% site_link artifacts/agent-wiki-markdown-showcase/sample-report.md.txt "Sample Markdown report" %} | Downloadable Markdown stored as `.md.txt`, so it remains text rather than becoming another rendered page |

## Rendering boundaries

| Capability | Included in this template? |
| --- | --- |
| Headings, emphasis, lists, tables, quotes and horizontal rules | Yes |
| Language-highlighted code fences | Yes |
| Footnotes and reference-style links | Yes |
| Local images, SVG illustrations and downloadable files | Yes |
| Simple HTML, details/summary, subscript and superscript | Yes |
| Automatic article outline, metadata and keyword links | Yes |
| Mermaid diagram rendering | No; a Mermaid fence is code text. Export a diagram to an image instead |
| LaTeX/MathJax equation rendering | No; use plain text, HTML notation or an exported figure |
| Markdown task-list checkboxes | No; simple HTML can display a static checklist |
| GitHub alert blocks, tabs, custom admonitions and arbitrary plugins | No special handling by default |

This gallery describes the configured application, not every Markdown extension that exists. Add a renderer extension deliberately, with matching dependency/configuration updates and validation. See {% post_link "Sample Documentation Health Check" %} for the checks to run after changes.
