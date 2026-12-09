#!/usr/bin/env python3
"""Python 3.9+ read-only client entrypoint; no pip dependencies on retrieval hosts."""
import argparse
import json
from agent_learning.client import start
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config',required=True);parser.add_argument('--project',required=True)
parser.add_argument('--query',default='');parser.add_argument('--wiki')
args=parser.parse_args()
print(json.dumps(start(args.config,args.project,args.query,args.wiki)))
