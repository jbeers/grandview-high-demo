"""Read-only classroom dashboard. Run without arguments for a local rehearsal."""
import json
import os
import re
import stat
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path('/srv/cloudlab')
STATE = ROOT / 'round.json'
ELEMENTS = """neon gold iron zinc helium carbon copper silver oxygen argon sulfur tin
boron xenon cobalt nickel radon iodine lead sodium lithium silicon radium krypton
mercury barium calcium osmium cesium bromine gallium indium iridium uranium bismuth platinum""".split()
PAGES = {'/slides': ('index.html', 'text/html'), '/deck.css': ('deck.css', 'text/css'),
         '/deck.js': ('deck.js', 'text/javascript')}


def read_regular(path):
    # Students control the filename inside web/. Never follow links or block on pipes.
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as f:
            info = os.fstat(f.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_size <= 65536:
                return f.read(65536), info.st_mtime_ns
    except OSError:
        pass
    return None, None


def online():
    # The dedicated Ubuntu 24.04 sshd changes its child process title on PTY login.
    processes = subprocess.check_output(['ps', '-eo', 'args='], text=True, errors='replace')
    return set(re.findall(r'^sshd: ([a-z]+)@pts/', processes, re.M))


class Board:
    def __init__(self, config, root=ROOT):
        self.config = config
        self.root = root
        self.users = config['users']
        self.round = None
        self.finish = {}

    def sample(self, state, active):
        if state != self.round:
            self.round = state
            self.finish.clear()
        published = []
        for user in self.users:
            work = self.root / user / 'work'
            if read_regular(work / 'web/test.html')[0] is not None:
                published.append(user)
            if state['phase'] == 'race' and user not in self.finish:
                data, stamp = read_regular(work / state['target'])
                if data and user.encode() in data.splitlines():
                    self.finish[user] = max(0, stamp - state['start'])
        results = sorted(self.finish, key=self.finish.get)
        return {**self.config, 'users': self.users, 'online': sorted(active.intersection(self.users)),
                'published': published, 'phase': state['phase'],
                'results': [[u, round(self.finish[u] / 1e9, 2)] for u in results]}


def monitor():
    global snapshot
    while True:
        try:
            state = json.loads(STATE.read_text())
            snapshot = json.dumps(board.sample(state, online())).encode()
        except Exception as exc:
            snapshot = None
            print(exc, file=sys.stderr, flush=True)
        time.sleep(.5)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.partition('?')[0]
        mime = 'text/html'
        if path == '/':
            links = ''.join(f'<a href="/site/{user}/">{user}<span></span></a>' for user in board.users)
            body = (HERE / 'home.html').read_text().replace('<!-- accounts -->', links).encode()
        elif path in PAGES:
            name, mime = PAGES[path]
            body = (HERE / name).read_bytes()
        elif path == '/status':
            if snapshot is None:
                return self.send_error(503)
            mime, body = 'application/json', snapshot
        elif (match := re.fullmatch(r'/site/([a-z]+)/(?:test\.html)?', path)) and match[1] in board.users:
            body, _ = read_regular(board.root / match[1] / 'work/web/test.html')
            if body is None:
                if not path.endswith('/'):
                    return self.send_error(404, 'Save web/test.html first (maximum 64 KiB)')
                body = (f'<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
                        f'<title>{match[1]} | Cloud Lab</title><h1>{match[1]}</h1>'
                        '<p>No page published yet. Save <code>~/web/test.html</code> '
                        '(up to 64 KiB) over SSH, then refresh this page.</p>'
                        '<a href="/">Back to Cloud Lab</a></html>').encode()
        else:
            return self.send_error(404)
        self.send_response(200)
        if path.startswith('/site/'):
            self.send_header('Content-Security-Policy', "sandbox; default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-DNS-Prefetch-Control', 'off')
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    live = '--live' in sys.argv
    config = json.loads((ROOT / 'config.json').read_text()) if live else {
        'host': '203.0.113.42', 'origin': 'http://203.0.113.42', 'users': ELEMENTS[:24], 'preview': True, 'speaker': 'Jacob'}
    board = Board(config)
    snapshot = None
    if live:
        threading.Thread(target=monitor, daemon=True).start()
    else:
        snapshot = json.dumps(board.sample({'phase': 'practice'}, set(board.users[1:6]))).encode()
    port = int(os.environ.get('PORT', 8787))
    bind = os.environ.get('BIND_ADDRESS', '127.0.0.1')
    print(f'http://{bind}:{port}', flush=True)
    ThreadingHTTPServer((bind, port), Handler).serve_forever()
