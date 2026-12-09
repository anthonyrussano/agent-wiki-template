"""Explicit offline administration; credentials never emitted to stdout."""
from contextlib import closing
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
from .validation import Invalid

def private_write(path,value):
    path=Path(path); path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream: json.dump(value,stream,indent=2); stream.write('\n')

def set_reviewer_passphrase(output, passphrase, uid=None, gid=None):
    """Store a salted scrypt verifier for passphrase-gated web human reviews."""
    if not isinstance(passphrase, str) or len(passphrase) < 10 or len(passphrase) > 256:
        raise Invalid('reviewer passphrase must be between 10 and 256 characters')
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(passphrase.encode('utf-8'), salt=salt, n=16384, r=8, p=1, dklen=32)
    payload = {
        'version': 1,
        'kdf': 'scrypt',
        'n': 16384,
        'r': 8,
        'p': 1,
        'salt_hex': salt.hex(),
        'hash_hex': derived.hex(),
    }
    target = Path(output)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    prior_stat = target.stat() if target.exists() else None
    temp = target.with_suffix('.new')
    temp.unlink(missing_ok=True)
    try:
        private_write(temp, payload)
        if uid is not None and gid is not None:
            os.chown(temp, uid, gid)
        elif prior_stat is not None:
            os.chown(temp, prior_stat.st_uid, prior_stat.st_gid)
        os.replace(temp, target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return {'reviewer_file': str(target), 'configured': True}

def verify_reviewer_passphrase(path, passphrase):
    """Verify a submitted reviewer passphrase in constant time."""
    if not path or not isinstance(passphrase, str) or not passphrase or len(passphrase) > 256:
        return False
    target = Path(path)
    if not target.is_file():
        return False
    try:
        cfg = json.loads(target.read_text())
        if cfg.get('version') != 1 or cfg.get('kdf') != 'scrypt':
            return False
        salt = bytes.fromhex(cfg['salt_hex'])
        expected = bytes.fromhex(cfg['hash_hex'])
        derived = hashlib.scrypt(
            passphrase.encode('utf-8'),
            salt=salt,
            n=int(cfg['n']),
            r=int(cfg['r']),
            p=int(cfg['p']),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except (OSError, ValueError, KeyError, TypeError):
        return False

def issue(credentials,client_output,name,projects,scopes,url,capture=False):
    if set(scopes)-{'read','write','review','export'}: raise Invalid('unknown client permission')
    if '*' in projects and ('review' not in scopes or 'export' not in scopes):
        raise Invalid('wildcard projects reserved for explicit reviewer/export administration')
    source=Path(credentials)
    config=json.loads(source.read_text()) if source.exists() else {'clients':[]}
    if any(x['id']==name for x in config['clients']): raise Invalid('client identifier already exists')
    token=secrets.token_urlsafe(32)
    client={'enabled':True,'capture_enabled':capture,'url':url,'token':token,'projects':projects,
            'classifications':['synthetic'],'timeout_seconds':3}
    if url.startswith('http://127.0.0.1:'): client['allow_loopback_http']=True
    private_write(client_output,client)
    config['clients'].append({'id':name,'sha256':hashlib.sha256(token.encode()).hexdigest(),'enabled':True,'scopes':scopes,'projects':projects})
    prior_stat=source.stat() if source.exists() else None
    temp=source.with_suffix('.new')
    try:
        private_write(temp,config)
        if prior_stat: os.chown(temp,prior_stat.st_uid,prior_stat.st_gid)
        os.replace(temp,source)
    except Exception:
        Path(client_output).unlink(missing_ok=True); raise
    return {'client_id':name,'credential_file':str(client_output),'scopes':scopes,'projects':projects}

def revoke(credentials,name):
    source=Path(credentials); config=json.loads(source.read_text())
    matches=[x for x in config['clients'] if x['id']==name]
    if not matches: raise Invalid('unknown client identifier')
    for row in matches: row['enabled']=False
    prior_stat=source.stat() if source.exists() else None
    temp=source.with_suffix('.new'); private_write(temp,config); os.chown(temp,source.stat().st_uid,source.stat().st_gid); os.replace(temp,source)
    return {'client_id':name,'revoked':True}

def restore(snapshot,destination):
    source=Path(snapshot); target=Path(destination)
    if target.exists() or Path(str(target)+'-wal').exists(): raise Invalid('restore destination must be new and offline')
    with closing(sqlite3.connect(f'file:{source.resolve()}?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchone():
            raise Invalid('invalid snapshot')
        target.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); os.close(fd)
        try:
            with closing(sqlite3.connect(target)) as out: db.backup(out)
        except Exception:
            target.unlink(missing_ok=True); raise
    return {'restored':str(target),'integrity':'ok'}
