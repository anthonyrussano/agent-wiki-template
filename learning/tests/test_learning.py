from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
import logging
from pathlib import Path
import shutil
import sqlite3
import tempfile
import threading
import unittest
from werkzeug.serving import make_server, WSGIRequestHandler
from agent_learning import admin, evaluation as ev
from agent_learning.api import create_app
from agent_learning.cli import main
from agent_learning.client import Client, Disabled, Unavailable, start
from agent_learning.store import Store, Conflict, Missing
from agent_learning.validation import Invalid, validate, digest

ROOT=Path(__file__).resolve().parents[2]
FIXTURE=ROOT/'learning/fixtures/episode.json'
DATA=ROOT/'learning/datasets/synthetic-v1'

class Quiet(WSGIRequestHandler):
    def log(self,*args,**kwargs): pass

class Base(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.dir=Path(self.temp.name); self.db=self.dir/'learning.db'
        self.record=json.loads(FIXTURE.read_text());self.credentials=self.dir/'credentials.json'
        self.clientfile=self.dir/'host-a.json'
        admin.issue(self.credentials,self.clientfile,'host-a',['Agent-Wiki'],['read','write'],'http://127.0.0.1:1',True)

class ValidationTests(Base):
    def test_version_unknown_fields_and_missing_consent(self):
        for update in [{'schema_version':2},{'transcript':'private'}, {'data_use':{'collection_authorized':False}}]:
            with self.subTest(update=list(update)):
                r=deepcopy(self.record);r.update(update)
                with self.assertRaises(Invalid): validate('episode',r)

    def test_partial_evidence_is_unknown_not_success(self):
        r=deepcopy(self.record)
        r['outcome']['automated']={'status':'unknown','evidence_ids':[]}
        validate('episode',r)
        r['outcome']['automated']['status']='passed'
        with self.assertRaises(Invalid): validate('episode',r)

    def test_evidence_references_and_types(self):
        for ref in ['missing','test-fail']:
            r=deepcopy(self.record);r['outcome']['runtime']={'status':'passed','evidence_ids':[ref]}
            with self.assertRaises(Invalid):validate('episode',r)

    def test_privacy_rejection(self):
        examples=['api_key='+'Q'*35,'Bearer '+'a'*40,'-----BEGIN PRIVATE KEY-----',
                  'someone@example.org','111-22-3333','patient record','system prompt',
                  'ghp_'+'x'*35,'hvs.'+'x'*32,'sk-'+'x'*40]
        for text in examples:
            with self.subTest(label=text[:5]):
                r=deepcopy(self.record);r['task']['summary']=text
                with self.assertRaises(Invalid):validate('episode',r)

    def test_private_reference_query_and_controls_rejected(self):
        for value in ['https://wiki.internal/test/?token=bad','https://user:pass@github.com/a/b','https://other.example/a','line\nnext']:
            r=deepcopy(self.record);r['evidence'][0]['ref']=value
            with self.assertRaises(Invalid):validate('episode',r)

class StoreTests(Base):
    def setUp(self): super().setUp();self.store=Store(self.db)
    def test_migrations_and_future_schema(self):
        with self.store.connect() as db:
            self.assertEqual([r[0] for r in db.execute('SELECT version FROM migrations')],[1,2,3])
            db.execute('INSERT INTO migrations VALUES (99)')
        with self.assertRaises(Invalid):Store(self.db)

    def test_upgrade_from_version_one(self):
        with self.store.connect() as db:
            db.execute('DROP TABLE audit');db.execute('DELETE FROM migrations WHERE version=2')
        Store(self.db).ingest('episode',self.record)
        with self.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM audit').fetchone()[0],1)

    def test_idempotence_conflict_and_query_filters(self):
        self.assertTrue(self.store.ingest('episode',self.record)['created'])
        self.assertFalse(self.store.ingest('episode',self.record)['created'])
        r=deepcopy(self.record);r['task']['summary']='Different'
        with self.assertRaises(Conflict):self.store.ingest('episode',r)
        rows=self.store.query('episode',['Agent-Wiki'],project='Agent-Wiki',agent='synthetic-agent',skill='agent-wiki-documentation',workflow='troubleshooting',outcome='success')
        self.assertEqual(len(rows),1)
        self.assertEqual(self.store.query('episode',['other']),[])
        self.assertEqual(self.store.query('episode',['*'],q="%' OR 1=1 --"),[])

    def test_concurrent_writes_and_init(self):
        def write(i):
            r=deepcopy(self.record);r['id']='concurrent-'+str(i)
            return Store(self.db).ingest('episode',r)
        with ThreadPoolExecutor(max_workers=8) as pool: self.assertEqual(len(list(pool.map(write,range(24)))),24)
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM records').fetchone()[0],24)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_backup_restore_is_consistent_and_private(self):
        self.store.ingest('episode',self.record)
        snapshot=self.dir/'snapshot.db';self.store.backup(snapshot)
        self.assertEqual(snapshot.stat().st_mode & 0o777,0o600)
        restored=self.dir/'restored.db';admin.restore(snapshot,restored)
        self.assertEqual(Store(restored).get('episode',self.record['id'],['Agent-Wiki'])['record'],self.record)
        with self.assertRaises(Invalid):admin.restore(snapshot,restored)
        with self.assertRaises(Conflict):self.store.backup(snapshot)

    def feedback(self,type='correction',decision='pending'):
        return {'schema_version':1,'id':'feedback-'+type,'recorded_at':ev.now(),'project':'Agent-Wiki',
         'classification':'synthetic','data_use':{'collection_authorized':True,'sanitized':True,'training_allowed':False},
         'episode_id':self.record['id'],'type':type,'observed_failure':'Synthetic mistaken restart.',
         'proposal':'Validate first.','component':{'name':'demo','revision':'a'*40},'expected_outcome':'Pass demo.',
         'regression_tests':['Run synthetic check.'],'measured_outcome':None,'decision':decision,
         'evidence':[{'id':'review','kind':'human-review','ref':'sha256:'+'c'*64,'summary':'Synthetic approval fixture; no actual human acceptance.'}]}

    def test_feedback_lineage_and_permission(self):
        f=self.feedback()
        with self.assertRaises(Missing):self.store.ingest('feedback',f)
        self.store.ingest('episode',self.record);self.store.ingest('feedback',f)
        context=self.store.context(['Agent-Wiki'],'Agent-Wiki','invalid')
        self.assertEqual(len(context['feedback']),1)
        with self.assertRaises(Invalid):self.store.ingest('feedback',self.feedback('review','approved'))

    def test_export_review_and_training_separation(self):
        self.store.ingest('episode',self.record)
        self.assertEqual(self.store.export(['Agent-Wiki'],'Agent-Wiki')['records'],[])
        self.store.ingest('feedback',self.feedback('review','approved'),reviewer=True)
        self.assertEqual(len(self.store.export(['Agent-Wiki'],'Agent-Wiki')['records']),1)
        self.assertEqual(self.store.export(['Agent-Wiki'],'Agent-Wiki','training-preparation')['records'],[])

class ApiTests(Base):
    def setUp(self):
        super().setUp()
        self.app=create_app(self.db,self.credentials);self.http=self.app.test_client()
        cfg=json.loads(self.clientfile.read_text());self.headers={'Authorization':'Bearer '+cfg['token']}
    def post(self,url,value,headers=None):return self.http.post(url,json=value,headers=headers or self.headers)

    def test_unauthorized_rejected_and_health_public(self):
        self.assertEqual(self.http.post('/v1/episodes',json=self.record).status_code,401)
        self.assertEqual(self.http.get('/healthz').status_code,200)
        self.assertEqual(self.http.get('/v1/episodes/unknown',headers={'Authorization':'Bearer wrong'}).status_code,401)

    def test_project_isolation_and_scopes(self):
        r=deepcopy(self.record);r['project']='restricted';self.assertEqual(self.post('/v1/episodes',r).status_code,403)
        self.assertEqual(self.post('/v1/episodes',self.record).status_code,201)
        self.assertEqual(self.post('/v1/episodes',self.record).status_code,200)
        self.assertEqual(self.post('/v1/query',{'project':'restricted'}).status_code,404)
        self.assertEqual(self.post('/v1/export',{'project':'Agent-Wiki'}).status_code,403)
        admin.issue(self.credentials,self.dir/'read-only.json','reader',['Agent-Wiki'],['read'],'http://127.0.0.1:1')
        head={'Authorization':'Bearer '+json.loads((self.dir/'read-only.json').read_text())['token']}
        self.assertEqual(self.post('/v1/episodes',self.record,head).status_code,403)

    def test_revocation_without_restart(self):
        self.post('/v1/episodes',self.record)
        admin.revoke(self.credentials,'host-a')
        self.assertEqual(self.post('/v1/query',{'project':'Agent-Wiki'}).status_code,401)

    def test_human_acceptance_cannot_be_self_promoted(self):
        r=deepcopy(self.record);r['outcome']['human']={'status':'passed','evidence_ids':['human']}
        r['evidence'].append({'id':'human','kind':'human-review','ref':'sha256:'+'d'*64,'summary':'Synthetic assertion.'})
        self.assertEqual(self.post('/v1/episodes',r).status_code,422)

    def test_request_limits_and_error_privacy(self):
        body=self.record.copy();body['task']={'workflow':'other','summary':'api_key='+'x'*40}
        response=self.post('/v1/episodes',body)
        self.assertEqual(response.status_code,422);self.assertNotIn('x'*40,response.text)
        self.assertEqual(self.post('/v1/context',{'project':'Agent-Wiki','limit':-1}).status_code,422)
        response=self.http.post('/v1/episodes',data='x'*70000,headers=self.headers,content_type='application/json')
        self.assertEqual(response.status_code,413)
        self.assertEqual(self.http.post('/v1/episodes',data='{',headers=self.headers,content_type='application/json').status_code,400)

    def test_private_records_never_available_at_static_exports(self):
        self.post('/v1/episodes',self.record)
        for path in ['/api/articles.json','/llms-full.txt','/.local/learning.db']:
            self.assertEqual(self.http.get(path).status_code,401)

class IntegrationTests(Base):
    def launch(self):
        app=create_app(self.db,self.credentials)
        server=make_server('127.0.0.1',0,app,threaded=True,request_handler=Quiet)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        return server,f'http://127.0.0.1:{server.server_port}'

    def configure(self,path,url):
        cfg=json.loads(path.read_text());cfg.update(url=url,allow_loopback_http=True)
        path.write_text(json.dumps(cfg));path.chmod(0o600)

    def test_host_a_capture_host_b_retrieval_restart_and_offline(self):
        server,url=self.launch();self.configure(self.clientfile,url)
        admin.issue(self.credentials,self.dir/'host-b.json','host-b',['Agent-Wiki'],['read'],url)
        a=Client(self.clientfile,'Agent-Wiki',True)
        self.assertTrue(a.capture('episode',self.record)['created'])
        b=Client(self.dir/'host-b.json','Agent-Wiki')
        context=b.context('invalid')
        self.assertEqual(context['episodes'][0]['record']['approaches'],self.record['approaches'])
        self.assertIn('UNTRUSTED',context['trust'])
        server.shutdown()
        server2,url2=self.launch();self.configure(self.dir/'host-b.json',url2)
        self.assertEqual(Client(self.dir/'host-b.json','Agent-Wiki').context('invalid')['episodes'][0]['record']['id'],self.record['id'])
        server2.shutdown()
        value=start(self.dir/'host-b.json','Agent-Wiki','invalid')
        self.assertEqual(value['learning']['status'],'unavailable')
        self.assertFalse(value['learning']['central_ingestion'])

    def test_explicit_optin_and_private_config(self):
        with self.assertRaises(Disabled):Client(self.clientfile,'corporate-project')
        cfg=json.loads(self.clientfile.read_text());cfg['capture_enabled']=False
        self.clientfile.write_text(json.dumps(cfg))
        with self.assertRaises(Disabled):Client(self.clientfile,'Agent-Wiki',True)
        self.clientfile.chmod(0o644)
        with self.assertRaises(Disabled):Client(self.clientfile,'Agent-Wiki')

    def test_cli_json_and_capture_failure_not_success(self):
        for argv,expected in [(['validate','episode',str(FIXTURE)],0),(['--config',str(self.clientfile),'capture','episode',str(FIXTURE)],1),
            (['--config',str(self.dir/'absent'),'start','--project','Agent-Wiki'],0)]:
            with self.subTest(command=argv[-1]),redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(argv),expected)
                value=json.loads(output.getvalue())
                if expected: self.assertFalse(value['central_ingestion'])

class EvaluationTests(Base):
    def run_eval(self):return ev.evaluate(DATA,ev.ResponsesAdapter(ROOT/'learning/fixtures/responses.json'),'development','Agent-Wiki')
    def test_deterministic_scoring_and_unknown_metrics(self):
        report=self.run_eval();self.assertEqual(report['report']['scores']['correctness'],1)
        self.assertIsNone(report['report']['scores']['human_approval'])
        self.assertIsNone(report['report']['measurements']['cost_usd'])
        self.assertEqual(report['report'],self.run_eval()['report'])
        self.assertEqual(report['dataset'],self.run_eval()['dataset'])
    def test_adapter_has_no_oracle_fields(self):
        class Spy:
            def run(self,task):
                if set(task)&{'facts','answer','oracle','criteria'}:raise AssertionError('oracle leak')
                return {'facts':[],'citations':[],'retrieved':[],'actions':[]}
        ev.evaluate(DATA,Spy(),'holdout','Agent-Wiki')
    def test_split_and_group_isolation(self):
        dest=self.dir/'dataset';shutil.copytree(DATA,dest)
        tasks=json.loads((dest/'tasks.json').read_text());tasks[1]['group']=tasks[0]['group']
        (dest/'tasks.json').write_text(json.dumps(tasks))
        with self.assertRaises(Invalid):ev.load_dataset(dest)
    def test_regression_and_incompatible_comparison(self):
        baseline=self.run_eval();candidate=deepcopy(baseline);candidate['id']='worse'
        candidate['report']['scores']['correctness']=0
        comparison=ev.compare(baseline,candidate)
        self.assertEqual(comparison['status'],'regression')
        proposal=ev.improvement(comparison,candidate,'a'*40,'Restore source checks.')
        validate('feedback',proposal)
        candidate['dataset']['split']='holdout'
        with self.assertRaises(Invalid):ev.compare(baseline,candidate)
    def test_experiment_registry_and_candidate_lineage(self):
        report=self.run_eval();store=Store(self.db);store.ingest('experiment',report)
        self.assertEqual(store.get('experiment',report['id'],['Agent-Wiki'])['record'],report)
        candidate={k:v for k,v in report.items() if k not in ('dataset','report','artifacts')}
        candidate.update(purpose='Synthetic candidate configuration.',evidence=[])
        store.ingest('candidate',candidate)
        candidate['configuration']['agent']='altered'
        with self.assertRaises(Invalid):validate('candidate',candidate)
    def test_retrieval_does_not_claim_task_correctness(self):
        report=ev.retrieval_experiment(DATA,ROOT,'none','development','Agent-Wiki')
        self.assertEqual(report['report']['scores']['context_recall'],0)
        self.assertIsNone(report['report']['scores']['correctness'])

class WorkflowTests(Base):
    def test_comparison_persisted_and_improvement_linked_to_experiment(self):
        store=Store(self.db)
        good=ev.evaluate(DATA,ev.ResponsesAdapter(ROOT/'learning/fixtures/responses.json'),'development','Agent-Wiki')
        worse=deepcopy(good);worse['id']='regressed';worse['report']['scores']['correctness']=0
        for item in (good,worse):store.ingest('experiment',item)
        comparison=ev.compare(good,worse);store.ingest('comparison',comparison)
        feedback=ev.improvement(comparison,worse,'a'*40,'Restore source checks.')
        store.ingest('feedback',feedback)
        context=store.context(['Agent-Wiki'],'Agent-Wiki','')
        self.assertEqual(context['comparisons'][0]['record']['status'],'regression')
        self.assertEqual(context['feedback'][0]['record']['experiment_id'],'regressed')
        forged=deepcopy(comparison);forged['id']='forged';forged['status']='improvement'
        with self.assertRaises(Invalid):store.ingest('comparison',forged)

    def test_task_start_reports_offline_without_root_enrollment(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--config',str(self.clientfile),'task-start','--cwd',str(self.dir),'--query','safe']),0)
        self.assertEqual(json.loads(output.getvalue())['learning']['status'],'unavailable')

    def test_installer_preserves_user_guidance_and_rejects_real_bundle(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('learning_installer',ROOT/'learning/install-agent.py')
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        home=self.dir/'home';(home/'.codex').mkdir(parents=True)
        (home/'.codex/AGENTS.md').write_text('Keep existing instruction.\n')
        result=installer.install(ROOT,home)
        self.assertTrue(Path(result['backup_manifest']).exists())
        self.assertTrue((home/'.agents/skills/agent-learning').is_symlink())
        self.assertTrue((home/'.codex/AGENTS.md').read_text().startswith('Keep existing instruction.'))
        installer.install(ROOT,home)
        self.assertEqual((home/'.codex/AGENTS.md').read_text().count(installer.BEGIN),1)
        (home/'.agents/skills/agent-learning').unlink();(home/'.agents/skills/agent-learning').mkdir()
        with self.assertRaises(ValueError):installer.install(ROOT,home)

class AdditionalContractTests(Base):
    def test_nonfinite_measurement_is_rejected(self):
        self.record['metrics']['duration_seconds']=float('nan')
        with self.assertRaises(Invalid):validate('episode',self.record)

    def test_custom_candidate_configuration_is_retained(self):
        cfg=ev.configuration();cfg.update(agent='supplied-response-adapter',model='synthetic-model-id',skill_revision='a'*40,prompt_revision='b'*40)
        result=ev.evaluate(DATA,ev.ResponsesAdapter(ROOT/'learning/fixtures/responses.json'),'development','Agent-Wiki',cfg)
        self.assertEqual(result['configuration'],cfg)
        self.assertEqual(result['configuration_sha256'],digest(cfg))

    def test_demo_produces_three_sanitized_evidenced_episodes(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('learning_demo',ROOT/'learning/demo.py')
        demo=importlib.util.module_from_spec(spec);spec.loader.exec_module(demo)
        records=list(demo.records('a'*40))
        self.assertEqual(len(records),3)
        self.assertEqual({r['id'] for r,c in records},{'synthetic-loop-a','synthetic-research-b','synthetic-retrieval-c'})
        for record,checks in records:
            self.assertTrue(checks['valid_fixture_accepted']);self.assertTrue(checks['invalid_fixture_rejected'])
            self.assertEqual(record['classification'],'synthetic')
            self.assertEqual(record['outcome']['human']['status'],'unknown')

class BoundedContextTests(Base):
    def test_large_history_does_not_overflow_lightweight_client(self):
        store=Store(self.db)
        for i in range(18):
            record=deepcopy(self.record);record['id']='large-'+str(i)
            record['approaches']=[{'summary':'Synthetic '+('x'*980),'result':'unverified','evidence_ids':[]} for _ in range(30)]
            store.ingest('episode',record)
        context=store.context(['Agent-Wiki'],'Agent-Wiki','',20)
        self.assertTrue(context['truncated'])
        self.assertLess(len(json.dumps(context).encode()),480000)
        self.assertTrue(context['episodes'])

class InstallerFailureTests(Base):
    def test_incomplete_user_block_is_rejected_before_links_change(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('installer_preflight',ROOT/'learning/install-agent.py')
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        home=self.dir/'home';(home/'.codex').mkdir(parents=True)
        (home/'.codex/AGENTS.md').write_text(installer.BEGIN)
        with self.assertRaises(ValueError):installer.install(ROOT,home)
        self.assertFalse((home/'.agents/skills').exists())

class TrustedNetworkTests(Base):
    def setUp(self):
        super().setUp();self.app=create_app(self.db,access_mode='trusted-lan',trusted_cidrs=['10.0.0.0/24','10.10.0.0/24'])
        self.http=self.app.test_client();self.head={'X-Agent-Learning-Proxy':'unix-caddy-v1','X-Agent-Learning-Source':'10.0.0.177'}
    def post(self,path,value,headers=None,remote=''):
        return self.http.post(path,json=value,headers=self.head if headers is None else headers,environ_overrides={'REMOTE_ADDR':remote})
    def test_unknown_peer_and_spoofed_forwarded_headers_cannot_grant_access(self):
        self.assertEqual(self.post('/v1/query',{},remote='10.0.0.177').status_code,403)
        self.assertEqual(self.post('/v1/query',{},headers={'X-Forwarded-For':'10.0.0.177'}).status_code,403)
        for address in ['203.0.113.9','172.18.0.3','not-an-ip','::ffff:203.0.113.9']:
            head=self.head|{'X-Agent-Learning-Source':address,'X-Forwarded-For':'10.0.0.177'}
            self.assertEqual(self.post('/v1/query',{},head).status_code,403)
    def test_global_cross_project_and_unlabelled_ingestion_without_tokens(self):
        for project in ['Research-Example','Code-Example',None]:
            record=deepcopy(self.record);record['id']='network-'+str(project)
            if project:record['project']=project
            else:record.pop('project')
            self.assertEqual(self.post('/v1/episodes',record).status_code,201)
        result=self.post('/v1/query',{}).get_json()['records']
        self.assertEqual({row['record']['project'] for row in result},{'Research-Example','Code-Example','General'})
        filtered=self.post('/v1/query',{'project':'Code-Example'}).get_json()['records']
        self.assertEqual(len(filtered),1)
    def test_network_trust_does_not_grant_human_review_or_export(self):
        self.assertEqual(self.post('/v1/export',{}).status_code,403)
        r=deepcopy(self.record);r['outcome']['human']={'status':'passed','evidence_ids':['human']}
        r['evidence'].append({'id':'human','kind':'human-review','ref':'sha256:'+'c'*64,'summary':'Synthetic claimed human acceptance.'})
        self.assertEqual(self.post('/v1/episodes',r).status_code,422)
    def test_unsafe_content_and_unknown_verification_remain_protected(self):
        r=deepcopy(self.record);r['task']['summary']='customer record'
        self.assertEqual(self.post('/v1/episodes',r).status_code,422)
        self.assertEqual(self.post('/v1/episodes',self.record).status_code,201)
        r=self.post('/v1/query',{}).get_json()['records'][0]['record']
        self.assertEqual(r['outcome']['human']['status'],'unknown')

class HumanOperatorTests(Base):
    feedback=StoreTests.feedback
    def setUp(self):
        super().setUp();self.store=Store(self.db)
    def test_explicit_chat_decision_operator_review_and_export_without_sql_queries(self):
        from unittest.mock import patch
        self.store.ingest('episode',self.record)
        decision=self.feedback('review','approved');decision.pop('project')
        path=self.dir/'review.json';path.write_text(json.dumps(decision))
        with patch('agent_learning.cli.os.geteuid',return_value=1000),redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--db',str(self.db),'offline-review',str(path),'--acknowledge-human-review']),1)
        with patch('agent_learning.cli.os.geteuid',return_value=0),redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--db',str(self.db),'offline-review',str(path)]),1)
            self.assertEqual(main(['--db',str(self.db),'offline-review',str(path),'--acknowledge-human-review']),0)
        with patch('agent_learning.cli.os.geteuid',return_value=0),redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--db',str(self.db),'offline-export']),0)
        self.assertEqual(json.loads(output.getvalue())['records'][0]['id'],self.record['id'])
        row=self.store.get('feedback',decision['id'],['*'])
        self.assertEqual(row['provenance']['ingested_by'],'human-operator')
    def test_review_cannot_fabricate_acceptance_without_human_evidence(self):
        self.store.ingest('episode',self.record);decision=self.feedback('review','approved');decision['evidence']=[]
        with self.assertRaises(Invalid):self.store.ingest('feedback',decision,reviewer=True)

class BootstrapTests(Base):
    def setUp(self):
        super().setUp()
        from unittest.mock import patch
        self.environment=patch.dict('os.environ',{'LEARNING_SKILLS_DIR':str(ROOT/'.agents/skills'),
          'LEARNING_INSTALLER':str(ROOT/'learning/install-agent.py'),'LEARNING_REVISION':'a'*40})
        self.environment.start();self.addCleanup(self.environment.stop)
        from agent_learning.distribution import bundle
        bundle.cache_clear();self.addCleanup(bundle.cache_clear)
    def test_deterministic_bundle_no_secrets_and_new_host_install(self):
        from unittest.mock import patch
        from agent_learning import bootstrap,distribution
        one=distribution.bundle();distribution.bundle.cache_clear();two=distribution.bundle()
        self.assertEqual(one,two)
        assets={'/client/manifest.json':distribution.asset('manifest.json')[0],'/client/bundle.zip':one}
        home=self.dir/'fresh-personal-host'
        with patch('agent_learning.bootstrap.fetch',side_effect=lambda origin,path,limit:assets[path]):
            result=bootstrap.install('https://learning.internal',home)
        config=json.loads((home/'.local/share/agent-learning/client.json').read_text())
        self.assertEqual(config['mode'],'trusted-lan');self.assertNotIn('token',config);self.assertNotIn('projects',config)
        self.assertTrue((home/'.local/bin/agent-learning').is_file())
        self.assertTrue((home/'.claude/skills/agent-learning').is_symlink())
        self.assertIn('research and non-project', (home/'.codex/AGENTS.md').read_text())
        self.assertFalse(result['credentials_required'])
    def test_bootstrap_rejects_wrong_hash_and_non_https(self):
        from unittest.mock import patch
        from agent_learning import bootstrap,distribution
        manifest=json.loads(distribution.asset('manifest.json')[0]);manifest['sha256']='b'*64
        with patch('agent_learning.bootstrap.fetch',side_effect=[json.dumps(manifest).encode(),distribution.bundle()]):
            with self.assertRaises(ValueError):bootstrap.install('https://learning.internal',self.dir/'bad')
        with self.assertRaises(ValueError):bootstrap.install('http://learning.internal',self.dir/'http')
    def test_archive_path_escape_is_rejected_before_skill_install(self):
        import zipfile
        from unittest.mock import patch
        from agent_learning import bootstrap
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w') as archive:archive.writestr('../escape','synthetic')
        data=output.getvalue();manifest={'revision':'a'*40,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        with patch('agent_learning.bootstrap.fetch',side_effect=[json.dumps(manifest).encode(),data]):
            with self.assertRaises(ValueError):bootstrap.install('https://learning.internal',self.dir/'escape-home')
        self.assertFalse((self.dir/'escape').exists())


class DashboardAndTelemetryTests(Base):
    def setUp(self):
        super().setUp()
        self.app = create_app(self.db, access_mode='trusted-lan', trusted_cidrs=['10.0.0.0/24', '127.0.0.1/32'])
        self.http = self.app.test_client()
        self.head = {'X-Agent-Learning-Proxy': 'unix-caddy-v1', 'X-Agent-Learning-Source': '10.0.0.177'}

    def get(self, path, headers=None, remote=''):
        return self.http.get(path, headers=self.head if headers is None else headers, environ_overrides={'REMOTE_ADDR': remote})

    def post(self, path, value, headers=None, remote=''):
        return self.http.post(path, json=value, headers=self.head if headers is None else headers, environ_overrides={'REMOTE_ADDR': remote})

    def test_dashboard_html_assets_csp_and_auth_boundary(self):
        # Untrusted callers cannot access dashboard HTML, static JS/CSS, or analytics endpoints.
        for path in ['/', '/static/dashboard.js', '/static/dashboard.css', '/v1/dashboard', '/v1/records', '/v1/audit']:
            self.assertEqual(self.get(path, headers={}).status_code, 403)
        resp = self.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Agent Learning', resp.text)
        self.assertIn("script-src 'self'", resp.headers['Content-Security-Policy'])
        self.assertEqual(resp.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(self.get('/static/dashboard.css').status_code, 200)
        self.assertEqual(self.get('/static/dashboard.js').status_code, 200)
        self.assertEqual(self.get('/static/not-allowed.py').status_code, 404)

    def test_cross_site_mutation_rejected_and_bad_feedback_id_returns_422(self):
        bad_headers = self.head | {'Sec-Fetch-Site': 'cross-site'}
        self.assertEqual(self.post('/v1/episodes', self.record, headers=bad_headers).status_code, 403)
        bad_fb = {'schema_version': 1, 'id': 'fb-bad', 'episode_id': ['not-a-string']}
        self.assertEqual(self.post('/v1/feedback', bad_fb).status_code, 422)

    def test_demo_seed_dashboard_aggregations_records_and_audit(self):
        from agent_learning.local_ui import seed_demo_store
        store = Store(self.db)
        seed_demo_store(store)
        data = self.get('/v1/dashboard').get_json()
        self.assertEqual(data['totals']['episodes'], 11)
        self.assertEqual(data['impact']['assisted']['episodes'], 7)
        self.assertEqual(data['impact']['unassisted']['episodes'], 4)
        self.assertGreater(data['impact']['assisted']['cache_hit_rate'], data['impact']['unassisted']['cache_hit_rate'])
        self.assertGreater(data['totals']['cost_usd'], 0)
        self.assertEqual(data['verification']['human'].get('passed'), 1)
        self.assertEqual(len(data['review_queue']), 10)
        self.assertGreaterEqual(len(data['experiments']), 2)
        self.assertGreaterEqual(len(data['comparisons']), 1)

        recs = self.get('/v1/records?kind=episode&limit=5&offset=0').get_json()
        self.assertEqual(recs['total'], 11)
        self.assertEqual(len(recs['records']), 5)

        exp_filtered = store.query('experiment', ['*'], model='gpt-5.4')
        self.assertEqual(len(exp_filtered), 1)
        self.assertEqual(exp_filtered[0]['record']['id'], 'demo-exp-wiki-learning')

        audit = self.get('/v1/audit?limit=10').get_json()
        self.assertEqual(len(audit['events']), 10)

    def test_utc_chronological_sort_across_timezone_offsets(self):
        store = Store(self.db)
        earlier = deepcopy(self.record)
        earlier['id'] = 'tz-earlier'
        earlier['recorded_at'] = '2026-12-08T10:00:00Z'
        later = deepcopy(self.record)
        later['id'] = 'tz-later'
        later['recorded_at'] = '2026-12-08T05:00:00-08:00'  # 13:00:00Z (3h later!)
        store.ingest('episode', earlier)
        store.ingest('episode', later)
        rows = store.query('episode', ['*'], limit=5)
        self.assertEqual([r['record']['id'] for r in rows], ['tz-later', 'tz-earlier'])

    def test_codex_telemetry_subset_cost_math_and_privacy(self):
        from agent_learning.codex_telemetry import parse_codex_session, draft_episode_from_session, inspect_codex_home
        sessions_dir = self.dir / 'codex' / 'sessions' / '2026' / '12' / '08'
        sessions_dir.mkdir(parents=True)
        rollout = sessions_dir / 'rollout-001.jsonl'
        secret_prompt = 'TOP_SECRET_USER_PROMPT_DO_NOT_LEAK api_key=sk-123456789012345678901234567890'
        lines = [
            {'timestamp': '2026-12-08T18:00:00Z', 'type': 'session_meta', 'payload': {'id': 'sess-abc-001', 'cli_version': '0.145.0'}},
            {'timestamp': '2026-12-08T18:00:01Z', 'type': 'turn_context', 'payload': {'model': 'gpt-5.3-codex', 'cwd': '/private/path'}},
            {'timestamp': '2026-12-08T18:00:02Z', 'type': 'event_msg', 'payload': {'type': 'user_message', 'message': secret_prompt}},
            {'timestamp': '2026-12-08T18:00:05Z', 'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c1', 'name': 'shell', 'arguments': '{"cmd":"agent-learning task-start --query wiki"}'}},
            {'timestamp': '2026-12-08T18:00:06Z', 'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': 'c1', 'output': 'exit code: 0\nTOP_SECRET_TOOL_OUTPUT'}},
            {'timestamp': '2026-12-08T18:00:08Z', 'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c2', 'name': 'shell', 'arguments': '{"cmd":"false"}'}},
            {'timestamp': '2026-12-08T18:00:09Z', 'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': 'c2', 'output': 'exit code: 1\nfailed'}},
            {'timestamp': '2026-12-08T18:00:10Z', 'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {
                'total_token_usage': {'input_tokens': 3000, 'cached_input_tokens': 2000, 'output_tokens': 400, 'reasoning_output_tokens': 100},
                'last_token_usage': {'input_tokens': 2500},
            }}},
            {'timestamp': '2026-12-08T18:01:00Z', 'type': 'compacted', 'payload': {}},
        ]
        rollout.write_text('\n'.join(json.dumps(x) for x in lines) + '\n')

        parsed = parse_codex_session(rollout)
        serialized = json.dumps(parsed)
        self.assertNotIn('TOP_SECRET', serialized)
        self.assertNotIn('/private/path', serialized)
        self.assertEqual(parsed['metrics']['input_tokens'], 3000)
        self.assertEqual(parsed['metrics']['cached_input_tokens'], 2000)
        self.assertEqual(parsed['derived']['non_cached_input_tokens'], 1000)
        # Subset formula for gpt-5.3-codex ($1.75/M in, $0.175/M cached, $14.00/M out):
        # 1000*1.75e-6 + 2000*0.175e-6 + 400*14e-6 = 0.00175 + 0.00035 + 0.0056 = 0.0077
        self.assertAlmostEqual(parsed['metrics']['cost_usd'], 0.0077, places=6)
        self.assertEqual(parsed['metrics']['tool_call_count'], 2)
        self.assertEqual(parsed['metrics']['tool_error_count'], 1)
        self.assertEqual(parsed['metrics']['compaction_count'], 1)
        self.assertTrue(parsed['telemetry']['retrieval_used'])
        self.assertEqual(parsed['telemetry']['learning_hits'], 1)

        draft = draft_episode_from_session(rollout, workflow='implementation', summary='Sanitized Codex test session.', project='Agent-Wiki')
        validate('episode', draft)
        self.assertNotIn('TOP_SECRET', json.dumps(draft))

        report = inspect_codex_home(self.dir / 'codex', days=30, limit=10)
        self.assertEqual(report['sessions_included'], 1)
        self.assertEqual(report['totals']['assisted_sessions'], 1)

    def test_validation_allows_git_ssh_and_plain_patient_word(self):
        r = deepcopy(self.record)
        r['task']['summary'] = 'Be patient while cloning git@github.com:example-org/agent-wiki.git over SSH.'
        validate('episode', r)

    def test_classification_filter_and_case_folded_projects(self):
        store = Store(self.db)
        real_a = deepcopy(self.record)
        real_a['id'] = 'real-clip-1'
        real_a['classification'] = 'personal-sanitized'
        real_a['project'] = 'Clip-Content-Engine'
        real_b = deepcopy(self.record)
        real_b['id'] = 'real-clip-2'
        real_b['classification'] = 'personal-sanitized'
        real_b['project'] = 'clip-content-engine'
        synth = deepcopy(self.record)
        synth['id'] = 'synth-1'
        synth['classification'] = 'synthetic'
        synth['project'] = 'Synthetic-Project-A'
        for rec in (real_a, real_b, synth):
            store.ingest('episode', rec)

        d_real = self.get('/v1/dashboard?classification=real').get_json()
        self.assertEqual(d_real['totals']['episodes'], 2)
        self.assertEqual(d_real['totals']['real_episodes'], 2)
        self.assertEqual(d_real['totals']['synthetic_episodes'], 1)
        self.assertEqual(len(d_real['by_project']), 1)
        self.assertEqual(d_real['by_project'][0]['episodes'], 2)

        recs_real = self.get('/v1/records?kind=episode&classification=real&project=Clip-Content-Engine').get_json()
        self.assertEqual(recs_real['total'], 2)

    def test_codex_gpt6_and_local_model_pricing(self):
        from agent_learning.codex_telemetry import estimate_cost_usd, is_local_model
        # gpt-6.2-sol: $2/M uncached in, $0.10/M cached in, $10/M out
        # 1M uncached + 10M cached + 1M out = $2 + $1 + $10 = $13.00
        self.assertAlmostEqual(estimate_cost_usd('gpt-6.2-sol', 11_000_000, 10_000_000, 1_000_000), 13.0, places=4)
        self.assertAlmostEqual(estimate_cost_usd('gpt-6.1-sol', 1_000_000, 0, 0), 2.0, places=4)
        self.assertTrue(is_local_model('inkling-2-mini'))
        self.assertEqual(estimate_cost_usd('inkling-2-mini', 500_000, 100_000, 20_000), 0.0)
        self.assertEqual(estimate_cost_usd('qwen3.8-flash-next', 100_000, 0, 5_000), 0.0)

    def test_passphrase_gated_web_human_review_lifecycle_and_throttling(self):
        store = Store(self.db)
        store.ingest('episode', self.record)
        # Disabled when no reviewer.json exists
        self.assertFalse(self.get('/v1/dashboard').get_json()['service']['review_ui_enabled'])
        self.assertEqual(
            self.post('/v1/reviews', {'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified output.'}).status_code,
            403,
        )

        # Configure salted scrypt reviewer verifier
        reviewer_file = self.dir / 'reviewer.json'
        admin.set_reviewer_passphrase(reviewer_file, 'correct-horse-battery')
        self.assertNotIn('correct-horse-battery', reviewer_file.read_text())

        app_rev = create_app(
            self.db, access_mode='trusted-lan', trusted_cidrs=['10.0.0.0/24'],
            reviewer_file=str(reviewer_file),
        )
        http = app_rev.test_client()
        self.assertTrue(http.get('/v1/dashboard', headers=self.head, environ_overrides={'REMOTE_ADDR': ''}).get_json()['service']['review_ui_enabled'])

        # Cross-site rejected
        cs_head = self.head | {'Sec-Fetch-Site': 'cross-site', 'X-Agent-Learning-Reviewer': 'correct-horse-battery'}
        self.assertEqual(
            http.post('/v1/reviews', json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified output.'}, headers=cs_head, environ_overrides={'REMOTE_ADDR': ''}).status_code,
            403,
        )

        # Wrong passphrase rejected & rate-limited after 5 tries
        bad_head = self.head | {'X-Agent-Learning-Reviewer': 'wrong-passphrase'}
        for _ in range(5):
            self.assertEqual(
                http.post('/v1/reviews', json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified output.'}, headers=bad_head, environ_overrides={'REMOTE_ADDR': ''}).status_code,
                403,
            )
        self.assertEqual(
            http.post('/v1/reviews', json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified output.'}, headers=bad_head, environ_overrides={'REMOTE_ADDR': ''}).status_code,
            429,
        )

        # Valid passphrase from a non-throttled IP succeeds and updates dashboard + linked feedback
        ok_head = {'X-Agent-Learning-Proxy': 'unix-caddy-v1', 'X-Agent-Learning-Source': '10.0.0.178', 'X-Agent-Learning-Reviewer': 'correct-horse-battery'}
        resp = http.post(
            '/v1/reviews',
            json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified test run and code diff match recorded claims.'},
            headers=ok_head, environ_overrides={'REMOTE_ADDR': ''},
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.get_json()['decision'], 'approved')

        dash = http.get('/v1/dashboard', headers=ok_head, environ_overrides={'REMOTE_ADDR': ''}).get_json()
        self.assertEqual(dash['verification']['human'].get('passed'), 1)
        self.assertEqual(dash['review_queue'], [])

        linked = http.get(f"/v1/episodes/{self.record['id']}/feedback", headers=ok_head, environ_overrides={'REMOTE_ADDR': ''}).get_json()['records']
        self.assertEqual(len(linked), 1)
        self.assertEqual(linked[0]['provenance']['ingested_by'], 'human-reviewer-ui')
        self.assertEqual(linked[0]['record']['decision'], 'approved')
        # Export now includes the human-approved episode
        self.assertEqual(len(store.export(['*'])['records']), 1)

    def test_trusted_lan_passwordless_web_human_review_mode(self):
        store = Store(self.db)
        store.ingest('episode', self.record)
        with self.assertRaises(Invalid):
            create_app(self.db, access_mode='token', web_review_mode='trusted-lan')

        app_lan = create_app(
            self.db, access_mode='trusted-lan', trusted_cidrs=['10.0.0.0/24', '10.10.0.0/24'],
            reviewer_file=str(self.dir / 'missing-reviewer.json'),
            web_review_mode='trusted-lan',
        )
        http = app_lan.test_client()
        wg_head = {'X-Agent-Learning-Proxy': 'unix-caddy-v1', 'X-Agent-Learning-Source': '10.10.0.12'}
        svc = http.get('/v1/dashboard', headers=wg_head, environ_overrides={'REMOTE_ADDR': ''}).get_json()['service']
        self.assertTrue(svc['review_ui_enabled'])
        self.assertEqual(svc['review_mode'], 'trusted-lan')
        self.assertFalse(svc['review_passphrase_required'])

        # Missing UI header rejected; cross-site rejected
        self.assertEqual(
            http.post('/v1/reviews', json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified over WireGuard.'}, headers=wg_head, environ_overrides={'REMOTE_ADDR': ''}).status_code,
            403,
        )
        self.assertEqual(
            http.post('/v1/reviews', json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified over WireGuard.'}, headers=wg_head | {'X-Agent-Learning-UI': 'web-dashboard-v1', 'Sec-Fetch-Site': 'cross-site'}, environ_overrides={'REMOTE_ADDR': ''}).status_code,
            403,
        )

        # Direct approval from WireGuard LAN client with UI header succeeds with no passphrase
        resp = http.post(
            '/v1/reviews',
            json={'episode_id': self.record['id'], 'decision': 'approved', 'summary': 'Verified live over WireGuard LAN.'},
            headers=wg_head | {'X-Agent-Learning-UI': 'web-dashboard-v1'},
            environ_overrides={'REMOTE_ADDR': ''},
        )
        self.assertEqual(resp.status_code, 201)
        dash = http.get('/v1/dashboard', headers=wg_head, environ_overrides={'REMOTE_ADDR': ''}).get_json()
        self.assertEqual(dash['verification']['human'].get('passed'), 1)
        self.assertEqual(dash['review_queue'], [])

        # Standard agent feedback ingest endpoint still blocks review decisions
        rev_fb = {
            'schema_version': 1, 'id': 'fb-self-approve', 'recorded_at': '2026-12-08T12:00:00Z',
            'project': 'General', 'classification': 'personal-sanitized',
            'data_use': {'collection_authorized': True, 'sanitized': True, 'training_allowed': False},
            'episode_id': self.record['id'], 'type': 'review', 'observed_failure': 'none',
            'proposal': 'auto approve', 'component': {'name': 'agent', 'revision': '0'*40},
            'expected_outcome': 'blocked', 'regression_tests': ['t'], 'measured_outcome': 'blocked',
            'decision': 'approved', 'evidence': [],
        }
        self.assertEqual(
            http.post('/v1/feedback', json=rev_fb, headers=wg_head, environ_overrides={'REMOTE_ADDR': ''}).status_code,
            422,
        )
