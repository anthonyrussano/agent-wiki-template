#!/usr/bin/env python3
"""Route skill validation independently of the full website/container checks."""
import argparse
import fnmatch
import os
from pathlib import Path
import subprocess


def classify(paths):
    skills = False
    site = False
    learning = False
    learning_inputs = (
        'source/bin/wiki.js',
        'source/bin/wiki-remote.js',
        'source/themes/wiki/source/js/search-core.js',
    )
    for path in paths:
        learning |= path.startswith('learning/') or path in learning_inputs
        workflow = path.startswith('.github/workflows/')
        skills |= workflow or path.startswith(('.agents/skills/', '.claude/skills/', 'tests/skills/')) or path in (
            'AGENTS.md', 'CONTRIBUTING.md', 'README.md', 'scripts/validate-skills.py', 'scripts/ci-change-scope.py')
        site |= workflow or path.startswith(('source/', 'deploy/', 'docker/')) or path in (
            'Dockerfile', '.dockerignore') or fnmatch.fnmatch(path, 'compose*.yml') or (
                path.startswith('scripts/') and path not in ('scripts/validate-skills.py', 'scripts/ci-change-scope.py'))
    return {'skills': bool(skills), 'site': bool(site), 'learning': bool(learning or any(p.startswith('.github/workflows/') for p in paths))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    args = parser.parse_args()
    if not args.base or set(args.base) == {'0'}:
        scope = {'skills': True, 'site': True, 'learning': True}
    else:
        paths = subprocess.check_output(
            ['git', 'diff', '--no-renames', '--name-only', args.base, 'HEAD'], text=True).splitlines()
        scope = classify(paths)
    lines = ''.join(f'{key}={str(value).lower()}\n' for key, value in scope.items())
    if os.environ.get('GITHUB_OUTPUT'):
        with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
            output.write(lines)
    print(lines, end='')


if __name__ == '__main__':
    main()
