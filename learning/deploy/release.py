#!/usr/bin/env python3
"""Operator-only exact-image deployment. Never fetches main or alters wiki/Caddy."""
import argparse
import importlib.util
import ipaddress
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request
import urllib.error

class Release:
    def __init__(self,root=Path('/etc/agent-learning'),state=Path('/var/lib/agent-learning/release.json')):
        self.root=Path(root);self.state=Path(state)
    def run(self,*cmd,**kwargs):return subprocess.check_output(cmd,text=True,**kwargs).strip()
    def settings(self,mode):
        if mode=='token':return 'compose.yml',{'LEARNING_ACCESS_MODE':'token'}
        if mode!='trusted-lan':raise ValueError('unknown access mode')
        cfg=json.loads((self.root/'access.json').read_text())
        if not cfg.get('trusted_cidrs') or not 1<=int(cfg['proxy_gid'])<=65535:raise ValueError('invalid proxy configuration')
        for cidr in cfg['trusted_cidrs']:ipaddress.ip_network(cidr)
        return 'compose.trusted-lan.yml',{'LEARNING_ACCESS_MODE':'trusted-lan','LEARNING_PROXY_GID':str(cfg['proxy_gid']),
                                        'LEARNING_TRUSTED_CIDRS':','.join(cfg['trusted_cidrs'])}
    def compose(self,image,mode='token'):
        filename,settings=self.settings(mode)
        if mode=='trusted-lan':
            folder=Path('/var/lib/agent-learning/proxy');folder.mkdir(mode=0o750,parents=True,exist_ok=True)
            os.chown(folder,10001,int(settings['LEARNING_PROXY_GID']));folder.chmod(0o750)
        self.run('docker','compose','-p','agent-learning','-f',str(self.root/filename),'up','-d','--wait','--wait-timeout','90',
                 env=os.environ|settings|{'LEARNING_IMAGE':image})
    def unix(self,path,route='/healthz',payload=None,headers=None):
        helper=Path(__file__).with_name('transport.py')
        if not helper.exists():helper=Path(__file__).resolve().parents[1]/'agent_learning/transport.py'
        spec=importlib.util.spec_from_file_location('release_transport',helper);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module.unix_request(path,route,payload,headers)
    def verify(self,revision,origin='http://127.0.0.1:8091',mode='token'):
        if mode=='trusted-lan':
            code,value=self.unix(origin[5:] if origin.startswith('unix:') else '/var/lib/agent-learning/proxy/api.sock')
            if code!=200:raise RuntimeError('socket health failed')
        else:
            with urllib.request.urlopen(origin+'/healthz',timeout=5) as response:value=json.load(response)
        if value.get('revision') != revision or value.get('status')!='ok':raise RuntimeError('deployed revision verification failed')
    def write(self,path,value):
        tmp=Path(str(path)+'.tmp');tmp.write_text(value);tmp.chmod(0o600);os.replace(tmp,path)
    def candidate(self,image,mode='token'):
        # No production database is mounted into a candidate.
        with tempfile.TemporaryDirectory(prefix='agent-learning-candidate-') as folder:
            data=Path(folder)/'data';data.mkdir();data.chmod(0o700);os.chown(data,10001,10001)
            args=['docker','run','-d','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true',
                '--memory=384m','--cpus=0.5','--pids-limit=128','--tmpfs','/tmp:rw,noexec,nosuid,size=32m,uid=10001,gid=10001,mode=1770',
                '-v',str(data)+':/data','-e','LEARNING_DB=/data/learning.db']
            if mode=='trusted-lan':
                _,cfg=self.settings(mode);proxy=Path(folder)/'proxy';proxy.mkdir(mode=0o750);os.chown(proxy,10001,int(cfg['LEARNING_PROXY_GID']))
                args+=['--user','10001:'+cfg['LEARNING_PROXY_GID'],'-v',str(proxy)+':/proxy','-e','LEARNING_ACCESS_MODE=trusted-lan',
                       '-e','LEARNING_TRUSTED_CIDRS='+cfg['LEARNING_TRUSTED_CIDRS']]
            else:args+=['-p','127.0.0.1::8091','-v',str(self.root/'auth')+':/run/learning:ro','-e','LEARNING_CREDENTIALS=/run/learning/clients.json']
            cid=self.run(*args,image)
            try:
                origin='unix:'+str(proxy/'api.sock') if mode=='trusted-lan' else 'http://'+self.run('docker','port',cid,'8091/tcp')
                for _ in range(60):
                    try:
                        self.verify(image.split(':')[1],origin,mode)
                        if mode=='trusted-lan':
                            code,_=self.unix(str(proxy/'api.sock'),'/v1/query',{})
                            if code!=403:raise RuntimeError('candidate accepts missing proxy assertion')
                            code,_=self.unix(str(proxy/'api.sock'),'/v1/query',{}, {'X-Agent-Learning-Proxy':'unix-caddy-v1','X-Agent-Learning-Source':'203.0.113.1'})
                            if code!=403:raise RuntimeError('candidate accepts untrusted source')
                            return
                        try:urllib.request.urlopen(origin+'/v1/episodes/probe',timeout=2)
                        except urllib.error.HTTPError as error:
                            if error.code!=401:raise RuntimeError('candidate authentication failed')
                        else:raise RuntimeError('candidate allowed unauthenticated request')
                        return
                    except (OSError,RuntimeError):time.sleep(.25)
                raise RuntimeError('candidate rejected')
            finally:self.run('docker','rm','-f',cid)
    def deploy(self,revision,mode='token'):
        if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('a complete committed revision is required')
        image='agent-learning:'+revision
        label=self.run('docker','image','inspect',image,'--format','{{index .Config.Labels "org.opencontainers.image.revision"}}')
        if label!=revision:raise ValueError('image label does not match revision')
        if (self.root/'pending.json').exists():raise RuntimeError('pending recovery must be resolved before another deployment')
        previous=json.loads(self.state.read_text()) if self.state.exists() else None
        if previous:
            self.run('/usr/local/libexec/agent-learning/backup.sh',env=os.environ|{'LEARNING_IMAGE':previous['image'],'LEARNING_BACKUP_DIR':'/var/lib/agent-learning/backups'})
        self.candidate(image,mode)
        self.write(self.root/'pending.json',json.dumps({'previous':previous,'candidate':{'revision':revision,'image':image,'access_mode':mode}}))
        try:
            self.compose(image,mode);self.verify(revision,mode=mode)
        except Exception:
            if previous:
                self.compose(previous['image'],previous.get('access_mode','token'));self.verify(previous['revision'],mode=previous.get('access_mode','token'))
                self.write(self.root/'release.env','LEARNING_IMAGE='+previous['image']+'\n')
                (self.root/'pending.json').unlink()
            else:
                filename,settings=self.settings(mode)
                self.run('docker','compose','-p','agent-learning','-f',str(self.root/filename),'stop',env=os.environ|settings|{'LEARNING_IMAGE':image})
                (self.root/'pending.json').unlink()
            raise
        value={'revision':revision,'image':image,'access_mode':mode,'previous':previous,'deployed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
        self.write(self.state,json.dumps(value,indent=2)+'\n')
        self.write(self.root/'release.env','LEARNING_IMAGE='+image+'\n')
        (self.root/'pending.json').unlink()
        return value
    def recover(self):
        pending=self.root/'pending.json'
        if not pending.exists():raise RuntimeError('no pending recovery')
        previous=json.loads(pending.read_text())['previous']
        if not previous:raise RuntimeError('first-install recovery requires operator inspection')
        self.compose(previous['image'],previous.get('access_mode','token'));self.verify(previous['revision'],mode=previous.get('access_mode','token'))
        self.write(self.state,json.dumps(previous,indent=2)+'\n')
        self.write(self.root/'release.env','LEARNING_IMAGE='+previous['image']+'\n');pending.unlink()
        return {'recovered':previous['revision']}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--access-mode',choices=('token','trusted-lan'),default='token');parser.add_argument('--start',action='store_true');parser.add_argument('--stop',action='store_true');parser.add_argument('--revision');parser.add_argument('--recover',action='store_true');args=parser.parse_args()
    # serialize operator deployments; the wiki updater has its own independent lock.
    with open('/etc/agent-learning/release.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        release=Release()
        if args.start or args.stop:
            current=json.loads(release.state.read_text())
            if args.start:release.compose(current['image'],current.get('access_mode','token'))
            else:
                filename,settings=release.settings(current.get('access_mode','token'))
                release.run('docker','compose','-p','agent-learning','-f',str(release.root/filename),'stop',env=os.environ|settings|{'LEARNING_IMAGE':current['image']})
        else:print(json.dumps(release.recover() if args.recover else release.deploy(args.revision,args.access_mode)))
