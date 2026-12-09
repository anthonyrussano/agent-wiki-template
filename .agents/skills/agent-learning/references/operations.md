# Personal learning procedures

Canonical executable source is `learning/` in `example-org/agent-wiki`.
**Agent Learning Loop: Architecture and Operation** owns deployment, exact commands,
privacy, review/export, recovery and measured limitations.

## Install a personal host

Python 3.9 or later and verified HTTPS to the private service are sufficient.
There are no client tokens, project allowlists or capture-enrollment toggles.

```bash
curl --fail --proto '=https' --tlsv1.2 https://learning.internal/client/install.py -o /tmp/agent-learning-install.py
python3 /tmp/agent-learning-install.py
```

The installer verifies the revisioned bundle hash, installs durable canonical skill
links/global guidance, preserves existing instructions and refuses real-directory
skill conflicts. No pip dependency is required. Add `~/.local/bin` to PATH if needed.
Optional token-authenticated deployments remain a separate compatibility mode.

## Retrieve and capture

```bash
agent-learning task-start --cwd "$PWD" --query "SANITIZED TOPIC"
agent-learning query --query "SANITIZED TOPIC"
agent-learning get episode EPISODE_ID
agent-learning validate episode /PRIVATE_SCRATCH/episode.json
agent-learning capture episode /PRIVATE_SCRATCH/episode.json
```

Use short topics and bounded retrieval. Project labels are optional metadata and
filters. Omitted episode labels become General. Installed bundles include the
versioned schemas. Synthetic repository fixtures show the format, not real evidence.
The lightweight client can request server validation without local dependencies.

Invoking the documentation/research skill authorizes normal sanitized personal
capture. Do not request another learning opt-in. Restricted information, private
histories, prompts and reasoning remain forbidden. Preserve uncertainty and
separate reported, automated, human and runtime verification.

Identical IDs/content are idempotent. Changed content under an existing ID is
rejected. Corrections append separately. Network provenance is not independently
verified human or host identity. An offline file is not central ingestion.

## Human decisions and export

Show the episode, evidence and limitations in chat. Obtain the actual human decision.
Prepare a sanitized `feedback-v1.json` review record. The administrator then stages
and records it over existing SSH, using the complete procedure in the owning article:

```bash
sudo docker exec --user 0 agent-learning-learning-1 python -m agent_learning \
  --db /data/learning.db offline-review /tmp/review.json --acknowledge-human-review
sudo docker exec --user 0 agent-learning-learning-1 python -m agent_learning \
  --db /data/learning.db offline-export
```

Root access, explicit acknowledgement and human-review evidence are required.
Ordinary LAN API clients cannot approve or export. No web review UI or reviewer
token is needed, and the user need not query SQLite manually. Do not run these
operator actions automatically during ordinary session capture.

## Evaluate and propose

Use candidate schemas for configurations and feedback schemas for corrections or
improvements. Reference one episode or experiment; ordinary decisions remain pending.

```bash
agent-learning evaluate --dataset DATASET --responses RESPONSES --project LABEL > /PRIVATE_SCRATCH/result.json
agent-learning capture experiment /PRIVATE_SCRATCH/result.json
agent-learning compare /PRIVATE_SCRATCH/baseline.json /PRIVATE_SCRATCH/result.json
```

Keep scoring oracles out of adapter inputs. Public holdout fixtures test interfaces,
not unseen model performance. Preserve dataset/configuration hashes and unknown
costs, human acceptance or runtime verification.

## Dashboard and local Codex telemetry

The private LAN service serves an analytics and session-explorer dashboard
at `https://learning.internal/` (`GET /`, `/v1/dashboard`, `/v1/records`, `/v1/audit`,
`/v1/episodes/<id>/feedback`). It defaults to real (`personal-sanitized`) records
with a Scope toggle to include synthetic fixtures, and visualizes verification axes,
token/cache/cost efficiency, Wiki/Learning retrieval impact, and the review queue.

Web human review (`POST /v1/reviews`) supports two active modes:

- `LEARNING_WEB_REVIEW_MODE=trusted-lan` (enabled on the personal LAN/WireGuard VM in `learning/deploy/compose.trusted-lan.yml`): enables direct Approve and Reject buttons in the browser dashboard with no passphrase prompt, guarded by Caddy's trusted LAN/WireGuard Unix-socket boundary, `Sec-Fetch-Site != cross-site`, and `X-Agent-Learning-UI: web-dashboard-v1`.
- `passphrase` mode (default in `create_app`, or whenever `/etc/agent-learning/auth/reviewer.json` is present): requires a host-configured salted scrypt verifier written via:

```bash
sudo docker exec -it --user 0 agent-learning-learning-1 python -m agent_learning \
  set-reviewer-passphrase --output /run/learning/reviewer.json --uid 10001 --gid 10001
```

Ordinary agent ingest endpoints (`POST /v1/episodes` and `POST /v1/feedback`) remain blocked from self-approving episodes or exporting records over the API.

When capturing Codex sessions, prefer consistent canonical labels (`agent.name`:
`Codex` or `Claude Code`; `environment.host`: short hostname like `workstation-a` or `server-a`;
`project`: match the existing project folder spelling) and populate `metrics` from
local rollout telemetry so cache hit rate, duration, model, and cost are recorded:

```bash
agent-learning inspect-codex --format table --days 30
agent-learning draft-episode --codex-log ~/.codex/sessions/.../rollout.jsonl --workflow implementation --summary "Sanitized task summary" > /PRIVATE_SCRATCH/episode.json
agent-learning ui --seed-demo --port 8787
```
