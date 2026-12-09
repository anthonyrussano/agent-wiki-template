import importlib.util
from pathlib import Path
import re
import shutil
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[2]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

validator = load('skill_validation', ROOT / 'scripts/validate-skills.py')
scope = load('ci_scope', ROOT / 'scripts/ci-change-scope.py')
triage_corpus = load('triage_corpus', ROOT / '.agents/skills/agent-wiki-triage/scripts/triage_corpus.py')


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / '.agents', self.root / '.agents')
        shutil.copytree(ROOT / '.claude', self.root / '.claude', symlinks=True)

    def test_complete_shared_bundles(self):
        self.assertEqual(validator.validate(self.root), [])
        original = ROOT / '.agents/skills/agent-wiki-documentation/references/simple-english-license.txt'
        self.assertIn('MIT License', original.read_text())

    def test_wrong_name_and_metadata_rejected(self):
        path = self.root / '.agents/skills/agent-wiki-research/SKILL.md'
        path.write_text(path.read_text().replace('name: agent-wiki-research', 'name: unrelated'))
        self.assertTrue(any('incorrect skill name' in e for e in validator.validate(self.root)))
        ui = self.root / '.agents/skills/agent-wiki-research/agents/openai.yaml'
        ui.write_text('interface: {}')
        self.assertTrue(any('metadata' in e for e in validator.validate(self.root)))

    def test_missing_dependency_and_reference_rejected(self):
        (self.root / '.agents/skills/agent-wiki-documentation/references/publication.md').unlink()
        self.assertTrue(any('publication.md' in e for e in validator.validate(self.root)))
        path = self.root / '.agents/skills/agent-wiki-research/SKILL.md'
        path.write_text(path.read_text().replace('../agent-wiki-documentation/SKILL.md', '../absent/SKILL.md'))
        self.assertTrue(any('documentation dependency' in e for e in validator.validate(self.root)))

    def test_symlink_escape_and_credential_rejected(self):
        link = self.root / '.claude/skills/agent-wiki-research'
        link.unlink()
        link.symlink_to('/tmp/absent-wiki-bundle')
        self.assertTrue(any('Claude link' in e for e in validator.validate(self.root)))
        path = self.root / '.agents/skills/agent-wiki-research/references/source-access.md'
        path.write_text(path.read_text() + '\n' + 'sk-' + 'A' * 35)
        self.assertTrue(any('credential' in e for e in validator.validate(self.root)))

    def test_retired_discovery_is_rejected(self):
        scripts = self.root / '.agents/skills/agent-wiki-documentation/scripts'
        scripts.mkdir()
        (scripts / 'inspect_workspace.py').write_text('')
        self.assertTrue(any('retired multi-wiki' in e for e in validator.validate(self.root)))


class RoutingTests(unittest.TestCase):
    def test_skill_metadata_does_not_build_site(self):
        for path in ['.agents/skills/agent-wiki-research/agents/openai.yaml',
                     '.claude/skills/agent-wiki-documentation', 'tests/skills/test_skills.py',
                     'AGENTS.md', 'scripts/validate-skills.py']:
            self.assertEqual(scope.classify([path]), {'skills': True, 'site': False, 'learning': False})

    def test_content_and_mixed_changes(self):
        self.assertEqual(scope.classify(['source/content/_posts/example.md']), {'skills': False, 'site': True, 'learning': False})
        self.assertEqual(scope.classify(['source/content/_posts/example.md', '.agents/skills/x/SKILL.md']),
                         {'skills': True, 'site': True, 'learning': False})
        self.assertEqual(scope.classify(['.github/workflows/validate.yml']), {'skills': True, 'site': True, 'learning': True})

    def test_workflow_wires_focused_and_site_jobs(self):
        workflow = yaml.load((ROOT / '.github/workflows/validate.yml').read_text(), Loader=yaml.BaseLoader)
        for event in ['push', 'pull_request']:
            paths = workflow['on'][event]['paths']
            for required in ['.agents/skills/**', '.claude/skills/**', 'tests/skills/**']:
                self.assertIn(required, paths)
        self.assertIn('skills', workflow['jobs'])
        self.assertIn('needs.scope.outputs.site', workflow['jobs']['validate']['if'])


class LearningIntegrationTests(unittest.TestCase):
    def test_learning_routes_independently_and_missing_dependency_is_rejected(self):
        self.assertEqual(scope.classify(['learning/agent_learning/api.py']),
                         {'skills':False,'site':False,'learning':True})
        self.assertTrue((ROOT/'.claude/skills/agent-learning').resolve().is_dir())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            shutil.copytree(ROOT/'.agents',root/'.agents')
            shutil.copytree(ROOT/'.claude',root/'.claude',symlinks=True)
            shutil.rmtree(root/'.agents/skills/agent-learning')
            self.assertTrue(any('agent-learning' in e for e in validator.validate(root)))


class TriageSkillTests(unittest.TestCase):
    def test_scheduled_triage_auto_merge_is_the_documented_default(self):
        def flat(path):
            return re.sub(r'\s+', ' ', path.read_text())

        skill = flat(ROOT / '.agents/skills/agent-wiki-triage/SKILL.md')
        publication = flat(ROOT / '.agents/skills/agent-wiki-documentation/references/publication.md')
        self.assertIn('Scheduled runs default to **auto-merge**.', skill)
        self.assertIn('scheduled default', publication)
        for text in (skill, publication):
            self.assertIn('Never push directly to `main`', text)
            self.assertIn('exact pull request head SHA', text)
            self.assertIn('`no-merge`', text)
            self.assertIn('`local-only`', text)
            self.assertIn('`draft-only`', text)
        self.assertIn('Wiki Keeper', publication)
        self.assertIn('article title, pull request link, merged revision', publication)

    def test_triage_bundle_symlink_routing_and_missing_script_rejected(self):
        self.assertTrue((ROOT / '.claude/skills/agent-wiki-triage').resolve().is_dir())
        self.assertEqual(
            scope.classify(['.agents/skills/agent-wiki-triage/scripts/triage_corpus.py']),
            {'skills': True, 'site': False, 'learning': False},
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(ROOT / '.agents', root / '.agents')
            shutil.copytree(ROOT / '.claude', root / '.claude', symlinks=True)
            (root / '.agents/skills/agent-wiki-triage/scripts/triage_corpus.py').unlink()
            self.assertTrue(any('triage_corpus.py' in e for e in validator.validate(root)))

    def test_triage_corpus_scanner_classifications_and_signals(self):
        from datetime import date

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            posts = root / 'source/content/_posts'

            def write_post(rel_path, content):
                target = posts / rel_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding='utf-8')

            write_post(
                'Planning/agent-wiki-focus-triage-2026-11-20.md',
                '---\ntitle: Agent Wiki Focus Triage 2026-11-20\nstatus: Current\ntriage_report: true\ntags:\n  - Workflow\n---\n\n'
                '## Blockers\nCritical outage blocker due 2026-12-01.\n',
            )
            write_post(
                'Active Projects/Example Knowledge Base/example-knowledge-base-overview.md',
                '---\ntitle: Example Knowledge Base Overview\nstatus: Sample\ntags:\n  - Sample Project\n---\n\n'
                '## Next steps\nUrgent blocker due 2026-12-02.\n',
            )
            write_post(
                'Active Projects/Old Project/old-plan.md',
                '---\ntitle: Old Project Plan\nstatus: Historical; superseded\ntags:\n  - Workflow\n---\n\n'
                '## Risks\nCritical failure due 2026-12-05.\n',
            )
            write_post(
                'Active Projects/Alpha Service/alpha-overview.md',
                '---\ntitle: Alpha Service Overview\nstatus: Merged 2026-11-25; not deployed\ntags:\n  - Operations\n---\n\n'
                '## Next steps\nDeploy release before 2026-12-10 and resolve the failing health check blocker.\n\n'
                '```bash\n# Critical outage inside code fence should be ignored\n```\n',
            )
            write_post(
                'Research/AI/Agents/mcp-migration.md',
                '---\ntitle: MCP Migration Plan\nstatus: Current\ntags:\n  - AI Agents\n---\n\n'
                '## Timeline\nMandatory migration deadline in February 2027.\n',
            )

            report = triage_corpus.scan_corpus(root, today=date(2026, 11, 27), recent_days=30)
            self.assertEqual(report['totals']['articles_scanned'], 5)
            self.assertEqual(len(report['prior_triage_reports']), 1)
            self.assertEqual(report['totals']['by_lifecycle']['prior_triage'], 1)
            self.assertEqual(report['totals']['by_lifecycle']['sample'], 1)
            self.assertEqual(report['totals']['by_lifecycle']['inactive'], 1)
            self.assertEqual(report['totals']['by_lifecycle']['pending_or_investigating'], 1)

            # Excluded buckets must not leak into primary alert lists or active_projects.
            self.assertEqual([p['project'] for p in report['active_projects']], ['Old Project', 'Alpha Service'])
            pending_titles = [r['title'] for r in report['pending_and_investigating']]
            self.assertEqual(pending_titles, ['Alpha Service Overview'])

            time_titles = {r['title'] for r in report['time_sensitive']}
            self.assertEqual(time_titles, {'Alpha Service Overview', 'MCP Migration Plan'})

            priority_titles = [r['title'] for r in report['high_priority_issues']]
            self.assertEqual(priority_titles, ['Alpha Service Overview'])
            # Code-fence content must not appear in priority signals.
            alpha = report['pending_and_investigating'][0]
            self.assertFalse(any('code fence' in line for line in alpha['priority_signals']))
            self.assertTrue(any(sec['heading'] == 'Next steps' for sec in alpha['actionable_sections']))

            md = triage_corpus.format_markdown(report, max_list=10)
            self.assertIn('# Agent Wiki Corpus Triage Scan (2026-11-27)', md)
            self.assertIn('Alpha Service Overview', md)
            self.assertIn('MCP Migration Plan', md)
            self.assertIn('## Changes in the Last 24 Hours', md)
            self.assertIn('## Carried To-dos', md)
            self.assertIn('## Category and Article Gaps', md)

    def test_contributor_label_prefers_bot_named_in_the_commit(self):
        self.assertEqual(
            triage_corpus.contributor_label('Wiki Keeper', 'Add the note via Research Bot', ''),
            'Research Bot',
        )
        self.assertEqual(
            triage_corpus.contributor_label('Wiki Keeper', 'Daily digest', ''),
            'Wiki Keeper',
        )
        self.assertEqual(
            triage_corpus.contributor_label('Alex Example', 'Add an article', ''),
            'Alex Example',
        )
        self.assertEqual(
            triage_corpus.contributor_label(
                'Wiki Keeper',
                'Update resumes',
                'Co-authored-by: Career Bot <bot@example.com>',
            ),
            'Career Bot',
        )
        self.assertEqual(
            triage_corpus.contributor_label('Alex Example', 'Reviewed by Alex', ''),
            'Alex Example',
        )

    def test_daily_scan_groups_commits_gaps_and_carried_todos(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        import os
        import subprocess

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            posts = root / 'source/content/_posts'

            def write_post(rel_path, content):
                target = posts / rel_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding='utf-8')

            write_post(
                'Briefings/agent-wiki-focus-triage-2026-11-20.md',
                '---\ntitle: Agent Wiki Focus Triage 2026-11-20\nstatus: Current\n'
                'triage_report: true\ntriage_scope: corpus\ntags:\n  - Workflow\n---\n\n'
                '## Coverage\nBaseline.\n\n'
                '```triage-todos\n'
                '- id: alpha-deploy\n'
                '  state: open\n'
                '  opened: 2026-11-20\n'
                '  source: "Alpha Service Overview"\n'
                '  text: Deploy Alpha.\n'
                '- id: old-plan\n'
                '  state: open\n'
                '  opened: 2026-11-20\n'
                '  source: "Old Project Plan"\n'
                '  text: Close the old plan.\n'
                '- id: already\n'
                '  state: done\n'
                '  opened: 2026-11-01\n'
                '  closed: 2026-11-19\n'
                '  source: "Alpha Service Overview"\n'
                '  text: Already finished.\n'
                '```\n',
            )
            write_post(
                'Briefings/career-triage.md',
                '---\ntitle: Career Focus Triage\ntriage_report: true\ntriage_scope: career\n'
                'tags:\n  - Careers\n---\n\nScoped note.\n',
            )
            write_post(
                'Active Projects/Alpha Service/alpha-overview.md',
                '---\ntitle: Alpha Service Overview\nstatus: Merged; not deployed\ntags:\n  - Operations\n---\n\n'
                '## Next steps\nDeploy before 2026-12-10.\n\n'
                'See {% post_link "Missing Article" %} and [gone](../missing.md).\n',
            )
            write_post(
                'Active Projects/Old Project/old-plan.md',
                '---\ntitle: Old Project Plan\nstatus: Historical\ntags:\n  - Workflow\n---\n\nClosed.\n',
            )
            write_post(
                'Notes/only-note.md',
                '---\ntitle: Only Note\nstatus: Current\ntags:\n  - Workflow\n---\n\n'
                + ('word ' * 30) + '\n\nFIXME: fill this in.\n',
            )
            write_post(
                'Getting Started/start.md',
                '---\ntitle: Start Here\nstatus: Current\ntags:\n  - Workflow\n---\n\n'
                + ('guide ' * 200),
            )

            env = os.environ.copy()
            env.update({
                'GIT_AUTHOR_NAME': 'Wiki Keeper',
                'GIT_AUTHOR_EMAIL': 'keeper@example.com',
                'GIT_COMMITTER_NAME': 'Wiki Keeper',
                'GIT_COMMITTER_EMAIL': 'keeper@example.com',
                'GIT_AUTHOR_DATE': '2026-11-27T10:00:00-08:00',
                'GIT_COMMITTER_DATE': '2026-11-27T10:00:00-08:00',
            })
            subprocess.run(['git', 'init', '-b', 'main'], cwd=root, check=True, capture_output=True)
            subprocess.run(['git', 'add', '.'], cwd=root, check=True, capture_output=True, env=env)
            subprocess.run(
                ['git', 'commit', '-m', 'Add the Alpha page via Research Bot'],
                cwd=root, check=True, capture_output=True, env=env,
            )
            env.update({
                'GIT_AUTHOR_NAME': 'Alex Example',
                'GIT_AUTHOR_EMAIL': 'me@example.com',
                'GIT_COMMITTER_NAME': 'Alex Example',
                'GIT_COMMITTER_EMAIL': 'me@example.com',
                'GIT_AUTHOR_DATE': '2026-11-27T15:00:00-08:00',
                'GIT_COMMITTER_DATE': '2026-11-27T15:00:00-08:00',
            })
            alpha = posts / 'Active Projects/Alpha Service/alpha-overview.md'
            alpha.write_text(alpha.read_text(encoding='utf-8') + '\nEdited.\n', encoding='utf-8')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True, capture_output=True, env=env)
            subprocess.run(
                ['git', 'commit', '-m', 'Edit the Alpha page'],
                cwd=root, check=True, capture_output=True, env=env,
            )

            now = datetime(2026, 11, 27, 18, 0, tzinfo=ZoneInfo('America/Los_Angeles'))
            report = triage_corpus.scan_corpus(root, today=now.date(), now=now, recent_days=1, mode='daily')
            self.assertEqual(report['mode'], 'daily')
            self.assertEqual(report['totals']['by_lifecycle']['prior_triage'], 2)
            titles = {item['title'] for item in report['top_candidates']}
            self.assertNotIn('Agent Wiki Focus Triage 2026-11-20', titles)
            self.assertNotIn('Career Focus Triage', titles)

            groups = {group['contributor']: group for group in report['changes_24h']['groups']}
            self.assertIn('Research Bot', groups)
            self.assertIn('Alex Example', groups)
            research_pages = [page for commit in groups['Research Bot']['commits'] for page in commit['pages']]
            self.assertTrue(any(page['change'] == 'new' for page in research_pages))
            author_pages = [page for commit in groups['Alex Example']['commits'] for page in commit['pages']]
            self.assertTrue(any(page['change'] == 'edited' for page in author_pages))

            rollup = report['todo_rollup']
            self.assertEqual(rollup['previous_report']['title'], 'Agent Wiki Focus Triage 2026-11-20')
            self.assertEqual([item['id'] for item in rollup['still_open']], ['alpha-deploy'])
            self.assertEqual(rollup['done_since_previous'][0]['id'], 'old-plan')
            self.assertIn('inactive', rollup['done_since_previous'][0]['reason'])
            self.assertEqual([item['id'] for item in rollup['already_done']], ['already'])

            gaps = report['gaps']
            self.assertTrue(any(item['category'] == 'Notes' for item in gaps['thin_categories']))
            self.assertTrue(any(item['title'] == 'Only Note' for item in gaps['stubs']))
            self.assertTrue(any(item['marker'] == 'FIXME' and item['title'] == 'Only Note' for item in gaps['todo_markers']))
            self.assertTrue(any(item['target'] == 'Missing Article' for item in gaps['broken_internal_links']))
            self.assertTrue(any(item['kind'] == 'markdown' for item in gaps['broken_internal_links']))

            daily = triage_corpus.format_markdown(report, max_list=10)
            self.assertIn('# Agent Wiki Daily Digest Scan (2026-11-27)', daily)
            self.assertIn('Research Bot', daily)
            self.assertIn('alpha-deploy', daily)
            self.assertIn('old-plan', daily)
            self.assertNotIn('## Time-Sensitive Date', daily)

            import contextlib
            import io
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = triage_corpus.main(['--repo', str(root), '--format', 'markdown', '--mode', 'weekly', '--today', '2026-11-27'])
            self.assertEqual(code, 0)
            self.assertIn('# Agent Wiki Corpus Triage Scan (2026-11-27)', stdout.getvalue())
