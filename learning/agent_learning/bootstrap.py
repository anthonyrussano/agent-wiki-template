#!/usr/bin/env python3
"""Install the personal LAN client and canonical skills. No secrets or project enrollment."""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlsplit
import urllib.request
import zipfile

def fetch(origin,path,limit):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(origin+path,timeout=10) as response:data=response.read(limit+1)
    if len(data)>limit:raise ValueError('installation asset too large')
    return data

def install(origin,home):
    parsed=urlsplit(origin)
    if parsed.scheme!='https' or not parsed.netloc or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
        raise ValueError('HTTPS service origin required')
    origin=origin.rstrip('/');home=Path(home)
    manifest=json.loads(fetch(origin,'/client/manifest.json',8192))
    revision=manifest['revision']
    if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('committed client revision required')
    raw=fetch(origin,'/client/bundle.zip',2*1024*1024)
    if len(raw)!=manifest['bytes'] or hashlib.sha256(raw).hexdigest()!=manifest['sha256']:raise ValueError('bundle hash mismatch')
    base=home/'.local/share/agent-learning';base.mkdir(parents=True,mode=0o700,exist_ok=True)
    release=base/'releases'/revision
    if not release.exists():
        with tempfile.TemporaryDirectory(dir=base) as temporary:
            staging=Path(temporary)/'source';staging.mkdir()
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                members=archive.infolist()
                if len(members)>200 or sum(m.file_size for m in members)>3*1024*1024:raise ValueError('invalid bundle size')
                for member in members:
                    path=Path(member.filename)
                    if path.is_absolute() or '..' in path.parts or member.is_dir() or member.file_size>300000 or (member.external_attr>>16)&0o170000==0o120000:
                        raise ValueError('invalid bundle path')
                    if not (member.filename.startswith('learning/agent_learning/') or member.filename.startswith('.agents/skills/') or member.filename=='learning/install-agent.py'):
                        raise ValueError('unexpected bundle content')
                    target=staging/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(member))
            release.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(staging),release)
    spec=importlib.util.spec_from_file_location('canonical_install',release/'learning/install-agent.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=module.install(release,home)
    config=base/'client.json'
    if config.exists():
        backup=base/'previous-client.json';previous=json.loads(config.read_text());previous.pop('token',None);backup.write_text(json.dumps(previous,indent=2)+'\n');backup.chmod(0o600)
    config.write_text(json.dumps({'mode':'trusted-lan','url':origin,'timeout_seconds':8},indent=2)+'\n');config.chmod(0o600)
    launcher=home/'.local/bin/agent-learning';launcher.parent.mkdir(parents=True,exist_ok=True)
    # Shell-safe single-quote escaping for home directories containing spaces.
    quote=lambda value:"'"+str(value).replace("'","'\\''")+"'"
    launcher.write_text('#!/bin/sh\nexport PYTHONPATH='+quote(release/'learning')+'\nexec '+quote(sys.executable)+' -m agent_learning "$@"\n');launcher.chmod(0o755)
    result.update(revision=revision,mode='trusted-lan',credentials_required=False,project_enrollment_required=False,launcher=str(launcher))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--url',default='https://learning.internal');parser.add_argument('--home',default=str(Path.home()))
    args=parser.parse_args();print(json.dumps(install(args.url,args.home)))
