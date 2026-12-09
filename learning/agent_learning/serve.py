"""Select the private Unix proxy path or the optional token-mode TCP listener."""
import os
from pathlib import Path

def main():
    mode=os.environ.get('LEARNING_ACCESS_MODE','token')
    bind='0.0.0.0:8091'
    if mode=='trusted-lan':
        bind='unix:'+os.environ.get('LEARNING_SOCKET','/proxy/api.sock')
    os.execvp('gunicorn',['gunicorn','--bind',bind,'--umask','7','--workers','2','--threads','2',
        '--timeout','20','--worker-tmp-dir','/tmp','--error-logfile','-','agent_learning.api:create_app()'])
if __name__=='__main__':main()
