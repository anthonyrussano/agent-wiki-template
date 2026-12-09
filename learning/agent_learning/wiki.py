"""Bounded global wiki retrieval through the canonical CLI and static exports."""
import json
import os
from pathlib import Path
import subprocess
import urllib.request
from urllib.parse import urlsplit

def retrieve(query,limit=5):
    origin=os.environ.get('LEARNING_WIKI_URL','https://wiki.internal/').rstrip('/')+'/'
    cli=os.environ.get('LEARNING_WIKI_CLI','/opt/wiki/source/bin/wiki.js')
    try:
        result=subprocess.run(['node',cli,'search',query,'--remote',origin,'--json','--limit',str(limit)],
                              capture_output=True,text=True,timeout=8,check=True)
        rows=json.loads(result.stdout)
        articles=[]
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for row in rows[:3]:
            url=row['url'];parsed=urlsplit(url)
            if parsed.scheme!='https' or parsed.netloc!=urlsplit(origin).netloc or parsed.query or parsed.fragment:continue
            try:
                with opener.open(url.rstrip('/')+'/index.md',timeout=2) as response:raw=response.read(16385)
                articles.append({'url':url,'markdown':raw[:16384].decode('utf-8','replace'),'truncated':len(raw)>16384})
            except OSError:articles.append({'url':url,'status':'unavailable'})
        return {'status':'available','mode':'canonical-cli-global-search','search':rows,'articles':articles}
    except (OSError,ValueError,subprocess.SubprocessError):
        return {'status':'unavailable','reason':'canonical wiki retrieval unavailable; continue normally'}
