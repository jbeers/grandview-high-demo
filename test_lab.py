import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import server


class LabTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.board = server.Board({'users': server.ELEMENTS[:2]}, self.root)
        for user in self.board.users:
            (self.root / user / 'work/web').mkdir(parents=True)
        self.web = self.root / 'neon/work/web/test.html'

    def test_roster(self):
        self.assertEqual(len(set(server.ELEMENTS)), 36)
        for user in server.ELEMENTS:
            self.assertRegex(user, r'^[a-z]{1,8}$')

    def test_sessions(self):
        listing = 'sshd: neon@pts/2\nsshd: neon@pts/3\nsshd: gold [priv]\nsshd: root@pts/1'
        with patch('server.subprocess.check_output', return_value=listing):
            state = {'phase': 'practice'}
            self.assertEqual(self.board.sample(state, server.online())['online'], ['neon'])
            self.assertEqual(self.board.sample(state, set())['online'], [])

    def test_private_scores_in_write_order_and_reset(self):
        race = {'phase': 'race', 'target': 'WIN_THE_GAME.txt', 'start': 0}
        a, b = [self.root / u / 'work' / race['target'] for u in self.board.users]
        a.write_text('gold\n')
        self.assertEqual(self.board.sample(race, {'neon'})['results'], [])
        a.write_text('gold\nneon\n')
        b.write_text('gold\n')
        os.utime(a, (2, 2))
        os.utime(b, (1, 1))
        results = [['gold', 1.0], ['neon', 2.0]]
        self.assertEqual(self.board.sample(race, set())['results'], results)
        b.write_text('')
        self.assertEqual(self.board.sample(race, set())['results'], results)
        self.assertEqual(self.board.sample({'phase': 'ready'}, set())['results'], [])

    def test_public_http(self):
        self.web.write_text('<h1>Pizza</h1>')
        status = json.dumps(self.board.sample({'phase': 'practice'}, set())).encode()
        with patch.multiple(server, board=self.board, snapshot=status, create=True), \
                server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                def get(path):
                    return urllib.request.urlopen(f'http://127.0.0.1:{http.server_port}{path}', timeout=2)
                home = get('/').read()
                self.assertIn(b'href="/slides"', home)
                self.assertIn(b'href="/site/neon/"', home)
                self.assertIn(b'href="/site/gold/"', home)
                self.assertNotIn(b'/site/iron/', home)
                self.assertIn(b'/deck.js', get('/slides').read())
                self.assertIn(b'web/test.html', get('/site/gold/').read())
                with get('/site/neon/') as page:
                    self.assertEqual(page.read(), self.web.read_bytes())
                    self.assertIn('sandbox', page.headers['Content-Security-Policy'])
                self.assertEqual(json.load(get('/status'))['published'], ['neon'])
                url = '/site/neon/test.html'
                with get(url) as response:
                    self.assertEqual(response.read(), self.web.read_bytes())
                    self.assertIn('sandbox', response.headers['Content-Security-Policy'])
                for path in ['/site/iron/', '/site/gold/test.html', '/site/neon/../secret', '/roundctl', '/status/go']:
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        get(path)
                    self.assertEqual(error.exception.code, 404)
                self.web.unlink()
                self.web.symlink_to(__file__)
                with self.assertRaises(urllib.error.HTTPError):
                    get(url)
                self.web.unlink()
                os.mkfifo(self.web)
                with self.assertRaises(urllib.error.HTTPError):
                    get(url)
            finally:
                http.shutdown()
