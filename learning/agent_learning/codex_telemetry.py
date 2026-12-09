"""Privacy-safe local Codex CLI rollout telemetry extractor.

Reads local ~/.codex/sessions JSONL (and .jsonl.zst when supported) strictly for
sanitized numeric metrics, model names, and tool counts. Never extracts or
retains user prompts, assistant text, turn_context instructions, tool arguments,
tool outputs, or local secrets.

Cost math follows Codex's subset semantics (cached_input_tokens is a subset of
input_tokens, and reasoning_output_tokens is inside output_tokens), avoiding the
cached-token double-counting bug found in early CodexInspector builds.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import socket

PRICING_VERSION = '2026-12-08-openai-list'

# Official API-equivalent USD per 1M tokens (input, cached_input, output).
# Unknown models return cost_usd=None rather than fabricating estimates.
MODEL_RATES_PER_1M = {
    'gpt-6.2-sol': (2.00, 0.10, 10.00),
    'gpt-6.1-sol': (2.00, 0.10, 10.00),
    'gpt-5.4': (2.50, 0.25, 15.00),
    'gpt-5.4-mini': (0.75, 0.075, 4.50),
    'gpt-5.3-codex': (1.75, 0.175, 14.00),
    'gpt-5.2-codex': (1.75, 0.175, 14.00),
    'gpt-5.1-codex': (1.25, 0.125, 10.00),
    'gpt-5.1-codex-mini': (0.35, 0.035, 1.40),
    'gpt-5': (1.25, 0.125, 10.00),
    'gpt-5-mini': (0.25, 0.025, 2.00),
    'o3': (2.00, 0.50, 8.00),
    'o4-mini': (1.10, 0.275, 4.40),
}

LOCAL_MODEL_PREFIXES = ('inkling-', 'qwen', 'llama', 'mistral', 'gemma', 'deepseek')

SAFE_TOOL_NAME = re.compile(r'^[A-Za-z0-9_.:/-]{1,80}$')


def _parse_iso(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def is_local_model(model):
    if not model:
        return False
    normalized = str(model).strip().lower()
    return any(normalized.startswith(prefix) for prefix in LOCAL_MODEL_PREFIXES)


def estimate_cost_usd(model, input_tokens, cached_input_tokens, output_tokens):
    """Compute API-equivalent cost using subset semantics for cached input."""
    if not model:
        return None
    normalized = str(model).strip().lower()
    if is_local_model(normalized):
        return 0.0
    rates = MODEL_RATES_PER_1M.get(normalized)
    if rates is None:
        for prefix, candidate in sorted(MODEL_RATES_PER_1M.items(), key=lambda item: -len(item[0])):
            if normalized.startswith(prefix + '-'):
                rates = candidate
                break
    if rates is None:
        return None
    inp = max(0, int(input_tokens or 0))
    cached = min(inp, max(0, int(cached_input_tokens or 0)))
    non_cached = inp - cached
    out = max(0, int(output_tokens or 0))
    in_rate, cached_rate, out_rate = rates
    total = (non_cached / 1_000_000.0) * in_rate + (cached / 1_000_000.0) * cached_rate + (out / 1_000_000.0) * out_rate
    return round(total, 6)


def _open_rollout_lines(path):
    target = Path(path)
    if target.name.endswith('.jsonl.zst'):
        try:
            from compression import zstd  # Python 3.14+ stdlib
            raw = zstd.decompress(target.read_bytes())
            return io.StringIO(raw.decode('utf-8', errors='replace'))
        except Exception:
            try:
                import zstandard  # optional third-party
                with target.open('rb') as handle:
                    reader = zstandard.ZstdDecompressor().stream_reader(handle)
                    return io.TextIOWrapper(reader, encoding='utf-8', errors='replace')
            except Exception as exc:
                raise RuntimeError('zstd decompression unavailable for .jsonl.zst rollout') from exc
    return target.open('r', encoding='utf-8', errors='replace')


def _safe_tool(name):
    if not isinstance(name, str):
        return None
    cleaned = name.strip()[:80]
    return cleaned if SAFE_TOOL_NAME.fullmatch(cleaned) else None


def _looks_like_error(output_value):
    if isinstance(output_value, dict):
        if output_value.get('exit_code') not in (None, 0):
            return True
        if output_value.get('is_error') is True or output_value.get('error'):
            return True
        text = str(output_value.get('output', '') or '')
    else:
        text = str(output_value or '')
    head = text[:240].lower()
    return (
        'exit code: ' in head and 'exit code: 0' not in head
    ) or head.startswith('error:') or '"is_error":true' in head


def parse_codex_session(path):
    """Extract strictly sanitized numeric telemetry from one Codex rollout file."""
    target = Path(path)
    session_id = None
    cli_version = None
    models = Counter()
    first_ts = None
    last_ts = None
    turn_count = 0
    compaction_count = 0
    context_peak = 0

    peak_input = 0
    peak_cached = 0
    peak_output = 0
    peak_reasoning = 0
    prev_total_snap = None
    daily_tokens = {}  # YYYY-MM-DD -> [non_cached, cached, output]

    tool_calls = Counter()
    tool_errors = Counter()
    call_id_to_tool = {}
    wiki_hits = 0
    learning_hits = 0

    with _open_rollout_lines(target) as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue

            ts = _parse_iso(obj.get('timestamp'))
            if ts:
                if first_ts is None or ts < first_ts:
                    first_ts = ts
                if last_ts is None or ts > last_ts:
                    last_ts = ts

            rec_type = obj.get('type')
            payload = obj.get('payload') if isinstance(obj.get('payload'), dict) else {}

            if rec_type == 'session_meta':
                if isinstance(payload.get('id'), str):
                    session_id = payload['id']
                if isinstance(payload.get('cli_version'), str):
                    cli_version = payload['cli_version'][:80]
                if isinstance(payload.get('model'), str):
                    models[payload['model'][:120]] += 1
            elif rec_type == 'turn_context':
                turn_count += 1
                if isinstance(payload.get('model'), str):
                    models[payload['model'][:120]] += 1
            elif rec_type == 'compacted':
                compaction_count += 1
            elif rec_type == 'event_msg':
                evt_type = payload.get('type')
                if evt_type == 'token_count':
                    info = payload.get('info') if isinstance(payload.get('info'), dict) else {}
                    total = info.get('total_token_usage') if isinstance(info.get('total_token_usage'), dict) else None
                    last_usage = info.get('last_token_usage') if isinstance(info.get('last_token_usage'), dict) else None
                    if last_usage:
                        last_in = int(last_usage.get('input_tokens') or 0)
                        if last_in > context_peak:
                            context_peak = last_in
                    if total:
                        cur_in = max(0, int(total.get('input_tokens') or 0))
                        cur_cached = min(cur_in, max(0, int(total.get('cached_input_tokens') or 0)))
                        cur_out = max(0, int(total.get('output_tokens') or 0))
                        cur_reason = min(cur_out, max(0, int(total.get('reasoning_output_tokens') or 0)))
                        peak_input = max(peak_input, cur_in)
                        peak_cached = max(peak_cached, cur_cached)
                        peak_output = max(peak_output, cur_out)
                        peak_reasoning = max(peak_reasoning, cur_reason)
                        if ts:
                            day_key = ts.strftime('%Y-%m-%d')
                            if prev_total_snap is None:
                                d_in, d_cached, d_out = cur_in, cur_cached, cur_out
                            else:
                                d_in = max(0, cur_in - prev_total_snap[0])
                                d_cached = min(d_in, max(0, cur_cached - prev_total_snap[1]))
                                d_out = max(0, cur_out - prev_total_snap[2])
                            prev_total_snap = (cur_in, cur_cached, cur_out)
                            bucket = daily_tokens.setdefault(day_key, [0, 0, 0])
                            bucket[0] += max(0, d_in - d_cached)
                            bucket[1] += d_cached
                            bucket[2] += d_out
                elif evt_type == 'context_compacted':
                    compaction_count += 1
            elif rec_type == 'response_item':
                item_type = payload.get('type')
                if item_type in ('function_call', 'custom_tool_call'):
                    name = _safe_tool(payload.get('name'))
                    if name:
                        tool_calls[name] += 1
                        call_id = payload.get('call_id')
                        if isinstance(call_id, str):
                            call_id_to_tool[call_id] = name
                    # Detect wiki/learning CLI invocation strictly as a boolean/count signal
                    # without storing any arguments or prompt contents.
                    args_str = str(payload.get('arguments') or payload.get('input') or '')
                    if 'agent-learning' in args_str or 'agent_learning' in args_str:
                        learning_hits += 1
                    if 'source/bin/wiki.js' in args_str or 'wiki.internal' in args_str:
                        wiki_hits += 1
                elif item_type in ('function_call_output', 'custom_tool_call_output'):
                    call_id = payload.get('call_id')
                    name = call_id_to_tool.get(call_id)
                    if name and _looks_like_error(payload.get('output')):
                        tool_errors[name] += 1

    primary_model = models.most_common(1)[0][0] if models else None
    non_cached = max(0, peak_input - peak_cached)
    cache_hit_rate = round(peak_cached / peak_input, 4) if peak_input > 0 else None
    duration_seconds = round((last_ts - first_ts).total_seconds(), 1) if first_ts and last_ts and last_ts >= first_ts else None
    local_inf = is_local_model(primary_model)
    cost_usd = estimate_cost_usd(primary_model, peak_input, peak_cached, peak_output)
    cost_basis = 'local-inference' if local_inf else ('api-equivalent-estimate' if cost_usd is not None else 'unknown')
    pricing_ver = None if local_inf else (PRICING_VERSION if cost_usd is not None else None)

    digest_id = hashlib.sha256(str(target.name).encode()).hexdigest()[:12]
    sanitized_id = re.sub(r'[^a-zA-Z0-9_.-]+', '-', session_id or f'codex-{digest_id}')[:72].strip('.-') or f'codex-{digest_id}'
    if not sanitized_id[0].isalnum():
        sanitized_id = 'c-' + sanitized_id[:70]

    tool_counts = [
        {'name': name, 'calls': int(calls), 'errors': int(tool_errors.get(name, 0))}
        for name, calls in tool_calls.most_common(30)
    ]

    return {
        'session_id': sanitized_id,
        'started_at': first_ts.strftime('%Y-%m-%dT%H:%M:%SZ') if first_ts else None,
        'ended_at': last_ts.strftime('%Y-%m-%dT%H:%M:%SZ') if last_ts else None,
        'agent': {
            'name': 'codex',
            'version': cli_version,
            'model': primary_model,
        },
        'metrics': {
            'duration_seconds': duration_seconds,
            'input_tokens': peak_input,
            'cached_input_tokens': peak_cached,
            'output_tokens': peak_output,
            'reasoning_output_tokens': peak_reasoning,
            'cost_usd': cost_usd,
            'cost_basis': cost_basis,
            'pricing_version': pricing_ver,
            'turn_count': turn_count,
            'tool_call_count': int(sum(tool_calls.values())),
            'tool_error_count': int(sum(tool_errors.values())),
            'compaction_count': compaction_count,
            'context_window_peak_tokens': context_peak or None,
        },
        'derived': {
            'non_cached_input_tokens': non_cached,
            'total_tokens': peak_input + peak_output,
            'cache_hit_rate': cache_hit_rate,
            'daily_tokens': daily_tokens,
        },
        'telemetry': {
            'retrieval_used': bool(wiki_hits or learning_hits),
            'wiki_hits': wiki_hits,
            'learning_hits': learning_hits,
            'tool_counts': tool_counts,
        },
    }


def discover_codex_rollouts(codex_home, include_archived=False, days=None):
    home = Path(codex_home).expanduser()
    roots = [home / 'sessions']
    if include_archived:
        roots.append(home / 'archived_sessions')
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    found = []
    for root in roots:
        if not root.is_dir():
            continue
        for candidate in root.rglob('*'):
            if not candidate.is_file():
                continue
            if not (candidate.name.endswith('.jsonl') or candidate.name.endswith('.jsonl.zst')):
                continue
            mtime = datetime.fromtimestamp(candidate.stat().st_mtime, tz=timezone.utc)
            if cutoff and mtime < cutoff:
                continue
            found.append((mtime, candidate))
    found.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in found]


def inspect_codex_home(codex_home='~/.codex', days=30, limit=25, include_archived=False):
    files = discover_codex_rollouts(codex_home, include_archived=include_archived, days=days)
    sessions = []
    skipped = 0
    for path in files[:max(1, min(int(limit), 500))]:
        try:
            parsed = parse_codex_session(path)
        except Exception:
            skipped += 1
            continue
        if parsed['metrics']['input_tokens'] == 0 and parsed['metrics']['turn_count'] == 0:
            skipped += 1
            continue
        sessions.append(parsed)

    total_in = sum(s['metrics']['input_tokens'] for s in sessions)
    total_cached = sum(s['metrics']['cached_input_tokens'] for s in sessions)
    total_out = sum(s['metrics']['output_tokens'] for s in sessions)
    total_reason = sum(s['metrics']['reasoning_output_tokens'] for s in sessions)
    known_costs = [s['metrics']['cost_usd'] for s in sessions if s['metrics']['cost_usd'] is not None]
    assisted = [s for s in sessions if s['telemetry']['retrieval_used']]
    unassisted = [s for s in sessions if not s['telemetry']['retrieval_used']]

    by_model = {}
    tool_totals = Counter()
    tool_errs = Counter()
    for s in sessions:
        model = s['agent']['model'] or 'unknown'
        m = by_model.setdefault(model, {'sessions': 0, 'input_tokens': 0, 'cached_input_tokens': 0, 'output_tokens': 0, 'cost_usd': 0.0, 'cost_known': 0})
        m['sessions'] += 1
        m['input_tokens'] += s['metrics']['input_tokens']
        m['cached_input_tokens'] += s['metrics']['cached_input_tokens']
        m['output_tokens'] += s['metrics']['output_tokens']
        if s['metrics']['cost_usd'] is not None:
            m['cost_usd'] = round(m['cost_usd'] + s['metrics']['cost_usd'], 6)
            m['cost_known'] += 1
        for tc in s['telemetry']['tool_counts']:
            tool_totals[tc['name']] += tc['calls']
            tool_errs[tc['name']] += tc['errors']

    return {
        'pricing_version': PRICING_VERSION,
        'cost_basis': 'api-equivalent-estimate',
        'privacy_note': 'Sanitized numeric telemetry only; prompts, assistant text, tool arguments, and outputs are never extracted.',
        'sessions_scanned': len(files),
        'sessions_included': len(sessions),
        'sessions_skipped': skipped,
        'totals': {
            'input_tokens': total_in,
            'cached_input_tokens': total_cached,
            'non_cached_input_tokens': max(0, total_in - total_cached),
            'output_tokens': total_out,
            'reasoning_output_tokens': total_reason,
            'total_tokens': total_in + total_out,
            'cache_hit_rate': round(total_cached / total_in, 4) if total_in else None,
            'estimated_cost_usd': round(sum(known_costs), 4) if known_costs else None,
            'sessions_with_cost': len(known_costs),
            'assisted_sessions': len(assisted),
            'unassisted_sessions': len(unassisted),
        },
        'by_model': by_model,
        'top_tools': [
            {'name': name, 'calls': calls, 'errors': tool_errs.get(name, 0)}
            for name, calls in tool_totals.most_common(12)
        ],
        'sessions': sessions,
    }


def draft_episode_from_session(path, workflow='implementation', summary='Sanitized Codex session telemetry capture.', project=None, outcome='unknown'):
    """Build a schema-valid, privacy-screened episode-v1 draft from a local Codex rollout."""
    parsed = parse_codex_session(path)
    host = re.sub(r'[^a-zA-Z0-9_.-]+', '-', socket.gethostname())[:79] or 'local-host'
    if not host[0].isalnum():
        host = 'h-' + host[:77]
    recorded_at = parsed['ended_at'] or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    tools = [tc['name'] for tc in parsed['telemetry']['tool_counts'][:30]]
    episode = {
        'schema_version': 1,
        'id': f"codex-{parsed['session_id']}"[:80],
        'recorded_at': recorded_at,
        'project': project or 'General',
        'classification': 'personal-sanitized',
        'data_use': {
            'collection_authorized': True,
            'sanitized': True,
            'training_allowed': False,
        },
        'task': {
            'workflow': workflow,
            'summary': summary[:1000],
        },
        'environment': {
            'host': host,
            'platform': f"{platform.system().lower()}-{platform.machine().lower()}"[:80],
        },
        'agent': parsed['agent'],
        'repositories': [],
        'skills': [],
        'knowledge': [],
        'tools': tools,
        'approaches': [],
        'decisions': [],
        'outcome': {
            'agent_reported': outcome,
            'automated': {'status': 'unknown', 'evidence_ids': []},
            'human': {'status': 'unknown', 'evidence_ids': []},
            'runtime': {'status': 'unknown', 'evidence_ids': []},
        },
        'evidence': [],
        'failures': [],
        'limitations': [
            'Telemetry extracted from local Codex rollout; automated, runtime, and human outcomes remain unknown unless verified with evidence.'
        ],
        'metrics': parsed['metrics'],
        'telemetry': parsed['telemetry'],
        'split': 'unassigned',
    }
    return episode


def format_codex_table(report):
    totals = report['totals']
    cache_pct = f"{totals['cache_hit_rate'] * 100:.1f}%" if totals['cache_hit_rate'] is not None else 'n/a'
    cost_str = f"${totals['estimated_cost_usd']:.4f} (API-equiv, {totals['sessions_with_cost']}/{report['sessions_included']} priced)" if totals['estimated_cost_usd'] is not None else 'n/a'
    lines = [
        f"Codex Local Telemetry Summary ({report['sessions_included']} session(s), pricing {report['pricing_version']})",
        f"  Tokens:    {totals['total_tokens']:,} total ({totals['non_cached_input_tokens']:,} uncached in / {totals['cached_input_tokens']:,} cached in / {totals['output_tokens']:,} out)",
        f"  Cache hit: {cache_pct}   Est. API cost: {cost_str}",
        f"  Wiki/Learning assisted: {totals['assisted_sessions']} / {report['sessions_included']} session(s)",
    ]
    if report['by_model']:
        lines.append('  By model:')
        for model, info in sorted(report['by_model'].items(), key=lambda kv: -kv[1]['sessions']):
            rate = (info['cached_input_tokens'] / info['input_tokens'] * 100) if info['input_tokens'] else 0.0
            c = f"${info['cost_usd']:.4f}" if info['cost_known'] else 'n/a'
            lines.append(f"    - {model}: {info['sessions']} session(s), {info['input_tokens'] + info['output_tokens']:,} tok, {rate:.1f}% cached, {c}")
    if report['top_tools']:
        parts = []
        for t in report['top_tools'][:8]:
            err_str = f"/{t['errors']}err" if t['errors'] else ''
            parts.append(f"{t['name']}({t['calls']}{err_str})")
        lines.append('  Top tools: ' + ', '.join(parts))
    return '\n'.join(lines)
