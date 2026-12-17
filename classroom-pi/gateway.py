"""Loopback-only classroom relay. The provider key never enters a student jail."""
import http.client
import uuid
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MODEL = 'subq-savant-1.4-free'
BASE = '/inference/go/openai/v1'
HOST = 'opencode.ai'


def check_price():
    conn = http.client.HTTPSConnection(HOST, timeout=10)
    try:
        conn.request('GET', BASE + '/models')
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError('Model catalog unavailable')
        model = next(m for m in json.load(response)['data'] if m['id'] == MODEL)
        cost = model['cost']['text']
        if cost['input']['price'] != 0 or cost['output']['price'] != 0 or model['go']['training'] is not False:
            raise RuntimeError('Model pricing or training policy changed')
    finally:
        conn.close()


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(15)
        if self.path != '/v1/responses':
            return self.send_error(404)
        seat = seats.get(self.headers.get('Authorization'))
        if not seat:
            return self.send_error(403)
        if not seat.acquire(blocking=False):
            return self.send_error(429)
        try:
            if time.monotonic() >= expires:
                return self.send_error(503)
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 512 * 1024:
                    return self.send_error(413)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict) or data.get('model') != MODEL:
                    return self.send_error(403)
                tools = data.get('tools', [])
                if not isinstance(tools, list) or any(not isinstance(t, dict) or t.get('type') != 'function' for t in tools):
                    return self.send_error(400)
                body = {k: data[k] for k in ('input', 'instructions', 'reasoning', 'tools', 'stream') if k in data}
                body.update(model=MODEL, store=False, max_output_tokens=8192)
            except (ValueError, RecursionError):
                return self.send_error(400)
            # Namespace Pi's routing ID by seat without forwarding its local bearer token.
            session = uuid.uuid5(uuid.NAMESPACE_URL, self.headers['Authorization'] + ':' + self.headers.get('x-opencode-session', ''))
            self.forward(body, str(session))
        finally:
            seat.release()

    def forward(self, body, session):
        conn = http.client.HTTPSConnection(HOST, timeout=90)
        try:
            conn.request('POST', BASE + '/responses', json.dumps(body),
                         {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                          'x-opencode-session': session})
            response = conn.getresponse()
            if response.status != 200:
                return self.send_error(response.status if 400 <= response.status < 600 else 502)
            self.send_response(200)
            self.send_header('Content-Type', response.getheader('Content-Type'))
            self.end_headers()
            while chunk := response.read1(16384):
                self.wfile.write(chunk)
        finally:
            conn.close()


if __name__ == '__main__':
    credentials = Path(os.environ['CREDENTIALS_DIRECTORY'])
    key = (credentials / 'key').read_text().strip()
    if not key or not key.isascii() or not key.isprintable():
        raise SystemExit('Invalid API key')
    seats = {'Bearer ' + token: threading.Lock() for token in (credentials / 'seats').read_text().splitlines()}
    check_price()
    expires = time.monotonic() + 7200
    ThreadingHTTPServer(('127.0.0.1', 943), Gateway).serve_forever()
