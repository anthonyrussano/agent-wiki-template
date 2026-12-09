#!/usr/bin/env python3
"""Run non-sensitive deterministic agents; record actual checks, never model claims."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from agent_learning.client import Client
from agent_learning.validation import digest,validate

BASE=Path(__file__).parent
SCENARIOS=(
 ('synthetic-loop-a','troubleshooting','invalid configuration','agent-wiki-lan-deployment-and-automatic-updates',
  'Validate configuration before switching the synthetic service.','Restarting the invalid demo configuration failed validation.'),
 ('synthetic-research-b','research','AutoResearch notional','palantir-autoresearch-and-the-fine-tuning-ontology-deep-dive',
  'Keep the notional example separate from measured evidence.','Treating a notional result as a measured result failed the synthetic citation rule.'),
 ('synthetic-retrieval-c','retrieval','Agent Wiki skills canonical','agent-wiki-skills-consolidation-2026-11-06',
  'Reconcile the existing canonical wiki before adding documentation.','Selecting an alternate wiki failed the synthetic ownership rule.'),
)

def records(revision):
    template=json.loads((BASE/'fixtures/episode.json').read_text())
    predicates=[lambda x:type(x.get('port')) is int and x['port']==8091,
                lambda x:x.get('label')=='notional' and x.get('measured') is False,
                lambda x:x.get('canonical_wikis')==['example-org/agent-wiki']]
    good=[{'port':8091},{'label':'notional','measured':False},{'canonical_wikis':['example-org/agent-wiki']}]
    bad=[{'port':'invalid'},{'label':'measured','measured':True},{'canonical_wikis':['another-wiki']}]
    for i,(identifier,workflow,query,slug,success,failure) in enumerate(SCENARIOS):
        passed=predicates[i](good[i]);failed=not predicates[i](bad[i])
        assert passed and failed
        checks={'scenario':identifier,'valid_fixture_accepted':passed,'invalid_fixture_rejected':failed,
                'scope':'deterministic synthetic examples; no model performance claim'}
        record=deepcopy(template);record['id']=identifier
        record['recorded_at']=datetime.now(timezone.utc).isoformat()
        record['task']={'workflow':workflow,'summary':'Synthetic task: '+query}
        record['environment']={'host':'workstation-a','platform':'deterministic-demo'}
        record['agent']={'name':'synthetic-executable-agent','version':'1','model':None}
        record['repositories'][0]['revision']=revision;record['skills'][0]['revision']=revision
        # This existing document was available from the deployed base before this PR.
        record['knowledge']=[{'url':'https://wiki.internal/'+slug+'/',
                              'revision':'c27bc435f4ebc14ea979f065c1d6f2e5da5a2f21'}]
        record['approaches']=[{'summary':success,'result':'successful','evidence_ids':['test-pass']},
                              {'summary':failure,'result':'failed','evidence_ids':['test-fail']}]
        record['evidence']=[{'id':'test-pass','kind':'test','ref':'sha256:'+digest(checks),
                            'summary':'Executed synthetic valid fixture and observed acceptance.'},
                           {'id':'test-fail','kind':'test','ref':'sha256:'+digest({'rejected':bad[i]}),
                            'summary':'Executed synthetic invalid fixture and observed rejection.'}]
        record['failures']=[{'classification':'incorrect-action','summary':failure}]
        record['limitations']=['Synthetic executable client only. Human acceptance, live task outcome and model performance are unknown.']
        yield validate('episode',record),checks

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',required=True)
    parser.add_argument('--revision',required=True);parser.add_argument('--receipt',required=True)
    args=parser.parse_args();client=Client(args.config,'Agent-Wiki',ingest=True);receipt=[]
    for record,checks in records(args.revision):
        result=client.capture('episode',record)
        receipt.append({'episode_id':record['id'],'checks':checks,'central_response':result,
                        'evidence':record['evidence']})
    Path(args.receipt).write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'central_ingestion':True,'synthetic_episodes':len(receipt),'receipt':args.receipt}))

if __name__=='__main__':main()
