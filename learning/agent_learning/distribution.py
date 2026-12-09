"""Serve the exact canonical client/skill revision over the private HTTPS route."""
from functools import lru_cache
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile
from .store import Missing

@lru_cache(maxsize=1)
def bundle():
    code=Path(__file__).resolve().parent
    skills=Path(os.environ.get('LEARNING_SKILLS_DIR','/app/canonical-skills'))
    installer=Path(os.environ.get('LEARNING_INSTALLER','/app/install-agent.py'))
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        def write(name,data):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            archive.writestr(info,data)
        for p in sorted(code.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py','.json','.sql'):
                write('learning/agent_learning/'+str(p.relative_to(code)),p.read_bytes())
        for name in ('agent-learning','agent-wiki-documentation','agent-wiki-research'):
            for p in sorted((skills/name).rglob('*')):
                if p.is_file():write('.agents/skills/'+name+'/'+str(p.relative_to(skills/name)),p.read_bytes())
        write('learning/install-agent.py',installer.read_bytes())
    return output.getvalue()

def asset(name):
    if name=='install.py':return Path(__file__).with_name('bootstrap.py').read_bytes(),'text/x-python'
    if name=='bundle.zip':return bundle(),'application/zip'
    if name=='manifest.json':
        return json.dumps({'schema_version':1,'revision':os.environ.get('LEARNING_REVISION','development'),
          'repository':'https://github.com/example-org/agent-wiki','sha256':hashlib.sha256(bundle()).hexdigest(),
          'bytes':len(bundle()),'minimum_client_python':'3.9'}).encode(),'application/json'
    raise Missing('client asset unavailable')
