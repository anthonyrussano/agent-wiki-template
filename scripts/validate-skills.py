#!/usr/bin/env python3
"""Validate the canonical Agent Wiki skill bundles without contacting services."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit
import yaml

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('agent-wiki-documentation', 'agent-wiki-research', 'agent-wiki-triage', 'agent-learning')


def validate(root=ROOT):
    errors = []
    base = root / '.agents/skills'
    for name in NAMES:
        folder = base / name
        path = folder / 'SKILL.md'
        if not path.is_file():
            errors.append(f'{name}: missing SKILL.md')
            continue
        text = path.read_text()
        match = re.match(r'\A---\n(.*?)\n---\n(.*)', text, re.S)
        if not match:
            errors.append(f'{name}: invalid front matter')
            continue
        try:
            front = yaml.safe_load(match[1])
            if not isinstance(front, dict) or front.get('name') != name:
                errors.append(f'{name}: incorrect skill name')
            if not isinstance(front.get('description'), str) or not front['description'].strip():
                errors.append(f'{name}: missing description')
            metadata = yaml.safe_load((folder / 'agents/openai.yaml').read_text())
            ui = metadata['interface']
            if not 25 <= len(ui['short_description']) <= 64:
                errors.append(f'{name}: UI description length')
            if f'${name}' not in ui['default_prompt'] or not ui['display_name']:
                errors.append(f'{name}: invalid invocation metadata')
            if metadata.get('policy', {}).get('allow_implicit_invocation', True) is not True:
                errors.append(f'{name}: unexpected explicit-only policy')
        except (OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as exc:
            errors.append(f'{name}: metadata: {exc}')
        link = root / '.claude/skills' / name
        if not link.is_symlink() or link.resolve() != folder.resolve():
            errors.append(f'{name}: Claude link must resolve to its canonical bundle')
        for doc in folder.rglob('*.md'):
            body = doc.read_text()
            # Code examples are not required local file dependencies.
            body = re.sub(r'```.*?```|~~~.*?~~~', '', body, flags=re.S)
            for raw in re.findall(r'\[[^\]]*\]\(([^)]+)\)', body):
                target = raw.strip('<>')
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path:
                    continue
                local = (doc.parent / unquote(url.path)).resolve()
                if not local.is_relative_to(root.resolve()) or not local.is_file():
                    errors.append(f'{doc.relative_to(root)}: broken/escaping reference {target}')
            if re.search(r'\b(?:ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{30,})\b|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY', body):
                errors.append(f'{doc.relative_to(root)}: possible credential material')
        retired = ['inspect_workspace.py', 'workspaces.md']
        for filename in retired:
            if list(folder.rglob(filename)):
                errors.append(f'{name}: retired multi-wiki resource {filename}')
    expected = {
        'agent-wiki-documentation': ['references/publication.md', 'references/writing-style.md',
                                   'references/visuals.md', 'references/simple-english-license.txt'],
        'agent-wiki-research': ['references/source-access.md'],
        'agent-wiki-triage': ['references/report-template.md', 'scripts/triage_corpus.py'],
        'agent-learning': ['references/task-start.md', 'references/operations.md'],
    }
    for name, paths in expected.items():
        for path in paths:
            if not (base / name / path).is_file():
                errors.append(f'{name}: missing {path}')
    for legacy in ('agent-wiki', 'wiki-research-article'):
        if (base / legacy).exists() or (root / '.claude/skills' / legacy).exists():
            errors.append(f'retired registration: {legacy}')
    for name in ('agent-wiki-research', 'agent-wiki-triage'):
        entry = base / name / 'SKILL.md'
        if entry.is_file() and '../agent-wiki-documentation/SKILL.md' not in entry.read_text():
            errors.append(f'{name}: missing documentation dependency')
    for name in ('agent-wiki-documentation', 'agent-wiki-research', 'agent-wiki-triage'):
        entry = base / name / 'SKILL.md'
        if entry.is_file() and '../agent-learning/SKILL.md' not in entry.read_text():
            errors.append(f'{name}: missing shared learning dependency')
    return errors


if __name__ == '__main__':
    problems = validate()
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(1)
    print('All canonical skill bundles, metadata, references and symlinks are valid.')
