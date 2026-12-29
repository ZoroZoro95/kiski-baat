"""Vercel HTTP entry point, copied into the isolated build at api/live.py."""
import json
import sys
import time
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0,str(Path(__file__).parent/'_lib'))
from runner import live

# Extra burst protection per warm process, never used as a shared billing limit.
recent = []
lock = threading.Lock()


def allow():
    now = time.monotonic()
    with lock:
        recent[:] = [start for start in recent if start>now-60]
        if len(recent)>=30:
            return False
        recent.append(now)
        return True


class handler(BaseHTTPRequestHandler):
    def reply(self,status,data):
        content = json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Cache-Control','private, no-store')
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        self.reply(405,{'error':'Use a confirmed live request.'})

    def do_POST(self):
        host = self.headers.get('Host','')
        if not host or self.headers.get('Origin')!='https://'+host or self.headers.get('Content-Type')!='application/json':
            return self.reply(403,{'error':'Use the hosted studio.'})
        token = self.headers.get('X-Sarvam-Key','')
        if not token:
            return self.reply(401,{'error':'Enter your own Sarvam key in Live mode.'})
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0<n<=900000:
                raise ValueError
            body = json.loads(self.rfile.read(n))
            op = body['operation']
            if op not in ('draft','render','check','agent') or not isinstance(body['data'],dict):
                raise ValueError
        except (ValueError,KeyError,TypeError):
            return self.reply(400,{'error':'Invalid request or recording too large.'})
        if not allow():
            return self.reply(429,{'error':'Busy. Wait a minute before starting another task.'})
        try:
            output = live.run(op,body['data'],token)
        except Exception as exc:
            code = getattr(exc,'status_code',None)
            message = ('Check key permissions and model access.' if code in (401,403)
                       else 'Check the script, audio, model access and Sarvam usage before trying again.')
            return self.reply(422 if isinstance(exc,ValueError) else 502,{'error':message})
        self.reply(200,output)
