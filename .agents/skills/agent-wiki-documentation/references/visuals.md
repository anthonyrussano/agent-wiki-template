# Personal generators and publishable artifacts

Choose a tool by the question, not the file extension. Read the selected tool's
current `AGENTS.md`, workflow, and relevant spec guide before execution. Defaults
are sibling checkouts under `~/Projects`; honor explicitly supplied locations.
Missing optional tools do not block a useful prose update. Do not change generator
code or install unrelated integrations as part of documentation work.

## Architecture: diagram-generator

Source: https://github.com/example-org/diagram-generator

Use authored YAML/JSON for an evidence-backed architecture or process diagram,
collectors for scoped infrastructure inputs, `compare` for explicit current/future
designs, and Python only for trusted authored code. Never invent discovered nodes
or edges; label inferred/proposed components. Do not contact live cloud/cluster
sources merely because the tool supports them.

Run from the generator checkout, with inputs and outputs inside its workspace:

```bash
./scripts/build-container.sh
./scripts/run-container.sh spec --spec INPUT_SPEC.yaml --check
./scripts/run-container.sh spec --spec INPUT_SPEC.yaml \
  --output output/ARTICLE_SLUG/architecture --format svg --format png
./scripts/check-container.sh
```

The wrapper mounts the generator repo as `/workspace`; an absolute path in another
repo is not automatically available. Stage sanitized inputs within that mount,
then copy reviewed source and outputs into the owning article's artifact folder,
or use an established project wrapper with its documented mount. Keep output
separate from collector discovery roots. Follow the tool's container-first policy
and document the exact failure if its allowed host fallback is necessary. Do not
copy corporate CA paths or infrastructure examples into personal requirements.

Preserve node/edge counts, scope, evidence date, source spec and blind spots when
relevant. Optional draw.io is editable output; manual edits do not flow back into
the canonical generator input. The wiki's **Building Evidence-Based
Diagrams with Agents** owns the reusable authoring explanation.

## Behavior and model checking: statechart-generator

Source: https://github.com/example-org/statechart-generator

Read `vendor/statechart/SKILL.md` in full before writing TLA+ models. Describe
assumptions, omitted behavior, configured constants, invariants and properties.
Do not weaken a rule to force success. Keep the bounded chart within the tool's
500-state budget. Use its bootstrap/runtime rather than diagram-generator's
Mermaid renderer for model verdict styling.

Run from the statechart checkout, substituting a real module/config/view:

```bash
./scripts/bootstrap.sh
./scripts/check.sh
./scripts/statechart output/ARTICLE_SLUG/Flow.tla \
  --config output/ARTICLE_SLUG/current.cfg \
  --view output/ARTICLE_SLUG/view.mjs --out output/ARTICLE_SLUG/out-current
./scripts/render output/ARTICLE_SLUG/out-current/chart.mmd
# For SVG plus PNG, when Docker/Podman is available:
./scripts/render --png output/ARTICLE_SLUG/out-current/chart.mmd
```

Exit 0 means all checked rules hold **in this model**; exit 1 means a rule breaks;
exit 2 means the tool/model failed. Handle each deliberately: a captured exit-1
counterexample can be a valid result. Do not label it a renderer failure or suppress
it with unconditional success handling. A counterexample is **model only** until
replayed with cited real-system/test evidence; label confirmed paths separately.

Retain the `.tla`, `.cfg`, view `.mjs`, `report.md`, Mermaid source, sanitized TLC
output and reviewed renders needed to reproduce each published variant. Describe
hidden steps and list variant verdicts when comparing proposed fixes.

## Measured data: chart-generator

Source: https://github.com/example-org/chart-generator

This repo was initially reviewed on GitHub, then cloned into
`~/Projects/chart-generator` at `cbd3184` with a clean working tree. Discover the
current checkout locally first. Its default branch was `master`, so do not assume
`main`. If local setup is needed and in scope, clone it into the chosen tools
location and follow its current `AGENTS.md` and `AGENT_WORKFLOW.md`. Do not claim
runtime verification from reading its GitHub documentation.

Run from the chart-generator checkout with sanitized data in its workspace:

```bash
./scripts/build-container.sh
./scripts/run-container.sh recommend --data INPUT_DATA.csv
./scripts/run-container.sh chart --data INPUT_DATA.csv \
  --form bar --x category --y value --unit UNIT \
  --title "Measured values" --name measurements --out-dir output/ARTICLE_SLUG --json
./scripts/check-container.sh
```

`category`, `value`, and `UNIT` are placeholders for actual columns/units. For a
reviewable multi-chart spec, use `spec SPEC.yaml --validate-only` and then
`spec SPEC.yaml --out-dir output/ARTICLE_SLUG --json`. Add `--html` or `--png` only
when useful and supported. Follow the container/fallback rules in that checkout.

Preserve input provenance, observation period, units, aggregation/filtering and
missingness. Never invent observations or silently turn missing values into zero.
Keep the resolved `.chart.json`, default Markdown table view, blind spots report,
source data/spec (when publishable), and SVG together. Two scales need separate
charts; do not request a dual axis. Session `record` storage is working evidence,
not a second authoritative wiki or permission to retain sensitive data.

## Publish sources and renders safely

Prefer the owning project's regeneration script over recreating its pipeline.
For Research's current atlas use `scripts/render-research-atlas` from
`~/Projects/agent-wiki`. Its `scripts/render-research-documentation-diagrams`
owns the separately migrated historical gallery. Do not mix those outputs
or treat the atlas wrapper as a general-purpose generator for unrelated articles.

Place retained artifacts under the canonical wiki checkout:
`source/content/artifacts/ARTICLE_SLUG/`. Link them from the owning article with
`site_link`, and embed a reviewed SVG/PNG with the wiki's image tag. Confirm the
rendered HTML, downloadable artifacts and Markdown exports resolve correctly.

Hexo processes Markdown files as content. Publish a downloadable report or model
as `.md.txt`, `.mmd.txt`, `.yaml.txt`, `.tla.txt`, `.cfg.txt`, or `.mjs.txt` when needed
to copy it verbatim and keep it outside the page/template renderer. If regeneration
uses an unsuffixed source, retain it deliberately with a documented relation to
its download copy. Do not maintain unexplained competing inputs.

The default wiki does not render Mermaid fences; publish the tool's rendered
images alongside reviewable Mermaid text. Preserve statechart styling through
its Pele renderer. Inspect the actual images for legibility, collisions, clipping,
edge meaning and chart geometry. If visual inspection is unavailable, say so.
A screenshot can supplement evidence using available browser tools; it does not
require any corporate automation repo. Review images and hidden metadata/data
before retaining them. Generated HTML is optional supporting output, never an
article-source replacement; check assets, links and any intended interactivity.
