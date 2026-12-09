# Agent Wiki skills: setup and validation

Canonical source is `.agents/skills/` in `example-org/agent-wiki`.
The cross-project bundles are `agent-wiki-documentation`, `agent-wiki-research`
and `agent-learning`; `agent-wiki-triage` is a repo-level skill for full-corpus
focus reviews and dated triage and digest reports under `Briefings/`.
Scheduled Wiki Keeper runs may auto-merge their own focused pull request after exact-head CI passes. Explicit `no-merge`, `local-only`, and `draft-only` overrides still stop earlier.
Codex uses `$agent-wiki-documentation` / `$agent-wiki-research` / `$agent-wiki-triage`; Claude Code uses
`/agent-wiki-documentation` / `/agent-wiki-research` / `/agent-wiki-triage`.

## Discovery and shared installation

Verified against [official Codex skills documentation](https://learn.chatgpt.com/docs/build-skills)
and [official Claude Code skills documentation](https://code.claude.com/docs/en/skills).
Codex supports repository `.agents/skills/` and user `~/.agents/skills/`, including
symlinked skill directories. Claude Code supports repository `.claude/skills/`
and user `~/.claude/skills/`, including links to the same complete bundle.
The checked-in relative Claude links preserve one canonical source per skill.

For use from other repositories, inspect existing user installations before
changing them. Compare any real directory or customized copy; do not overwrite
it. Back up the inspected legacy link metadata outside discovery directories.
Remove an old registration only after its replacement is verified. Do not keep
compatibility aliases for the retired names. On each machine with an accessible
canonical clone, create user links (only where no conflicting entry exists):

```bash
for skill in agent-wiki-documentation agent-wiki-research agent-learning; do
  ln -s "$HOME/Projects/agent-wiki/.agents/skills/$skill" "$HOME/.agents/skills/$skill"
  ln -s "$HOME/Projects/agent-wiki/.agents/skills/$skill" "$HOME/.claude/skills/$skill"
done
```

The skill bundles and all references must resolve and be readable. Start fresh
sessions and check discovery/invocation from a different project such as
`~/Projects/diagram-generator`. A prior open session may still have cached old
skill metadata. Same-target repo/user entries can be deduplicated by tools;
check that no different physical bundle or stale old-name entry remains.

These instructions also apply to other machines. Local installation does not
update remote machines, cloud accounts, Cowork or inaccessible environments.
Verify their discovery independently; do not claim a rollout that was not run.

## Fast checks

```bash
python3 -m pip install PyYAML==6.0.2
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests/skills -v
```

The bundle validator checks front matter, metadata, references, relative Claude
links, required license, dependency and retired registrations. Mutation tests
exercise rejection of broken bundles, bad symlinks, missing dependencies and
synthetic credential material. CI routing tests ensure skill-only changes do not
require the website container. These are contract checks, not proof of model
reasoning. [Behavioral scenarios](scenarios.md) cover reconciliation, cross-project
use, sensitive evidence and authorization for independent agent evaluation.

Use the official Skill Creator `quick_validate.py` on each bundle when available.
It supplements the repo-owned checks; CI has no dependency on a personal install.
Site changes still run normal lint/tests/build/link checks. Deployment is verified
separately on the existing LAN site; tests never authorize publishing or host work.

## Personal learning workflow installation

The private HTTPS bootstrap installs all three canonical bundles and distinct
task-start/session-end integrations without agent secrets or project enrollment.
The owning Agent Learning article provides commands, network boundaries,
restricted-data rules and current evidence. The source installer remains available.
Both installers preserve user instructions and refuse real-directory conflicts.
Invoking the existing wiki skills authorizes supported sanitized personal capture,
not restricted-data ingestion, human approval or export. Fresh sessions may be
needed for skill discovery; root allowlists are not part of the personal workflow.
