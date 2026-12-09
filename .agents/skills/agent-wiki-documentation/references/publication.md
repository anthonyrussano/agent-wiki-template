# Validation, authorization and publication

This procedure belongs to `agent-wiki-documentation`. The research skill uses
it rather than maintaining another contribution or delivery workflow.

## Validate the canonical repository

Use Node from `source/.nvmrc` and the lockfile. For site-source changes, run from
the Agent Wiki checkout:

```bash
node source/bin/wiki.js lint --all --strict
npm --prefix source test
npm --prefix source run clean
npm --prefix source run build
npm --prefix source run verify
git diff --check
git status --short --branch
```

Inspect changed rendered articles, Markdown exports, navigation, catalog/search
entries and asset links. Visually review new or changed images. Review prose
against the writing guide and the entire diff for unsupported claims or secrets.
Use additional applicable checks from the repository. Skill-only changes use
`python3 -m unittest discover -s tests/skills -v` and the bundle validator;
root-guidance-only changes need consistency/link review and `git diff --check`.
The repository workflow routes skill and website checks separately.

Never edit or stage generated `docs/`. Do not change theme, dependencies,
configuration, workflow or generators for a content-only request. Report exact
lint errors, warnings, failed checks and unavailable verification.

## Match actions to authorization

- Capturing, researching, drafting or invoking a skill alone grants no authority
  for external mutations. Complete local authorized work and report that state.
- A request to publish can authorize its specified source workflow. Determine
  whether commits, pushes, opening a PR and merging are covered by the actual
  instruction and existing session authorization. Do not infer broader scope.
- Respect explicit local-only, draft-only, no-merge or review boundaries.
- Host administration, infrastructure changes and messages to others require
  their own authorization. Publishing source does not imply those permissions.

If a requested publication step remains genuinely unclear, prepare and validate
the concrete result before asking about that step. Explain the unresolved scope
and this reference's boundary. Do not repeatedly ask for authority already given.

## Authorized source delivery

Use a focused branch or clean isolated worktree of the canonical repository.
Preserve unrelated changes; stage only intentional source files. Commit and push
the branch, open a focused PR, and inspect the required checks for its exact head.
Do not push directly to `main`. If the head changes, rerun affected checks.
Missing, skipped, failing or obsolete checks are not passes. Merge only when
checks pass and the user's authorization includes merging. An open PR can be the
correct final state for a no-merge request.

## Wiki Keeper scheduled triage

The repository owner may allow Wiki Keeper to auto-merge its own `agent-wiki-triage` pull
requests. That permission is the scheduled default for the daily digest and for
an unattended weekly triage. It does not authorize other skills, other
repositories, or hosting changes.

Guardrails for that merge:

1. Use a focused branch and open a focused pull request. Never push directly
   to `main`.
2. Pass local validation for the files the run changed before pushing.
3. Merge only after every required CI check has passed on the exact pull
   request head SHA. A missing, skipped, failing, or stale check is not a pass.
   If the head changes, check the new SHA before merging.
4. Report what merged: article title, pull request link, merged revision, and
   the live URL once reader-visible delivery is observed. If the live page is
   still an older revision, report the merged SHA and the served state.

Explicit overrides still stop the loop. `no-merge` opens the pull request and
stops. `local-only` stops before any commit. `draft-only` stops before opening
a pull request. An interactive session that is not this scheduled triage still
merges only when that session's instruction includes the merge.

## Reader-visible delivery

`https://wiki.internal/` serves the existing LAN/VPN deployment. Source CI is
separate from deployment. Follow the owning deployment article and
`deploy/README.md`; observe the already-configured updater after an authorized
merge. Do not reconfigure hosting or manually restart/administer services.

Observe within the documented build window, normally up to five minutes.
Verify the changed page, its Markdown export, catalog/search entry, overview and
new/changed assets from the intended reader network. HTTP 200 can be stale; use
expected text and article commit metadata. Unchanged articles need not have the
site's newest commit. If unavailable or stale, report the merged/source revision,
observed served state and remaining operator step. Do not expose the wiki publicly,
retry indefinitely or claim deployment succeeded without evidence.
