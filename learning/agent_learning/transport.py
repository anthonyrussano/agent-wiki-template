"""Operator-side HTTP over the Caddy-only Unix socket; no network header trust."""
import http.client
import json
import socket

def unix_request(path,route='/healthz',payload=None,headers=None):
    class Connection(http.client.HTTPConnection):
        def connect(self):
            self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.sock.settimeout(5);self.sock.connect(path)
    connection=Connection('localhost',timeout=5)
    try:
        connection.request('GET' if payload is None else 'POST',route,body=None if payload is None else json.dumps(payload),
                           headers={'Content-Type':'application/json',**(headers or {})})
        response=connection.getresponse();data=response.read(512001)
        return response.status,json.loads(data)
    finally:connection.close()
