"""Closed schemas and conservative screening. Screening is not a DLP guarantee."""
from functools import lru_cache
import hashlib
import json
from importlib.resources import files
import re
from urllib.parse import urlsplit

KINDS = ('episode', 'feedback', 'experiment', 'candidate', 'comparison')
MAX_BYTES = 65536

class Invalid(ValueError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

PATTERNS = [
    r'(?i)\b(?:password|passwd|api[_ -]?key|access[_ -]?token|secret[_ -]?id|authorization|cookie|private[_ -]?key)\s*[:=]\s*\S+',
    r'(?i)\b(?:bearer\s+\S+|hvs\.[A-Za-z0-9_-]+|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})',
    r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
    r'(?<!git)(?<!\w)(?!git@github\.com\b)[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
    r'\b\d{3}-\d{2}-\d{4}\b',
    r'(?<![A-Za-z0-9])(?:\+1[- .]?)?\(?[2-9]\d{2}\)?[- .]\d{3}[- .]\d{4}(?![A-Za-z0-9])',
    r'(?i)\b(?:patient\s+(?:id|name|record|dob|chart|data)|medical record|customer record|date of birth|chain.of.thought|full transcript|system prompt)\b',
    r'\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b',
]

@lru_cache(maxsize=16)
def _validator(kind):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = json.loads(files('agent_learning').joinpath(f'schemas/{kind}-v1.json').read_text())
    return Draft202012Validator(schema, format_checker=FormatChecker())

def screen(value):
    # Never include rejected content or exception details in responses/logs.
    try: raw = canonical(value)
    except (TypeError,ValueError): raise Invalid('record contains a non-finite or unsupported value') from None
    if len(raw.encode()) > MAX_BYTES or any(re.search(p, raw) for p in PATTERNS):
        raise Invalid('record rejected by privacy or size policy')
    def walk(v):
        if isinstance(v, dict):
            for item in v.values(): walk(item)
        elif isinstance(v, list):
            for item in v: walk(item)
        elif isinstance(v, str):
            if any(ord(c) < 32 for c in v): raise Invalid('control characters are not permitted')
            if v.startswith('https://'):
                u = urlsplit(v)
                if u.username or u.password or u.query or u.fragment:
                    raise Invalid('references must not contain authentication or query data')
    walk(value)

def validate(kind, value):
    if kind not in KINDS: raise Invalid('unknown record kind')
    if next(_validator(kind).iter_errors(value), None):
        raise Invalid('record does not match the versioned schema')
    screen(value)
    if kind == 'feedback' and value['decision'] != 'pending':
        if not any(item['kind']=='human-review' for item in value['evidence']):
            raise Invalid('review decisions require human review evidence')
    if kind == 'episode':
        ids = [e['id'] for e in value['evidence']]
        if len(set(ids)) != len(ids): raise Invalid('duplicate evidence identifier')
        evidence = {e['id']:e for e in value['evidence']}
        for label in ('automated', 'human', 'runtime'):
            check = value['outcome'][label]
            refs = check['evidence_ids']
            expected = {'automated':'test','human':'human-review','runtime':'runtime'}[label]
            if check['status'] in ('passed','failed') and not refs:
                raise Invalid('verification requires evidence')
            if any(i not in evidence or evidence[i]['kind'] != expected for i in refs):
                raise Invalid('verification evidence is missing or has the wrong kind')
        for approach in value['approaches']:
            if any(i not in evidence for i in approach['evidence_ids']): raise Invalid('missing approach evidence')
            if approach['result'] != 'unverified' and not approach['evidence_ids']:
                raise Invalid('approach outcome requires evidence')
    if kind in ('candidate','experiment') and digest(value['configuration']) != value['configuration_sha256']:
        raise Invalid('configuration hash mismatch')
    return value
