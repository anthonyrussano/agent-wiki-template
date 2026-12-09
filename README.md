# Agent Wiki

A wiki starter for teams that want durable knowledge shared by people and agents. Write Markdown in nested folders, review it in Git, and publish a searchable static site. No database, model API key, or agent platform is required.

This template contains **seven small demonstration articles** and fictional supporting files. It contains none of the original team's articles, reports, redirects, generated pages, or Git history.

## Start locally with Docker Compose

Docker Engine/Desktop with Compose is all you need on the hosting machine. Build from a full Git clone so article dates and revision counts include the complete history.

```bash
git clone git@github.com:anthonyrussano/agent-wiki-template.git my-agent-wiki
cd my-agent-wiki
docker compose up -d --build
docker compose ps
```

Open `http://localhost:8080/`, then read **Agent Wiki Start Here** and **Agent Wiki Markdown Showcase**. The default port binding is loopback. Follow [private-LAN hosting](#hosting-on-a-private-lan) to make the site reachable from other machines.

The image builds Markdown using Node.js, then serves only the generated site with Nginx. It runs as an unprivileged user; Compose gives it a read-only filesystem and temporary scratch space. Node.js, npm dependencies, application source and Git history are absent from the final runtime. No database, API key or GitHub Pages setup is needed. Initial builds need access to the base-image and npm registries; serving an already-built image does not.

## Make it your team's wiki

Create your own repository from this source or fork it, then clone that repository. Install Node.js **24** (recorded in `source/.nvmrc`) for local authoring tools, or edit the two YAML configuration files directly if you only want to build with Docker.

```bash
node source/bin/setup.js \
  --repository https://github.com/TEAM/REPOSITORY \
  --site-url http://wiki.internal:8080 \
  --title "Team Knowledge Base" \
  --author "Your Department" \
  --description "Verified procedures, decisions and project context." \
  --timezone UTC
```

Replace `TEAM`, `REPOSITORY` and `wiki.internal` with your actual repository and LAN hostname/IP. This edits local YAML and clears Hexo's generated render cache so links pick up the new URL/root. Add `--dry-run` to check the derived root without writing files. Use `--branch BRANCH_NAME` if your source branch differs from `main`, and update the CI branch filter accordingly.

`source/_config.yml` contains the site identity, `url` and `root`. `source/content/_data/resources.yml` contains the source repository and branch. The default site address is `http://localhost:8080` with `root: /`; the repository default is `example-org/agent-wiki`. Configure your actual reader-facing address before a shared deployment so canonical links and agent exports name the correct host.

## What is included

- A modernized responsive wiki theme with a light/dark theme toggle, self-contained CSS-variable design system, two-column article shell with sticky TOC scrollspy, heading anchors, copy-code toolbars, **Copy Markdown**, and a **For Agents** export popover.
- Modal search (`⌘K` or `/`) with exclusive single-select quick-filter chips, an explicit **Clear** button, and syntax support for `"exact phrases"`, `-exclude`, `tag:Documentation`, `in:"Active Projects"`, and `title:overview`.
- Created/updated dates, revision counts, last commit, change feed, freshness badges, and stale-content notices derived from Git history. Full history is needed for accurate metadata; an uncommitted starter has no revision history yet.
- Related articles, backlinks, project overviews, a sortable **All articles** table, high-contrast category/tag timelines, and GitHub **New**, **Edit**, **History**, and **Source** actions.
- Agent-readable indexes (`llms.txt`, `llms-full.txt`, `api/articles.json`, `api/changes.json`, `search.json`, and per-article `index.md` served as `text/markdown` with Nginx gzip compression).
- A local and remote CLI (`source/bin/wiki.js`) to search, load project context, list `tags` and `stats`, scaffold articles, lint content, check corpus `health`, and archive cited research sources with `ingest` into `source/data/ingest-log.md`.
- **Agent Learning Loop (`learning/`)**: an optional private LAN/VPN SQLite experience registry, embedded web analytics dashboard, configurable human review (`trusted-lan`, `passphrase`, or `disabled`), privacy-safe local Codex rollout telemetry (`inspect-codex`, `draft-episode`), holdout evaluation/comparison harness, and an offline demo preview (`agent-learning ui --seed-demo`).
- **Canonical Agent Skills (`.agents/skills/`, symlinked in `.claude/skills/`)**: reusable skill bundles for `agent-wiki-documentation`, `agent-wiki-research`, `agent-learning`, and `agent-wiki-triage`, validated by `scripts/validate-skills.py` and `tests/skills/`.
- Scoped source, skill, learning, and container validation in GitHub Actions (`scripts/ci-change-scope.py`); hosting stays on your own machine or LAN.

**Keywords are article `tags`.** The site-wide `keywords` list in `source/_config.yml` is separate from article tagging. There is no additional article `keywords` field. Keyword definitions live in `source/content/_data/description.yml`.

## Explore the examples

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

Folders become nested categories. Article URLs come from titles, so use specific titles even when articles are in different folders. Project material stays in **Active Projects/PROJECT NAME**; reusable guides go in subject folders. These example categories are replaceable, not a required department structure.

The showcase includes tables, headings, nested lists, quotes, fenced code, links, footnotes, images, downloadable artifacts and simple HTML. It documents the configured renderer's boundaries: Mermaid, rendered mathematics and Markdown task-list checkboxes are not enabled by default.

## Customize and add your own knowledge

| File or directory | Purpose |
| --- | --- |
| `source/_config.yml` | Site name, description, site-wide keywords, author, timezone, URL and root |
| `source/content/_data/resources.yml` | Repository URL, branch, favicon, and article editor/template paths |
| `source/content/_data/description.yml` | Descriptions on keyword pages; keys must match tag spelling |
| `source/content/_posts/` | Your Markdown articles and category folders |
| `source/content/_posts/template` | Template used by CLI scaffolding and the web **New** action |
| `source/content/artifacts/ARTICLE_SLUG/` | Small safe downloads linked from their owning article |
| `source/content/img/` | Shared images and favicon |
| `source/themes/wiki/_config.yml` | Freshness thresholds, history actions and theme settings |
| `AGENTS.md`, `CONTRIBUTING.md` | Contribution standards for your team and its agents |
| `.github/workflows/` | Validation checks only; adjust branch/runners for your Git host |

Search before writing, and load the owning project's context:

```bash
node source/bin/wiki.js search "topic exact error"
node source/bin/wiki.js projects
node source/bin/wiki.js tags
node source/bin/wiki.js stats
node source/bin/wiki.js context "Example Knowledge Base"
node source/bin/wiki.js recent --days 14
node source/bin/wiki.js health
node source/bin/wiki.js new --title "Your Project Access Review" \
  --project "Your Project" --tags "Documentation" \
  --description "Scope, findings and follow-up for the access review."
```

Reading commands support `--json`. See [CONTRIBUTING.md](CONTRIBUTING.md) for writing standards and [AGENTS.md](AGENTS.md) for repository instructions.

Use portable links in articles:

```markdown
{% post_link "Exact Article Title" %}
{% site_link artifacts/ARTICLE_SLUG/report.csv "Download report" %}
```

For images, `image: img/your-image.svg` in front matter and `{% img /img/your-image.svg "Title" "Descriptive alt text" %}` in the body follow the site root. Avoid hardcoded hostnames or deployment prefixes in article links. Downloadable Markdown should end in `.md.txt` so Hexo copies it as text.

To start with no samples, remove the **seven sample `.md` files**, their now-empty folders, `source/content/artifacts/agent-wiki-markdown-showcase/`, and `source/content/img/sample-knowledge-flow.svg`. Keep the extensionless `_posts/template` and the favicon. Add your first real article, update the keyword descriptions, then lint, build and verify. Keep a project overview linked to its supporting articles as your collection grows.


## Agent Learning Loop and Dashboard (optional)

`learning/` provides a self-hosted private experience service, analytics dashboard, and local Codex session telemetry CLI. Private session records stay in SQLite outside Git and static wiki exports.

Try the web dashboard locally with synthetic demo data (loopback only, no server setup required):

```bash
PYTHONPATH=learning python3 -m agent_learning ui --seed-demo --port 8787
```

Inspect local Codex CLI rollout files without uploading raw prompts or tool outputs:

```bash
PYTHONPATH=learning python3 -m agent_learning inspect-codex --format table --days 30
PYTHONPATH=learning python3 -m agent_learning draft-episode   --codex-log ~/.codex/sessions/PATH/rollout.jsonl   --workflow implementation   --summary "Sanitized task summary" > /tmp/episode.json
```

Key capabilities under `learning/`:

- **Analytics web dashboard (`GET /`, `/v1/dashboard`, `/v1/records`, `/v1/audit`)**: visualizes the four verification axes (agent-reported, automated, human, runtime), token/cache/cost efficiency, Wiki/Learning retrieval impact, model and project rollups, and the append-only audit trail.
- **Configurable web human review (`POST /v1/reviews`)**: supports `LEARNING_WEB_REVIEW_MODE=trusted-lan` (direct Approve/Reject on a single-operator LAN/VPN), `passphrase` (default, backed by `set-reviewer-passphrase`), or `disabled` (SSH `offline-review` only). Ordinary agent ingest endpoints (`POST /v1/episodes`, `POST /v1/feedback`) cannot self-approve human outcomes.
- **Wiki navigation link**: set `learning_url` in `source/themes/wiki/_config.yml` (for example `https://learning.internal/`) to display a **Learning** link in the wiki top navbar and footer.
- **Container & deploy templates**: `learning/Dockerfile`, `learning/deploy/compose.yml` (token auth), `learning/deploy/compose.trusted-lan.yml` (Caddy Unix-socket trusted-LAN mode), `learning/deploy/release.py`, and `learning/deploy/backup.sh`.

## Canonical Agent Skills

Reusable skill bundles live in `.agents/skills/` with `.claude/skills/` symlinks:

- `agent-wiki-documentation`: capture durable, evidence-backed documentation and validate changes.
- `agent-wiki-research`: primary-source deep dives with archived source artifacts and `source/data/ingest-log.md` coverage.
- `agent-learning`: global task-start retrieval and sanitized personal session capture.
- `agent-wiki-triage`: corpus gap review and dated briefing generation.

Validate skill bundles and CI routing locally:

```bash
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests/skills -v
```

## Reading with an agent

With a checkout, start with `AGENTS.md`, then search and run `context`. Without a checkout, a build publishes these resources under your site root:

| Path | Contents |
| --- | --- |
| `llms.txt` | Article index grouped by folder, with summaries, statuses and dates |
| `llms-full.txt` | Every article's Markdown and metadata |
| `ARTICLE_URL/index.md` | One article as Markdown with metadata |
| `api/articles.json` | Article metadata, headings, links, backlinks and related articles |
| `api/changes.json` | Recent commits touching articles |
| `changes.xml` | Atom feed of article changes |
| `search.json` | Browser search index |

This is a static knowledge base. Connecting an agent or search service is optional. These exports follow the site's hosting visibility; the template does not add per-article access control. Publish only material appropriate for everyone who can read the site. Never commit credentials, private personal data or confidential raw exports.

## Hosting on a private LAN

**Docker Compose is the recommended option** for a dedicated wiki host: it provides repeatable builds, restart behavior and a small static-server runtime. A private source repository does not add authentication to the website. The included Nginx server serves HTML, downloads and agent exports to anyone who can reach its port. Use the intended LAN/VPN boundary, or your organization's authenticated HTTPS reverse proxy when the content needs user-level access control.

### Docker Compose

Copy the example environment settings and edit `.env`:

```bash
cp .env.example .env
```

Set `WIKI_BIND_ADDRESS` to the hosting machine's actual private LAN IP and `WIKI_PORT` to the desired published port. For example, the file's shape is:

```dotenv
WIKI_BIND_ADDRESS=LAN_IP
WIKI_PORT=8080
```

Replace `LAN_IP`; it is a placeholder. `127.0.0.1` keeps the service on the host only. `0.0.0.0` listens on all host IPv4 interfaces, so use it only when that matches your network policy. The hostname/IP in `source/_config.yml` should be the address readers use, not `localhost`. Binding and canonical URL are separate settings.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 wiki
```

Allow the chosen port through the host firewall for the intended client network. Open `http://HOST_LAN_NAME:8080/` from a second machine to confirm reachability. Container health alone does not establish LAN access. Stop the service with `docker compose down`.

After reviewed content changes reach the hosting checkout:

```bash
git pull --ff-only
docker compose up -d --build
```

The site is an immutable build: editing Markdown or pushing a Git commit does not update a running container automatically. Rebuild and recreate it, then verify the changed article and downloads. No persistent data volume is required; the repository is the source of truth. Keep image transfers and registries within the intended audience because the image includes the full published collection.

To transfer an image to a host that cannot build or reach registries:

```bash
# On the build machine, after configuring the destination site's URL:
docker compose build
docker save -o agent-wiki.tar agent-wiki:local
# Copy the archive and compose.yml to the destination using your approved method.
# On the destination:
docker load -i agent-wiki.tar
docker compose up -d --no-build --pull never
```

### Corporate build certificates

If the build reports a certificate-trust failure while downloading Alpine or npm packages, supply your organization's PEM root certificate or trusted CA bundle from the host. Do not disable TLS verification or commit the certificate into the repository.

```bash
# Set an actual absolute file path; this example variable is local to the shell.
export WIKI_BUILD_CA_FILE=/absolute/path/to/company-root-ca.pem
docker compose -f compose.yml -f compose.build-ca.yml build
docker compose up -d --no-build
```

The optional override sends the file through a BuildKit secret mount and adds its trust to the build stage only. The final image excludes that bundle. Standard builds omit the override. Plain Docker accepts the same input with `docker build --secret id=build_ca,src=/absolute/path/to/company-root-ca.pem -t agent-wiki:local .`. The CA file path may also be set in ignored `.env` for Compose.

### Plain Docker

Compose is optional. These commands use the same image and runtime configuration:

```bash
docker build -t agent-wiki:local .
docker run -d --name agent-wiki --restart unless-stopped \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 127.0.0.1:8080:8080 agent-wiki:local
```

For LAN access, replace the published `127.0.0.1` with the host's LAN IP and configure the site URL before building. Inspect health with `docker inspect --format '{{.State.Health.Status}}' agent-wiki`. When updating a plain-Docker deployment, build the new image, stop/remove that deployment's old container, and recreate it with the same options. Compose handles that replacement automatically.

### Reverse proxies and URL prefixes

For HTTPS through an existing reverse proxy, set the site URL to its external LAN address, such as `https://wiki.internal`. Keep the wiki port on loopback when the proxy shares the same host. If the proxy runs elsewhere, bind an appropriate reachable interface instead.

To mount the wiki below a prefix, set `--site-url https://portal.internal/wiki` with the setup command. It derives `root: /wiki/`. The Docker build places files beneath that prefix, and its health check follows it. Configure the reverse proxy to forward the full `/wiki/...` path without stripping the prefix. Rebuild after changing the URL/root.

### Existing static web server

If your team already operates Nginx, Apache, Caddy or another static server, use it instead of adding a dedicated container. Build locally with the authoring commands below, then deploy the contents of `docs/` into that server's document root using your normal release process. Ensure removed articles are also removed from the deployed output. For a prefixed site, mount `docs/` at that prefix; the container's automatic prefix packaging applies only to its own image.

GitHub stores and reviews source; it is not the hosting provider for this starter. The repository has no Pages deployment or image-publishing workflow. The **Validate Wiki** workflow tests, lints, builds, verifies the generated site, and smoke-tests the container on source pushes and pull requests. A passing CI run is separate from a LAN deployment.

## Local authoring and validation

Node.js 24 and npm are needed outside Docker for the CLI and live editing preview. With nvm: `cd source && nvm install && nvm use`, then return to the repository root.

```bash
npm --prefix source ci
npm --prefix source test
node source/bin/wiki.js lint --all --strict
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests/skills -v
npm --prefix source run clean
npm --prefix source run build
npm --prefix source run verify
npm --prefix source run server
```

Open `http://localhost:4000/` for the default root, or append your configured prefix. If you edit URL/root in YAML directly, run `npm --prefix source run clean` before linting or rebuilding so Hexo discards cached link destinations. The Hexo server is a local editing preview; use the static container or your existing web server for shared hosting.

Validate the container separately when its files change:

```bash
docker compose config --quiet
docker compose build
bash scripts/check-container.sh
```

The smoke check uses an ephemeral loopback port, checks HTML/search/agent endpoints and 404 handling, confirms the runtime excludes build tools, then stops its test container. `docs/` is ignored output; never edit or commit it.

Docker's multi-stage build separates the generated site from its build tools. A temporary read-only context mount supplies Git objects, refs and the index for article history; local Git configuration/hooks and `.env` are excluded. Build private content only on trusted builders. Builds from source archives or detached worktree directories without a usable `.git` directory fall back to file times rather than full revision history. See [Docker multi-stage builds](https://docs.docker.com/build/building/multi-stage/), [build contexts](https://docs.docker.com/build/concepts/context/) and the [Compose service reference](https://docs.docker.com/reference/compose-file/services/) for the underlying mechanisms.

## Application layout

`source/` is the Hexo application; `source/content/` is its configured `source_dir`. The nested layout separates the application from root documentation. `source/lib/` builds the catalog, reads Git history, implements the CLI and lint rules, and generates machine-readable outputs. `source/scripts/wiki.js` registers those features and the portable `site_link` tag. `source/themes/wiki/` contains the theme.

Dependency versions are locked in `source/package-lock.json`; use `npm ci`. Lint catches duplicate article URLs, missing titles, broken internal links and likely credential formats; it is an aid to review, not an exhaustive secret scanner. The build verifier checks the HTML, search/agent exports and local links/assets. Run `git diff --check` and inspect `git status` before committing only intentional source changes.

Dependency baseline checked on 2026-10-23: `npm audit` reports nine inherited advisories (three moderate, six high). Dependency versions were preserved during template extraction; updating that baseline is separate follow-up work.
