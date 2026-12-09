#!/usr/bin/env python3
"""Transactional operator change of API transport/access mode and Caddy route."""
import argparse
import fcntl
import importlib.util
import json
from pathlib import Path
import subprocess
import urllib.request

class Cutover:
    def __init__(self,release,caddy=Path('/etc/caddy/Caddyfile')):
        self.release=release;self.caddy=Path(caddy);self.marker=release.root/'cutover-pending.json'
        self.saved=release.root/'cutover-previous.Caddyfile'
    def run(self,*args):return subprocess.check_output(args,stderr=subprocess.STDOUT,text=True)
    def reload(self):self.run('systemctl','reload','caddy')
    def verify_public(self,revision,mode):
        with urllib.request.urlopen('https://learning.internal/healthz',timeout=5) as response:value=json.load(response)
        if value.get('revision')!=revision or value.get('access_mode','token')!=mode:raise RuntimeError('public cutover verification failed')
    def restore(self,previous):
        mode=previous.get('access_mode','token')
        self.release.compose(previous['image'],mode);self.release.verify(previous['revision'],mode=mode)
        self.release.write(self.caddy,self.saved.read_text());self.caddy.chmod(0o644);self.reload()
        self.verify_public(previous['revision'],mode)
        self.release.write(self.release.state,json.dumps(previous,indent=2)+'\n')
        self.release.write(self.release.root/'release.env','LEARNING_IMAGE='+previous['image']+'\n')
        (self.release.root/'pending.json').unlink(missing_ok=True)
        self.marker.unlink()
        return {'restored_revision':previous['revision'],'access_mode':mode,'caddy_restored':True}
    def deploy(self,revision,mode,candidate):
        if self.marker.exists():raise RuntimeError('resolve pending cutover before another transition')
        if not self.release.state.exists():raise RuntimeError('cutover requires a recorded previous release')
        candidate=Path(candidate)
        self.run('/usr/local/bin/caddy','validate','--config',str(candidate),'--adapter','caddyfile')
        previous=json.loads(self.release.state.read_text())
        self.release.write(self.saved,self.caddy.read_text())
        self.release.write(self.marker,json.dumps({'previous':previous,'candidate_revision':revision,'candidate_mode':mode}))
        try:
            result=self.release.deploy(revision,mode)
            self.release.write(self.caddy,candidate.read_text());self.caddy.chmod(0o644);self.reload()
            self.verify_public(revision,mode)
        except Exception:
            self.restore(previous)
            raise
        self.marker.unlink()
        return result|{'public_https_verified':True,'transport_and_caddy_changed_together':True}
    def recover(self):
        if not self.marker.exists():raise RuntimeError('no pending cutover')
        return self.restore(json.loads(self.marker.read_text())['previous'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--revision');parser.add_argument('--access-mode',choices=('trusted-lan','token'),default='trusted-lan');parser.add_argument('--caddy-candidate');parser.add_argument('--recover',action='store_true');args=parser.parse_args()
    spec=importlib.util.spec_from_file_location('operator_release',Path(__file__).with_name('release.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with open('/etc/agent-learning/release.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        transition=Cutover(module.Release())
        print(json.dumps(transition.recover() if args.recover else transition.deploy(args.revision,args.access_mode,args.caddy_candidate)))
