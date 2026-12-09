#!/usr/bin/env python3
"""Real isolated-container checks: auth, persistence, redeployment and recovery."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
from agent_learning.admin import issue,restore
from agent_learning.client import Client

image=os.environ.get('LEARNING_TEST_IMAGE','agent-learning:isolated-test')
def docker(*args):return subprocess.check_output(['docker',*args],text=True).strip()
with tempfile.TemporaryDirectory(prefix='learning-container-') as directory:
    root=Path(directory);data=root/'data';data.mkdir(mode=0o700)
    issue(root/'auth/clients.json',root/'client.json','test-host',['Agent-Wiki'],['read','write'],'http://127.0.0.1:1',True)
    # Container UID owns only its isolated data and the read-only credential file.
    subprocess.run(['sudo','-n','chown','10001:10001','-R',str(data),str(root/'auth')],check=True)
    containers=[]
    def launch(mount):
        cid=docker('run','-d','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true',
          '--memory=256m','--cpus=0.5','--pids-limit=128','--tmpfs','/tmp:rw,noexec,nosuid,size=32m,uid=10001,gid=10001,mode=1770',
          '-p','127.0.0.1::8091','-v',str(mount)+':/data','-v',str(root/'auth')+':/run/learning:ro',
          '-e','LEARNING_WIKI_URL=https://127.0.0.1/','-e','LEARNING_DB=/data/learning.db','-e','LEARNING_CREDENTIALS=/run/learning/clients.json',image)
        containers.append(cid)
        url='http://'+docker('port',cid,'8091/tcp')
        for _ in range(100):
            try:
                with urllib.request.urlopen(url+'/healthz',timeout=1) as response:
                    if json.load(response)['status']=='ok':break
            except OSError:time.sleep(.2)
        else:raise RuntimeError('container readiness failed')
        cfg=json.loads((root/'client.json').read_text());cfg.update(url=url,allow_loopback_http=True)
        (root/'client.json').write_text(json.dumps(cfg))
        return cid,url,Client(root/'client.json','Agent-Wiki',True)
    try:
        cid,url,client=launch(data)
        record=json.loads((Path(__file__).parent/'fixtures/episode.json').read_text())
        assert client.capture('episode',record)['created']
        try:urllib.request.urlopen(url+'/v1/episodes/'+record['id'])
        except urllib.error.HTTPError as error:assert error.code==401
        else:raise AssertionError('unauthorized read accepted')
        docker('restart',cid)
        # Docker may allocate a different ephemeral host port after restart.
        cfg=json.loads((root/'client.json').read_text());cfg['url']='http://'+docker('port',cid,'8091/tcp')
        (root/'client.json').write_text(json.dumps(cfg));client=Client(root/'client.json','Agent-Wiki',True)
        for _ in range(30):
            try:
                if client.context('invalid')['episodes']:break
            except Exception:time.sleep(.2)
        else:
            print(docker('logs',cid))
            print('published port after restart',docker('port',cid,'8091/tcp'))
            raise AssertionError('restart lost records')
        docker('exec',cid,'python','-m','agent_learning','--db','/data/learning.db','backup','/data/snapshot.db')
        # Copy a consistent snapshot, then exercise restore in a different durable directory.
        docker('cp',cid+':/data/snapshot.db',str(root/'snapshot.db'))
        recovered=root/'recovered';recovered.mkdir(mode=0o700)
        restore(root/'snapshot.db',recovered/'learning.db')
        subprocess.run(['sudo','-n','chown','-R','10001:10001',str(recovered)],check=True)
        docker('rm','-f',cid);containers.remove(cid)
        cid,url,client=launch(data)
        assert client.context('invalid')['episodes'][0]['record']['id']==record['id']
        recovered_id,recovered_url,recovery_client=launch(recovered)
        assert recovery_client.context('invalid')['episodes'][0]['record']['id']==record['id']
        # A directory bind observes atomic credential replacement immediately.
        subprocess.run(['sudo','-n',sys.executable,'-m','agent_learning','revoke-client','--credentials',str(root/'auth/clients.json'),'--name','test-host'],check=True,stdout=subprocess.DEVNULL)
        try: client.context('invalid')
        except Exception as error: assert 'HTTP 401' in str(error)
        else: raise AssertionError('revocation required a restart')
        print(json.dumps({'image':image,'unauthorized_status':401,'ingestion':True,'restart_persistence':True,
                          'redeploy_persistence':True,'snapshot_restore_separate_container':True,'revocation_without_restart':True}))
    finally:
        for cid in containers:docker('rm','-f',cid)
        # UID-10001 SQLite files must be removed before TemporaryDirectory cleanup.
        subprocess.run(['sudo','-n','rm','-rf',str(data),str(root/'recovered'),str(root/'auth')],check=True)
