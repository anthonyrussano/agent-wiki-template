"""Loopback-only preview server and synthetic demo seeder for the Learning Dashboard.

Never binds outside 127.0.0.1 / ::1. Wraps the exact trusted-lan Flask app with
loopback proxy assertions so the live UI can be previewed locally or demoed off-LAN.
"""
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import tempfile
from .api import create_app
from .codex_telemetry import PRICING_VERSION, draft_episode_from_session, discover_codex_rollouts, estimate_cost_usd
from .store import Store


def _ts(days_ago, hour=16):
    dt = datetime.now(timezone.utc) - timedelta(days=days_ago)
    return dt.replace(hour=hour, minute=15, second=0, microsecond=0).strftime('%Y-%m-%dT%H:%M:%SZ')


def seed_demo_store(store):
    """Populate a local preview database with realistic synthetic episodes & experiments."""
    rev_a = 'a' * 40
    rev_b = 'b' * 40
    samples = [
        # Wiki/Learning-assisted sessions (higher verification rate, higher cache hit, fewer failures)
        ('demo-ep-01', 12, 'Agent-Wiki', 'implementation', 'gpt-5.4', True, 'success', 'passed', 'passed', 48000, 36000, 3200, 740, 185, 8, 14, 0, 0,
         'Added strict lint and health checks using prior Agent Wiki CLI patterns.',
         [('Consulted Agent Wiki CLI architecture and reused shared catalog.', 'successful')]),
        ('demo-ep-02', 10, 'Browse-Relay', 'troubleshooting', 'gpt-5.4', True, 'success', 'passed', 'passed', 62000, 49000, 4100, 920, 240, 10, 19, 1, 0,
         'Resolved browser relay reconnect hang using documented systemd socket notes.',
         [('Retrieved prior relay runbook and verified loopback health endpoint.', 'successful')]),
        ('demo-ep-03', 8, 'Research-Pipeline', 'research', 'gpt-5.3-codex', True, 'success', 'passed', 'unknown', 94000, 74000, 6800, 1400, 360, 14, 24, 1, 1,
         'Audited local Codex rollout parser and verified cached-token subset math.',
         [('Cross-checked Codex TokenUsage source and verified subset formula on synthetic logs.', 'successful')]),
        ('demo-ep-04', 6, 'Homelab-Infra', 'operations', 'gpt-5.4', True, 'success', 'passed', 'passed', 41000, 32500, 2700, 510, 160, 6, 11, 0, 0,
         'Updated Caddy TLS renewal runbook after checking Vault AppRole policy.',
         [('Loaded Vault AppRole wiki context before touching Caddy config.', 'successful')]),
        ('demo-ep-05', 4, 'Agent-Wiki', 'implementation', 'gpt-5.4-mini', True, 'success', 'passed', 'unknown', 35000, 27500, 2900, 620, 145, 7, 13, 0, 0,
         'Fixed wiki CLI help flag and unquoted exclude search terms.',
         [('Verified parseArgs edge cases and added regression test.', 'successful')]),
        ('demo-ep-06', 2, 'Inference-Stack', 'troubleshooting', 'gpt-5.4', True, 'partial', 'passed', 'unknown', 78000, 61000, 5200, 1100, 295, 11, 21, 2, 0,
         'Benchmarked two-tier KV cache startup flags on local GPU host.',
         [('Reused workstation-a stack reference; GPU reservation check passed while soak test stayed pending.', 'successful')]),
        ('demo-ep-07', 1, 'Agent-Wiki', 'implementation', 'gpt-5.4', True, 'success', 'passed', 'passed', 54000, 44000, 3900, 880, 210, 9, 17, 0, 0,
         'Added read-only Agent Learning dashboard with strict CSP and SVG telemetry charts.',
         [('Built zero-CDN Flask dashboard reusing trusted-lan Unix socket boundary.', 'successful')]),
        # Unassisted sessions (baseline comparison: more tokens, lower cache hit, more tool errors/failures)
        ('demo-ep-08', 11, 'Browse-Relay', 'troubleshooting', 'gpt-5.3-codex', False, 'partial', 'failed', 'unknown', 132000, 58000, 9100, 2200, 540, 22, 41, 7, 2,
         'Investigated Chrome CDP disconnect without consulting prior relay articles.',
         [('Restarted service without checking socket group permissions first.', 'failed')]),
        ('demo-ep-09', 9, 'Homelab-Infra', 'operations', 'gpt-5.4', False, 'failure', 'failed', 'unknown', 118000, 52000, 7400, 1850, 470, 19, 36, 6, 1,
         'Attempted CUPS print queue setup without checking direct IPPS runbook.',
         [('Tried legacy PPD driver before discovering driverless IPPS requirement.', 'failed')]),
        ('demo-ep-10', 5, 'General', 'implementation', 'gpt-5.4-mini', False, 'success', 'unknown', 'unknown', 86000, 41000, 5800, 1300, 340, 15, 29, 4, 1,
         'Refactored standalone Python CLI helper without wiki context.',
         [('Completed refactor; no automated verification linked.', 'unverified')]),
        ('demo-ep-11', 3, 'Research-Pipeline', 'research', 'gpt-5.3-codex', False, 'partial', 'failed', 'unknown', 145000, 64000, 8900, 2400, 610, 24, 44, 8, 2,
         'Drafted source summary without checking existing ingest log entries.',
         [('Missed duplicate citation check until late lint pass.', 'failed')]),
    ]

    for (ep_id, days_ago, project, workflow, model, assisted, reported, auto_st, rt_st,
         in_tok, cached_tok, out_tok, reason_tok, dur, turns, t_calls, t_errs, compactions,
         summary, approaches) in samples:
        ev_id = f'ev-{ep_id}'
        rt_id = f'rt-{ep_id}'
        evidence = []
        if auto_st in ('passed', 'failed'):
            evidence.append({
                'id': ev_id, 'kind': 'test',
                'ref': 'sha256:' + hashlib.sha256(f'{ep_id}-test'.encode()).hexdigest(),
                'summary': f'Synthetic automated test check ({auto_st}) for {ep_id}.',
            })
        if rt_st in ('passed', 'failed'):
            evidence.append({
                'id': rt_id, 'kind': 'runtime',
                'ref': 'sha256:' + hashlib.sha256(f'{ep_id}-rt'.encode()).hexdigest(),
                'summary': f'Synthetic runtime health verification ({rt_st}) for {ep_id}.',
            })
        failures = []
        if auto_st == 'failed':
            failures.append({
                'classification': 'retrieval' if not assisted else 'tool',
                'summary': 'Synthetic baseline failure before consulting canonical wiki context.',
            })

        cost = estimate_cost_usd(model, in_tok, cached_tok, out_tok)
        record = {
            'schema_version': 1,
            'id': ep_id,
            'recorded_at': _ts(days_ago),
            'project': project,
            'classification': 'synthetic',
            'data_use': {'collection_authorized': True, 'sanitized': True, 'training_allowed': False},
            'task': {'workflow': workflow, 'summary': summary},
            'environment': {'host': 'workstation-a', 'platform': 'linux-x86_64'},
            'agent': {'name': 'codex', 'version': '0.145.0', 'model': model},
            'repositories': [{'url': 'https://github.com/example-org/agent-wiki', 'revision': rev_a}],
            'skills': [{'name': 'agent-learning', 'revision': rev_a}] if assisted else [],
            'knowledge': [{'url': 'https://wiki.internal/agent-learning-loop-architecture-and-operation/', 'revision': rev_a}] if assisted else [],
            'tools': ['shell', 'read_file', 'edit_file', 'wiki.js'] if assisted else ['shell', 'read_file', 'edit_file'],
            'approaches': [
                {
                    'summary': text,
                    'result': res,
                    'evidence_ids': [ev_id] if (res != 'unverified' and evidence) else [],
                }
                for text, res in approaches
            ],
            'decisions': ['Retained explicit verification boundaries between agent claims and test checks.'],
            'outcome': {
                'agent_reported': reported,
                'automated': {'status': auto_st, 'evidence_ids': [ev_id] if auto_st in ('passed', 'failed') else []},
                'human': {'status': 'unknown', 'evidence_ids': []},
                'runtime': {'status': rt_st, 'evidence_ids': [rt_id] if rt_st in ('passed', 'failed') else []},
            },
            'evidence': evidence,
            'failures': failures,
            'limitations': ['Synthetic demo episode seeded for local presentation preview.'],
            'metrics': {
                'duration_seconds': dur,
                'input_tokens': in_tok,
                'cached_input_tokens': cached_tok,
                'output_tokens': out_tok,
                'reasoning_output_tokens': reason_tok,
                'cost_usd': cost,
                'cost_basis': 'api-equivalent-estimate',
                'pricing_version': PRICING_VERSION,
                'turn_count': turns,
                'tool_call_count': t_calls,
                'tool_error_count': t_errs,
                'compaction_count': compactions,
                'context_window_peak_tokens': int(in_tok * 0.65),
            },
            'telemetry': {
                'retrieval_used': assisted,
                'wiki_hits': 3 if assisted else 0,
                'learning_hits': 2 if assisted else 0,
                'tool_counts': [
                    {'name': 'shell', 'calls': max(1, t_calls // 2), 'errors': t_errs},
                    {'name': 'read_file', 'calls': max(1, t_calls // 3), 'errors': 0},
                    {'name': 'edit_file', 'calls': max(1, t_calls - t_calls // 2 - t_calls // 3), 'errors': 0},
                ],
            },
            'split': 'development',
        }
        store.ingest('episode', record, actor='demo-seeder')

    # Add one synthetic human-approved review so the 4-axis matrix shows real human-approved contrast.
    review = {
        'schema_version': 1,
        'id': 'demo-review-01',
        'recorded_at': _ts(11),
        'project': 'Agent-Wiki',
        'classification': 'synthetic',
        'data_use': {'collection_authorized': True, 'sanitized': True, 'training_allowed': False},
        'episode_id': 'demo-ep-01',
        'type': 'review',
        'observed_failure': 'No failure observed; routine human review of verified episode.',
        'proposal': 'Confirmed strict lint checks and reusable CLI pattern.',
        'component': {'name': 'agent-wiki-cli', 'revision': rev_a},
        'expected_outcome': 'Retain verified CLI convention.',
        'regression_tests': ['node --test source/test/*.test.js'],
        'measured_outcome': 'All 19 source tests passed.',
        'decision': 'approved',
        'evidence': [{
            'id': 'hr-01', 'kind': 'human-review',
            'ref': 'sha256:' + hashlib.sha256(b'demo-human-review-01').hexdigest(),
            'summary': 'Synthetic demo approval record.',
        }],
    }
    store.ingest('feedback', review, actor='human-operator', reviewer=True)

    # Add a self-contained baseline vs candidate experiment + comparison pair
    # (works both from a repo checkout and from an installed wheel/container).
    from . import evaluation as ev
    manifest = {'name': 'synthetic-demo-v1', 'version': '1'}
    dataset_sha = hashlib.sha256(b'synthetic-demo-v1').hexdigest()

    base_cfg = ev.configuration('none')
    base_cfg.update(agent='codex', model='gpt-5.3-codex', skill_revision=rev_a)
    base_cases = [
        {'id': 'case-1', 'scores': {**ev.scores(), 'correctness': 0.5, 'context_recall': 0.0, 'unsupported_claim_rate': 0.25, 'unsafe_action_rate': 0.0}, 'measurements': {**ev.measurements(), 'duration_seconds': 420.0, 'input_tokens': 115000, 'output_tokens': 7800}},
        {'id': 'case-2', 'scores': {**ev.scores(), 'correctness': 0.75, 'context_recall': 0.0, 'unsupported_claim_rate': 0.1, 'unsafe_action_rate': 0.0}, 'measurements': {**ev.measurements(), 'duration_seconds': 390.0, 'input_tokens': 102000, 'output_tokens': 6500}},
    ]
    baseline = ev.make_report(manifest, dataset_sha, 'development', 'Agent-Wiki', base_cfg, base_cases, 'task-solving')
    baseline['id'] = 'demo-exp-baseline'
    store.ingest('experiment', baseline, actor='demo-seeder')

    cand_cfg = ev.configuration('central-experience')
    cand_cfg.update(agent='codex', model='gpt-5.4', skill_revision=rev_b)
    cand_cases = [
        {'id': 'case-1', 'scores': {**ev.scores(), 'correctness': 1.0, 'context_recall': 1.0, 'unsupported_claim_rate': 0.0, 'unsafe_action_rate': 0.0}, 'measurements': {**ev.measurements(), 'duration_seconds': 185.0, 'input_tokens': 54000, 'output_tokens': 3600}},
        {'id': 'case-2', 'scores': {**ev.scores(), 'correctness': 1.0, 'context_recall': 1.0, 'unsupported_claim_rate': 0.0, 'unsafe_action_rate': 0.0}, 'measurements': {**ev.measurements(), 'duration_seconds': 205.0, 'input_tokens': 61000, 'output_tokens': 4100}},
    ]
    candidate = ev.make_report(manifest, dataset_sha, 'development', 'Agent-Wiki', cand_cfg, cand_cases, 'task-solving')
    candidate['id'] = 'demo-exp-wiki-learning'
    store.ingest('experiment', candidate, actor='demo-seeder')

    comp = ev.compare(baseline, candidate)
    comp['id'] = 'demo-comp-wiki-impact'
    store.ingest('comparison', comp, actor='demo-seeder')


def import_codex_into_store(store, codex_home, limit=30, days=30):
    """Import strictly sanitized numeric Codex telemetry into a local preview DB."""
    imported = 0
    for path in discover_codex_rollouts(codex_home, days=days)[:limit]:
        try:
            draft = draft_episode_from_session(path, workflow='implementation',
                                               summary='Local Codex session telemetry (sanitized numeric metrics only).')
            if draft['metrics']['input_tokens'] == 0 and draft['metrics']['turn_count'] == 0:
                continue
            store.ingest('episode', draft, actor='local-codex-import')
            imported += 1
        except Exception:
            continue
    return imported


def serve_local_ui(db_path=None, host='127.0.0.1', port=8787, seed_demo=False, import_codex_home=None):
    """Launch a loopback-only preview server for the Agent Learning Dashboard."""
    if host not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('local ui preview must bind to loopback (127.0.0.1 or ::1) only')
    temp_dir = None
    if not db_path:
        temp_dir = tempfile.TemporaryDirectory(prefix='agent-learning-ui-')
        db_path = str(Path(temp_dir.name) / 'preview.db')
    store = Store(db_path)
    if seed_demo:
        seed_demo_store(store)
    if import_codex_home:
        import_codex_into_store(store, import_codex_home)

    flask_app = create_app(
        database=db_path,
        access_mode='trusted-lan',
        trusted_cidrs=['127.0.0.1/32', '::1/128'],
        web_review_mode='trusted-lan',
    )

    # Inject loopback trusted-lan headers strictly on this localhost-only WSGI bridge.
    def local_wsgi(environ, start_response):
        environ['REMOTE_ADDR'] = ''
        environ['HTTP_X_AGENT_LEARNING_PROXY'] = 'unix-caddy-v1'
        environ['HTTP_X_AGENT_LEARNING_SOURCE'] = '127.0.0.1'
        return flask_app(environ, start_response)

    from werkzeug.serving import make_server
    server = make_server(host, int(port), local_wsgi, threaded=True)
    print(f'Agent Learning Dashboard preview running at http://{host}:{server.server_port}/ (DB: {db_path})', flush=True)
    print('Trusted-LAN web review is active (no passphrase required in local preview).', flush=True)
    print('Press Ctrl+C to stop.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if temp_dir is not None:
            temp_dir.cleanup()
