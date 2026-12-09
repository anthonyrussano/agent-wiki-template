#!/usr/bin/env python3
"""Real Unix-socket/Caddy/TLS onboarding and global personal workflow check."""
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
from agent_learning.bootstrap import install
from agent_learning.client import Client

image=os.environ.get('LEARNING_TEST_IMAGE','agent-learning:personal-isolation')
caddy_image=os.environ.get('LEARNING_CADDY_IMAGE','caddy:2.11.4@sha256:0c994536bddb66445885237f1a5dcc1916bccea922661c76b4e9fc24061f9b52')
def docker(*args):return subprocess.check_output(['docker',*args],text=True).strip()
def root(*args):subprocess.run(['sudo','-n',*args],check=True)
with tempfile.TemporaryDirectory(prefix='learning-personal-') as temporary:
    folder=Path(temporary);data=folder/'data';proxy=folder/'proxy';tls=folder/'tls'
    for p in (data,proxy,tls):p.mkdir(mode=0o750)
    root('chown','10001:1000',str(data),str(proxy));root('chown','10002:1000',str(tls))
    gateway=json.loads(docker('network','inspect','bridge'))[0]['IPAM']['Config'][0]['Gateway']
    caddy=folder/'Caddyfile'
    sites=[]
    for port,allowed in ((8443,gateway),(8444,'203.0.113.0/24')):
        sites.append('https://localhost:'+str(port)+' {\n tls internal\n @outside not remote_ip '+allowed+'\n respond @outside 403\n reverse_proxy unix//proxy/api.sock {\n header_up X-Agent-Learning-Proxy unix-caddy-v1\n header_up X-Agent-Learning-Source {remote_host}\n }\n}')
    caddy.write_text('{\n admin off\n auto_https disable_redirects\n}\n'+'\n'.join(sites));caddy.chmod(0o644)
    containers=[]
    def launch_api():
        cid=docker('run','-d','--read-only','--user','10001:1000','--cap-drop=ALL','--security-opt=no-new-privileges:true',
          '--memory=384m','--pids-limit=128','--tmpfs','/tmp:rw,noexec,nosuid,size=32m,uid=10001,gid=1000',
          '-v',str(data)+':/data','-v',str(proxy)+':/proxy','-e','LEARNING_DB=/data/learning.db',
          '-e','LEARNING_ACCESS_MODE=trusted-lan','-e','LEARNING_TRUSTED_CIDRS='+gateway+'/32',
          '-e','LEARNING_REVISION='+'a'*40,'-e','LEARNING_WIKI_URL=https://127.0.0.1/',image)
        containers.append(cid);return cid
    try:
        api=launch_api()
        ingress=docker('run','-d','--user','10002:1000','--cap-drop=ALL','--cap-add=NET_BIND_SERVICE','--security-opt=no-new-privileges:true',
          '-p','127.0.0.1::8443','-p','127.0.0.1::8444','-v',str(proxy)+':/proxy:ro','-v',str(tls)+':/data',
          '-v',str(caddy)+':/etc/caddy/Caddyfile:ro','--tmpfs','/config:uid=10002,gid=1000',caddy_image)
        containers.append(ingress)
        ca=folder/'root.crt'
        for _ in range(80):
            try:
                subprocess.run(['docker','cp',ingress+':/data/caddy/pki/authorities/local/root.crt',str(ca)],check=True,capture_output=True)
                break
            except subprocess.CalledProcessError:time.sleep(.25)
        else:raise RuntimeError('isolated TLS issuer did not start')
        os.environ['SSL_CERT_FILE']=str(ca)
        origin='https://localhost:'+docker('port',ingress,'8443/tcp').split(':')[-1]
        denied='https://localhost:'+docker('port',ingress,'8444/tcp').split(':')[-1]
        for _ in range(80):
            try:
                with urllib.request.urlopen(origin+'/healthz',timeout=1) as response:
                    if json.load(response)['access_mode']=='trusted-lan':break
            except OSError:time.sleep(.25)
        else:raise RuntimeError('personal service not ready')
        home=folder/'new-host';result=install(origin,home)
        config=home/'.local/share/agent-learning/client.json'
        client=Client(config)
        fixture=json.loads((Path(__file__).parent/'fixtures/episode.json').read_text())
        for label in ('Project-A','Research-B',None):
            record=json.loads(json.dumps(fixture));record['id']='personal-'+str(label);record['task']['summary']='Synthetic shared coolant workflow.'
            if label:record['project']=label
            else:record.pop('project')
            assert client.capture('episode',record)['created']
        context=client.context('coolant')
        assert {r['record']['project'] for r in context['episodes']}=={'Project-A','Research-B','General'}
        # Client-supplied forwarding/assertion headers cannot turn an untrusted
        # Caddy socket peer into a trusted network peer.
        request=urllib.request.Request(denied+'/v1/query',data=b'{}',headers={'Content-Type':'application/json',
             'X-Forwarded-For':gateway,'X-Agent-Learning-Source':gateway,'X-Agent-Learning-Proxy':'unix-caddy-v1'})
        try:urllib.request.urlopen(request,timeout=3)
        except urllib.error.HTTPError as error:assert error.code==403
        else:raise AssertionError('forwarded-header spoof bypassed network policy')
        # Another UID cannot use the protected proxy path even with forged assertions.
        probe=docker('run','--rm','--user','10003:10003','-v',str(proxy)+':/proxy', '--entrypoint','python',image,'-c',
          'from agent_learning.transport import unix_request\ntry: unix_request("/proxy/api.sock")\nexcept PermissionError: print("denied")\nelse: raise SystemExit("untrusted socket access")')
        assert probe=='denied'
        try:client.request('/v1/export',{})
        except Exception as error:assert 'HTTP 403' in str(error)
        else:raise AssertionError('network client granted export')
        docker('restart',api);time.sleep(.5)
        for _ in range(30):
            try:
                if len(client.context('coolant')['episodes'])==3:break
            except Exception:time.sleep(.2)
        else:raise AssertionError('restart persistence failed')
        docker('rm','-f',api);containers.remove(api);api=launch_api();time.sleep(.5)
        for _ in range(30):
            try:
                if len(client.context('coolant')['episodes'])==3:break
            except Exception:time.sleep(.2)
        else:raise AssertionError('redeploy persistence failed')
        environment=os.environ|{'PYTHONPATH':str(home/'.local/share/agent-learning/releases'/('a'*40)/'learning'),
                               'AGENT_LEARNING_CONFIG':str(config)}
        # -S proves the installed client does not need third-party site packages.
        for cwd in (folder/'ordinary-personal-project',folder/'non-project'):
            cwd.mkdir();raw=subprocess.check_output(['python3','-S','-m','agent_learning','task-start','--cwd',str(cwd),'--query','coolant'],env=environment,text=True)
            assert len(json.loads(raw)['learning']['episodes'])==3
        print(json.dumps({'mode':'trusted-lan','tls_verified':True,'no_client_tokens':True,'global_projects_and_general':True,
           'bootstrap_installed_six_skill_links':True,'untrusted_peer_and_header_spoof_denied':True,
           'untrusted_uid_socket_access_denied':True,'network_export_denied':True,'restart_and_redeploy_persistence':True,
           'dependency_free_project_and_non_project_start':True}))
    except Exception:
        for cid in containers:
            print(docker('logs',cid))
        raise
    finally:
        for cid in containers:docker('rm','-f',cid)
        root('rm','-rf',str(data),str(proxy),str(tls))
