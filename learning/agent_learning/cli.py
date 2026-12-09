"""JSON CLI; network start degrades gracefully, capture never implies an outbox."""
import argparse
import json
import os
from pathlib import Path
import sys
from .validation import Invalid, KINDS, validate


def read(path): return json.loads(Path(path).read_text())
def emit(value): print(json.dumps(value,sort_keys=True,allow_nan=False))

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config'); parser.add_argument('--db',default=os.environ.get('LEARNING_DB','.local/learning.db'))
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('validate','capture','offline-ingest'):
        p=sub.add_parser(name); p.add_argument('kind',choices=KINDS); p.add_argument('file')
    p=sub.add_parser('start'); p.add_argument('--project'); p.add_argument('--query',default=''); p.add_argument('--wiki'); p.add_argument('--wiki-project'); p.add_argument('--limit',type=int,default=5)
    p=sub.add_parser('task-start');p.add_argument('--cwd',default=os.getcwd());p.add_argument('--query',default='')
    p=sub.add_parser('query'); p.add_argument('--project');p.add_argument('--kind',choices=KINDS,default='episode');p.add_argument('--query',default='');p.add_argument('--limit',type=int,default=5)
    for key in ('agent','model','skill','workflow','outcome'): p.add_argument('--'+key)
    p=sub.add_parser('get'); p.add_argument('kind',choices=KINDS);p.add_argument('id');p.add_argument('--project')
    p=sub.add_parser('export');p.add_argument('--project');p.add_argument('--purpose',choices=('evaluation','training-preparation'),default='evaluation')
    sub.add_parser('init')
    p=sub.add_parser('offline-review');p.add_argument('file');p.add_argument('--acknowledge-human-review',action='store_true')
    p=sub.add_parser('offline-export');p.add_argument('--project');p.add_argument('--purpose',choices=('evaluation','training-preparation'),default='evaluation')
    p=sub.add_parser('backup');p.add_argument('destination')
    p=sub.add_parser('restore');p.add_argument('snapshot');p.add_argument('destination')
    p=sub.add_parser('issue-client');p.add_argument('--credentials',required=True);p.add_argument('--output',required=True);p.add_argument('--name',required=True);p.add_argument('--projects',nargs='+',required=True);p.add_argument('--scopes',nargs='+',required=True);p.add_argument('--url',required=True);p.add_argument('--capture',action='store_true')
    p=sub.add_parser('revoke-client');p.add_argument('--credentials',required=True);p.add_argument('--name',required=True)
    p=sub.add_parser('set-reviewer-passphrase');p.add_argument('--output',default='/etc/agent-learning/auth/reviewer.json');p.add_argument('--uid',type=int);p.add_argument('--gid',type=int);p.add_argument('--passphrase-stdin',action='store_true')
    p=sub.add_parser('evaluate');p.add_argument('--dataset',required=True);p.add_argument('--responses',required=True);p.add_argument('--configuration');p.add_argument('--split',choices=('development','validation','holdout'),default='development');p.add_argument('--project')
    p=sub.add_parser('retrieval-experiment');p.add_argument('--dataset',required=True);p.add_argument('--wiki',required=True);p.add_argument('--configuration');p.add_argument('--strategy',choices=('none','wiki-search','project-context','targeted','central-experience'),required=True);p.add_argument('--split',choices=('development','validation','holdout'),default='development');p.add_argument('--project')
    p=sub.add_parser('compare');p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--tolerance',type=float,default=0)
    p=sub.add_parser('propose');p.add_argument('--comparison',required=True);p.add_argument('--experiment',required=True);p.add_argument('--revision',required=True);p.add_argument('--proposal',required=True)
    p=sub.add_parser('inspect-codex');p.add_argument('--codex-home',default='~/.codex');p.add_argument('--file');p.add_argument('--days',type=int,default=30);p.add_argument('--limit',type=int,default=25);p.add_argument('--include-archived',action='store_true');p.add_argument('--format',choices=('json','table'),default='json')
    p=sub.add_parser('draft-episode');p.add_argument('--codex-log',required=True);p.add_argument('--workflow',choices=('troubleshooting','research','implementation','retrieval','operations','other'),default='implementation');p.add_argument('--summary',required=True);p.add_argument('--project');p.add_argument('--outcome',choices=('success','failure','partial','unknown'),default='unknown')
    p=sub.add_parser('ui');p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8787);p.add_argument('--seed-demo',action='store_true');p.add_argument('--import-codex-home')
    args=parser.parse_args(argv)
    try:
        command=args.command
        if command in ('validate','capture','offline-ingest'):
            value=read(args.file)
            if command!='capture':
                try: value=validate(args.kind,value)
                except ModuleNotFoundError:
                    if command!='validate': raise
                    from .client import Client
                    emit(Client(args.config,value.get('project')).request('/v1/validate/'+args.kind,value));return 0
            if command=='validate': emit({'valid':True,'kind':args.kind,'id':value['id']})
            elif command=='capture':
                from .client import Client
                emit({'central_ingestion':True,**Client(args.config,value.get('project'),ingest=True).capture(args.kind,value)})
            else:
                from .store import Store
                emit({'central_ingestion':False,**Store(args.db).ingest(args.kind,value)})
        elif command=='task-start':
            from .client import start
            emit(start(args.config,None,args.query))
        elif command=='start':
            from .client import start
            emit(start(args.config,args.project,args.query,args.wiki,args.limit,args.wiki_project))
        elif command in ('query','get','export'):
            from .client import Client
            client=Client(args.config,args.project)
            if command=='query':
                payload={k:getattr(args,k) for k in ('project','kind','limit','agent','model','skill','workflow','outcome') if getattr(args,k) is not None}
                payload['q']=args.query; emit(client.request('/v1/query',payload))
            elif command=='get':
                collection={'episode':'episodes','feedback':'feedback','experiment':'experiments','candidate':'candidates','comparison':'comparisons'}[args.kind]
                emit(client.request('/v1/'+collection+'/'+args.id))
            else: emit(client.request('/v1/export',{'project':args.project,'purpose':args.purpose}))
        elif command in ('offline-review','offline-export'):
            from .store import Store
            if os.geteuid()!=0: raise Invalid('central operator review/export requires host administrator access')
            store=Store(args.db)
            if command=='offline-review':
                if not args.acknowledge_human_review: raise Invalid('explicit human review acknowledgement required')
                value=read(args.file)
                if value.get('type')!='review' or value.get('decision') not in ('approved','rejected'): raise Invalid('expected an explicit review record')
                emit(store.ingest('feedback',value,actor='human-operator',reviewer=True))
            else: emit(store.export(['*'],args.project,args.purpose))
        elif command in ('init','backup'):
            from .store import Store
            store=Store(args.db)
            emit({'initialized':True,'central_ingestion':False} if command=='init' else store.backup(args.destination))
        elif command in ('restore','issue-client','revoke-client','set-reviewer-passphrase'):
            from . import admin
            if command=='restore': emit(admin.restore(args.snapshot,args.destination))
            elif command=='issue-client': emit(admin.issue(args.credentials,args.output,args.name,args.projects,args.scopes,args.url,args.capture))
            elif command=='revoke-client': emit(admin.revoke(args.credentials,args.name))
            else:
                if args.passphrase_stdin:
                    passphrase = sys.stdin.read().strip()
                else:
                    import getpass
                    first = getpass.getpass('New reviewer passphrase (min 10 chars): ')
                    confirm = getpass.getpass('Confirm reviewer passphrase: ')
                    if first != confirm: raise Invalid('passphrases do not match')
                    passphrase = first
                emit(admin.set_reviewer_passphrase(args.output, passphrase, uid=args.uid, gid=args.gid))
        elif command in ('evaluate','retrieval-experiment','compare','propose'):
            from . import evaluation as e
            if command=='evaluate': emit(e.evaluate(args.dataset,e.ResponsesAdapter(args.responses),args.split,args.project,read(args.configuration) if args.configuration else None))
            elif command=='retrieval-experiment':
                from .client import Client
                client=Client(args.config,args.project) if args.strategy=='central-experience' else None
                emit(e.retrieval_experiment(args.dataset,args.wiki,args.strategy,args.split,args.project,client,read(args.configuration) if args.configuration else None))
            elif command=='compare': emit(e.compare(read(args.baseline),read(args.candidate),args.tolerance))
            else: emit(e.improvement(read(args.comparison),read(args.experiment),args.revision,args.proposal))
        elif command=='inspect-codex':
            from .codex_telemetry import inspect_codex_home, parse_codex_session, format_codex_table
            if args.file:
                emit(parse_codex_session(args.file))
            else:
                report=inspect_codex_home(args.codex_home,days=args.days,limit=args.limit,include_archived=args.include_archived)
                if args.format=='table': print(format_codex_table(report))
                else: emit(report)
        elif command=='draft-episode':
            from .codex_telemetry import draft_episode_from_session
            draft=draft_episode_from_session(args.codex_log,workflow=args.workflow,summary=args.summary,project=args.project,outcome=args.outcome)
            try: validate('episode',draft)
            except ModuleNotFoundError: pass
            emit(draft)
        elif command=='ui':
            from .local_ui import serve_local_ui
            db_arg=None if args.seed_demo and args.db==os.environ.get('LEARNING_DB','.local/learning.db') else args.db
            serve_local_ui(db_path=db_arg,host=args.host,port=args.port,seed_demo=args.seed_demo,import_codex_home=args.import_codex_home)
        return 0
    except Exception as exc:
        from .client import Disabled,Unavailable
        if isinstance(exc,(Invalid,Disabled,Unavailable)):
            emit({'error':str(exc),'central_ingestion':False})
        else:
            # File/parser failures can include submitted private records. Do not echo them.
            emit({'error':'operation failed; check configuration or input','central_ingestion':False})
        return 1
