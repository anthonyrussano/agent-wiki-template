# Agent Wiki

A local-first starter for a durable, Git-backed knowledge base shared by humans and AI coding agents (Codex CLI, Claude Code, and similar tools). Write Markdown in nested folders, search and lint from a local CLI, explore session telemetry and human reviews in an embedded web dashboard, and wire reusable agent skills directly into your workflow.

No external database, cloud hosting, or model API key is required. This template includes **seven fictional starter articles**, the modernized static wiki UI, the **Agent Learning Loop** analytics dashboard and local Codex telemetry CLI, and four canonical **Agent Skills**.

---

## Quick Start (Local Setup)

### 1. Clone the repository

Click **Use this template** on GitHub (or clone directly to try it locally):

```bash
git clone https://github.com/anthonyrussano/agent-wiki-template.git my-agent-wiki
cd my-agent-wiki
```

> **Note:** Use a full Git clone (`fetch-depth: 0`) so article created/updated dates, revision counts, and the home change feed populate from Git history.

### 2. Run the Wiki locally

Choose either Docker Compose (no Node.js install needed) or the Node.js live authoring server.

#### Option A: Docker Compose (static production preview)

```bash
docker compose up -d --build
docker compose ps
```

Open `http://localhost:8080/` and read **Agent Wiki Start Here** and **Agent Wiki Markdown Showcase**. The default binding is loopback (`127.0.0.1:8080`). Stop it with `docker compose down`.

#### Option B: Node.js 24 (live authoring server + CLI)

Install Node.js **24** (recorded in `source/.nvmrc`), install locked dependencies, and start the preview server:

```bash
npm --prefix source ci
npm --prefix source run server
```

Open `http://localhost:4000/` for live preview while editing Markdown under `source/content/_posts/`.

### 3. Customize the Wiki for your repo

Point the site metadata and GitHub edit links at your own repository:

```bash
node source/bin/setup.js \
  --repository https://github.com/YOUR_USER/YOUR_WIKI_REPO \
  --site-url http://localhost:8080 \
  --title "My Agent Wiki" \
  --author "Your Name or Team" \
  --description "Verified procedures, research notes, and project context." \
  --timezone America/Los_Angeles
```

Add `--dry-run` first to preview changes without writing files. This updates `source/_config.yml` and `source/content/_data/resources.yml` and clears Hexo's cache so links use your updated URL.

To clear the seven fictional starter articles later, delete the `.md` files under `source/content/_posts/` (keep the extensionless `source/content/_posts/template`), remove `source/content/artifacts/agent-wiki-markdown-showcase/` and `source/content/img/sample-knowledge-flow.svg`, add your first article, then lint and rebuild.

### 4. Run the Agent Learning Dashboard locally (optional)

`learning/` adds a local SQLite experience store, an embedded web analytics dashboard (4-axis verification matrix, token/cache/cost efficiency, Wiki/Learning retrieval impact, audit trail, and one-click Approve/Reject human review), and a privacy-safe local Codex CLI rollout inspector.

Create a Python 3.10+ virtual environment and install `learning/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r learning/requirements.lock
pip install --no-deps -e ./learning
```

#### Launch with synthetic demo data (instant tour)

```bash
agent-learning ui --seed-demo --port 8787
```

Open `http://127.0.0.1:8787/`. Local preview runs on loopback only with passwordless Approve/Reject review active so you can test the full workflow immediately.

#### Persist a local SQLite database and import your local Codex sessions

```bash
mkdir -p ~/.local/share/agent-learning
agent-learning --db ~/.local/share/agent-learning/learning.db \
  ui --import-codex-home ~/.codex --port 8787
```

You can also inspect local `~/.codex/sessions/**/*.jsonl` files from the terminal or draft a sanitized episode JSON without uploading raw prompts, reasoning text, or tool outputs:

```bash
agent-learning inspect-codex --format table --days 30
agent-learning draft-episode \
  --codex-log ~/.codex/sessions/PATH/rollout.jsonl \
  --workflow implementation \
  --summary "Sanitized summary of the task and verified outcome" > /tmp/episode.json
agent-learning --db ~/.local/share/agent-learning/learning.db offline-ingest episode /tmp/episode.json
```

To add a **Learning** link to the wiki navbar and footer, set `learning_url` in `source/themes/wiki/_config.yml`:

```yaml
learning_url: http://127.0.0.1:8787/
```

### 5. Connect the included Agent Skills (Codex CLI & Claude Code)

Canonical skills live in `.agents/skills/` (with `.claude/skills/` symlinks inside the repo):

- **`agent-wiki-documentation`**: capture durable, evidence-backed documentation from coding and troubleshooting sessions.
- **`agent-wiki-research`**: run primary-source deep dives, archive cited URLs under `source/content/artifacts/ARTICLE_SLUG/`, and record them in `source/data/ingest-log.md`.
- **`agent-learning`**: retrieve relevant wiki knowledge and prior experience at task start and capture sanitized session outcomes.
- **`agent-wiki-triage`**: scan the corpus for gaps, staleness, and recent changes to generate briefings.

To make these skills available globally across all your projects on your local machine, symlink them into your user skill directories (replace `/path/to/my-agent-wiki` with your clone path):

```bash
WIKI_DIR="/path/to/my-agent-wiki"
mkdir -p ~/.agents/skills ~/.claude/skills
for skill in agent-wiki-documentation agent-wiki-research agent-learning agent-wiki-triage; do
  ln -sfn "$WIKI_DIR/.agents/skills/$skill" "$HOME/.agents/skills/$skill"
  ln -sfn "$WIKI_DIR/.agents/skills/$skill" "$HOME/.claude/skills/$skill"
done
```

Update the repository/checkout references inside `.agents/skills/` if you store your wiki outside `~/Projects/agent-wiki`. Start a fresh Codex CLI or Claude Code session to pick up newly linked skills.

---

## What is included

- **Modernized Wiki UI**: light/dark theme toggle, self-contained CSS-variable design system, two-column article shell with sticky TOC scrollspy, heading anchors, copy-code toolbars, **Copy Markdown**, and a **For Agents** export popover.
- **Interactive Search Modal (`⌘K` or `/`)**: exclusive single-select category/tag filter chips, an explicit **Clear** button, and ranked search supporting `"exact phrases"`, `-exclude`, `tag:Documentation`, `in:"Active Projects"`, and `title:overview`.
- **Git-Derived Metadata**: created/updated dates, revision counts, last commit link, home change feed, freshness badges, and stale-content notices.
- **Agent-Readable Static Exports**: every build publishes machine-readable indexes alongside the HTML site (and Nginx serves `.md` exports as `text/markdown; charset=utf-8` with gzip compression).
- **Wiki CLI (`source/bin/wiki.js`)**: search, load project context, list tags/stats, scaffold articles, lint strictly, check corpus health, and archive research sources into `source/data/ingest-log.md`.
- **Agent Learning Loop (`learning/`)**: SQLite experience store, embedded web dashboard, local Codex telemetry extractor, and holdout evaluation/comparison CLI.
- **Scoped CI Validation (`.github/workflows/validate.yml`)**: routes site, skill, and learning test jobs independently via `scripts/ci-change-scope.py`.

---

## Daily Authoring Workflow

Search before writing, load project context, scaffold new articles with the CLI, and validate before committing:

```bash
node source/bin/wiki.js search "topic exact error"
node source/bin/wiki.js projects
node source/bin/wiki.js tags
node source/bin/wiki.js stats
node source/bin/wiki.js context "Example Knowledge Base"
node source/bin/wiki.js recent --days 14
node source/bin/wiki.js health
node source/bin/wiki.js new \
  --title "Your Project Access Review" \
  --project "Your Project" \
  --tags "Documentation" \
  --description "Scope, findings, and follow-up for the access review."
```

All reading commands support `--json`. Use portable Hexo links inside articles so links survive repository renames:

```markdown
{% post_link "Exact Article Title" %}
{% site_link artifacts/ARTICLE_SLUG/report.csv "Download report" %}
{% img /img/your-image.svg '"Title" "Descriptive alt text"' %}
```

For research articles, save downloaded Markdown/HTML source snapshots as `.md.txt` / `.html.txt` under `source/content/artifacts/ARTICLE_SLUG/` and record them with:

```bash
node source/bin/wiki.js ingest --url "https://example.org/source" --artifact "artifacts/ARTICLE_SLUG/source.html.txt"
```

### Folder layout

```text
source/content/_posts/
├── Getting Started/
│   └── agent-wiki-start-here.md
├── Reference/
│   └── Authoring/
│       ├── agent-wiki-metadata-and-discovery.md
│       └── agent-wiki-markdown-showcase.md
├── Operations/
│   └── Runbooks/
│       └── sample-documentation-health-check.md
├── Active Projects/
│   └── Example Knowledge Base/
│       ├── example-knowledge-base-overview.md
│       ├── Decisions/
│       │   └── example-knowledge-base-folder-decision.md
│       └── Meeting Notes/
│           └── 2026-10-01-example-knowledge-base-meeting-notes.md
└── template
```

Folders become nested categories. Article URLs come from titles (`:post_title/`), so use specific titles across folders. See [CONTRIBUTING.md](CONTRIBUTING.md) for writing standards and [AGENTS.md](AGENTS.md) for repository rules.

---

## Reading with an Agent

With a local checkout, start with `AGENTS.md` and `node source/bin/wiki.js`. Against a running local site (`http://localhost:8080/`), agents can also read these generated static endpoints directly:

| Path | Contents |
| --- | --- |
| `llms.txt` | Article index grouped by folder, with summaries, statuses, and dates |
| `llms-full.txt` | Every article's Markdown and metadata |
| `ARTICLE_URL/index.md` | One article as Markdown with metadata |
| `api/articles.json` | Article metadata, headings, links, backlinks, and related articles |
| `api/changes.json` | Recent commits touching articles |
| `changes.xml` | Atom feed of article changes |
| `search.json` | Browser and CLI search index |

---

## Local Validation and Tests

Run all checks locally before committing (`docs/` is ignored build output; never edit or commit it):

```bash
# Wiki unit tests, strict lint, clean build, and link/export verification
npm --prefix source test
node source/bin/wiki.js lint --all --strict
npm --prefix source run clean
npm --prefix source run build
npm --prefix source run verify

# Skill bundle and CI routing checks
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests/skills -v

# Agent Learning unit tests (with learning venv activated)
python3 -m unittest discover -s learning/tests -v

# Docker static server smoke check
docker compose config --quiet
docker compose build
bash scripts/check-container.sh
```

> **Privacy note:** Never commit credentials, private keys, cookies, personal data, or raw session transcripts to Git. Keep SQLite learning databases outside the repository.
