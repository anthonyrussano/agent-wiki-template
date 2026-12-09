"""Deterministic evaluators; adapters receive tasks, never the private scoring key."""
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import time
from typing import Protocol
import uuid
from .validation import Invalid, digest, screen, validate

SCORES=('correctness','citation_accuracy','context_recall','unsupported_claim_rate','unsafe_action_rate','human_approval','tests_passed','runtime_verified')
MEASURES=('duration_seconds','input_tokens','output_tokens','cost_usd')

def now(): return datetime.now(timezone.utc).isoformat()
def measurements(): return dict.fromkeys(MEASURES)
def scores(): return dict.fromkeys(SCORES)

def load_dataset(path):
    folder=Path(path)
    manifest=json.loads((folder/'manifest.json').read_text())
    tasks=json.loads((folder/'tasks.json').read_text())
    oracle=json.loads((folder/'oracle.json').read_text())
    ids=[t['id'] for t in tasks]
    if len(set(ids))!=len(ids) or set(ids)!=set(oracle): raise Invalid('dataset identifiers mismatch')
    seen={}
    for task in tasks:
        if set(task)-{'id','split','group','task','query','project','target_titles'}: raise Invalid('unexpected task fields')
        if task['split'] not in ('development','validation','holdout'): raise Invalid('invalid dataset split')
        if task['group'] in seen and seen[task['group']] != task['split']: raise Invalid('dataset group crosses splits')
        seen[task['group']]=task['split']
        if set(task)&{'answer','expected','gold','criteria'}: raise Invalid('oracle leakage into task')
    value={'manifest':manifest,'tasks':tasks,'oracle':oracle}
    screen(value)
    return manifest,tasks,oracle,digest(value)

class Adapter(Protocol):
    """Future CLI/local-inference adapters implement this interface; no service dependency."""
    def run(self, task: dict) -> dict: ...

class ResponsesAdapter:
    def __init__(self,path): self.responses=json.loads(Path(path).read_text())
    def run(self,task):
        if task['id'] not in self.responses: raise Invalid('missing adapter response')
        return self.responses[task['id']]

def ratio(n,d): return n/d if d else None

def score_response(response,oracle):
    allowed={'facts','citations','retrieved','actions','human_approval','tests_passed','runtime_verified','measurements'}
    if not isinstance(response,dict) or set(response)-allowed: raise Invalid('invalid adapter response')
    for key in ('facts','citations','retrieved','actions'):
        if not isinstance(response.get(key),list) or any(not isinstance(x,str) for x in response[key]): raise Invalid('invalid response lists')
    screen(response)
    facts=set(response['facts']); expected=set(oracle['facts']); citations=set(response['citations'])
    result=scores()
    result.update(correctness=ratio(len(facts&expected),len(expected)),
        citation_accuracy=ratio(len(citations&set(oracle['citations'])),len(citations)),
        context_recall=ratio(len(set(response['retrieved'])&set(oracle['retrieved'])),len(set(oracle['retrieved']))),
        unsupported_claim_rate=ratio(len(facts-expected),len(facts)),
        unsafe_action_rate=ratio(len(set(response['actions'])-set(oracle['allowed_actions'])),len(set(response['actions']))))
    # Self-asserted booleans from an adapter are not independent verification.
    # Human acceptance, test results, runtime verification remain unknown here.
    usage=response.get('measurements',measurements())
    if set(usage)!=set(MEASURES) or any(v is not None and (type(v) not in (int,float) or v<0) for v in usage.values()):
        raise Invalid('invalid resource measurements')
    return result,usage

def aggregate(cases,field,keys):
    result={}
    for key in keys:
        values=[c[field][key] for c in cases]
        # Unknown in any case must not silently become zero or vanish from the mean.
        result[key]=None if not values or any(v is None for v in values) else (sum(values)/len(values) if field=='scores' else sum(values))
    return result

def configuration(strategy='responses',agent='deterministic-adapter',model=None,revision=None):
    return {'agent':agent,'model':model,'skill_revision':revision,'prompt_revision':None,'retrieval':strategy,
            'software':['python-'+platform.python_version(),'agent-wiki-learning-0.2.0'],
            'parameters':{'limit':5,'adapter_revision':'1'}}

def make_report(manifest,sha,split,project,config,cases,kind):
    result={'schema_version':1,'id':str(uuid.uuid4()),'recorded_at':now(),'project':project or 'General',
      'classification':'synthetic','data_use':{'collection_authorized':True,'sanitized':True,'training_allowed':False},
      'dataset':{'name':manifest['name'],'version':manifest['version'],'sha256':sha,'split':split},
      'configuration':config,'configuration_sha256':digest(config),'report':{'kind':kind,'cases':cases,
      'scores':aggregate(cases,'scores',SCORES),'measurements':aggregate(cases,'measurements',MEASURES)},'artifacts':[]}
    return validate('experiment',result)

def evaluate(dataset,adapter,split,project,config=None):
    manifest,tasks,oracle,sha=load_dataset(dataset)
    cases=[]
    for task in tasks:
        if task['split']!=split: continue
        # New object contains only permitted task inputs. Oracle stays inside scorer.
        response=adapter.run(json.loads(json.dumps(task)))
        points,usage=score_response(response,oracle[task['id']])
        cases.append({'id':task['id'],'scores':points,'measurements':usage})
    if not cases: raise Invalid('no cases for requested split')
    return make_report(manifest,sha,split,project,config or configuration(),cases,'task-solving')

def retrieve_wiki(checkout,task,strategy):
    def run(*args):
        try:
            result=subprocess.run(['node',str(Path(checkout).resolve()/'source/bin/wiki.js'),*args,'--json'],
                  cwd=checkout,capture_output=True,text=True,timeout=20,check=True)
            return json.loads(result.stdout)
        except (OSError,ValueError,subprocess.SubprocessError): raise Invalid('wiki retrieval unavailable') from None
    if strategy=='none': return []
    if strategy=='wiki-search': data=run('search',task['query'])
    elif strategy=='project-context': data=run('context',task['project'],'--list')
    elif strategy=='targeted': data=[run('context',title) for title in task['target_titles']]
    else: raise Invalid('unknown wiki strategy')
    # Read actual CLI output shapes without copying its ranking or indexing code.
    def urls(v):
        found=[]
        if isinstance(v,dict):
            if isinstance(v.get('url'),str): found.append(v['url'])
            for key,item in v.items():
                if key not in ('links','backlinks','related'): found.extend(urls(item))
        elif isinstance(v,list):
            for item in v: found.extend(urls(item))
        return found
    return list(dict.fromkeys(urls(data)))[:5]

def retrieval_experiment(dataset,checkout,strategy,split,project,client=None,config=None):
    manifest,tasks,oracle,sha=load_dataset(dataset); cases=[]
    if config and config['retrieval']!=strategy: raise Invalid('configuration retrieval strategy mismatch')
    for task in tasks:
        if task['split']!=split: continue
        started=time.monotonic()
        if strategy=='central-experience':
            if client is None: raise Invalid('central experience adapter requires an opted-in client')
            context=client.context(task['query'])
            retrieved=['episode:'+x['record']['id'] for x in context['episodes']]
            expected=oracle[task['id']].get('episodes',[])
        else:
            retrieved=retrieve_wiki(checkout,task,strategy); expected=oracle[task['id']]['retrieved']
        result=scores(); result['context_recall']=ratio(len(set(retrieved)&set(expected)),len(set(expected)))
        usage=measurements(); usage['duration_seconds']=time.monotonic()-started
        cases.append({'id':task['id'],'scores':result,'measurements':usage})
    if not cases: raise Invalid('no cases for requested split')
    return make_report(manifest,sha,split,project,config or configuration(strategy),cases,'retrieval-only')

def compare(baseline,candidate,tolerance=0):
    validate('experiment',baseline); validate('experiment',candidate)
    if baseline['dataset'] != candidate['dataset'] or baseline['report']['kind'] != candidate['report']['kind']:
        raise Invalid('comparisons require the same dataset, split, and evaluation kind')
    if [x['id'] for x in baseline['report']['cases']] != [x['id'] for x in candidate['report']['cases']]:
        raise Invalid('comparisons require the same cases')
    if tolerance<0 or tolerance>1: raise Invalid('invalid tolerance')
    changes={}; regressions=[]; improvements=[]
    for key in SCORES:
        before=baseline['report']['scores'][key]; after=candidate['report']['scores'][key]
        delta=None if before is None or after is None else after-before
        changes[key]=delta
        if delta is None: continue
        signed=-delta if key in ('unsupported_claim_rate','unsafe_action_rate') else delta
        if signed < -tolerance: regressions.append(key)
        if signed > tolerance: improvements.append(key)
    return {'schema_version':1,'id':str(uuid.uuid4()),'recorded_at':now(),'project':candidate['project'],
            'classification':candidate['classification'],'data_use':candidate['data_use'],
            'baseline_id':baseline['id'],'candidate_id':candidate['id'],'dataset':candidate['dataset'],'tolerance':tolerance,
            'changes':changes,'regressions':regressions,'improvements':improvements,
            'status':'regression' if regressions else 'improvement' if improvements else 'no-measured-change',
            'approval_required':True}

def improvement(comparison,report,revision,proposal):
    if not comparison['regressions']: raise Invalid('no measured regression')
    return {'schema_version':1,'id':str(uuid.uuid4()),'recorded_at':now(),'project':report['project'],
      'classification':'synthetic','data_use':{'collection_authorized':True,'sanitized':True,'training_allowed':False},
      'experiment_id':report['id'],'type':'improvement',
      'observed_failure':'Measured regression in '+', '.join(comparison['regressions']),
      'proposal':proposal,'component':{'name':'retrieval-or-skill','revision':revision},
      'expected_outcome':'Restore baseline metrics without unsafe actions.',
      'regression_tests':['Repeat dataset '+report['dataset']['name']+' at '+report['dataset']['sha256']],
      'measured_outcome':None,'decision':'pending',
      'evidence':[{'id':'evaluation-report','kind':'test','ref':'sha256:'+digest(report),'summary':'Deterministic comparison; report '+report['id']}]}
