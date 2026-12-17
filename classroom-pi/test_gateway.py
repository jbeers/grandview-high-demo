import http.client
import json
import threading
import unittest
from unittest.mock import patch

import gateway


class GatewayTest(unittest.TestCase):
    def test_only_free_responses_reach_provider(self):
        with gateway.ThreadingHTTPServer(('127.0.0.1', 0), gateway.Gateway) as relay, \
                patch.multiple(gateway, seats={'Bearer local': threading.Lock()}, key='private',
                               expires=float('inf'), create=True), \
                patch('gateway.http.client.HTTPSConnection') as upstream:
            threading.Thread(target=relay.serve_forever, daemon=True).start()
            try:
                def post(model, token='local', **kwargs):
                    client = http.client.HTTPConnection('127.0.0.1', relay.server_port, timeout=3)
                    client.request('POST', '/v1/responses', json.dumps(dict(model=model, **kwargs)),
                                   {'Authorization': 'Bearer ' + token})
                    response = client.getresponse()
                    return response.status, response.read()

                self.assertEqual(post('paid')[0], 403)
                self.assertEqual(post(gateway.MODEL, 'wrong')[0], 403)
                self.assertEqual(post(gateway.MODEL, tools=[{'type': 'web_search'}])[0], 400)
                upstream.assert_not_called()
                reply = upstream.return_value.getresponse.return_value
                reply.status = 200
                reply.getheader.return_value = 'text/event-stream'
                reply.read1.side_effect = [b'data: ok\n\n', b'']
                self.assertEqual(post(gateway.MODEL, store=True), (200, b'data: ok\n\n'))
                _, path, body, headers = upstream.return_value.request.call_args.args
                self.assertEqual(path, gateway.BASE + '/responses')
                self.assertEqual(headers['Authorization'], 'Bearer private')
                self.assertTrue(headers['x-opencode-session'])
                self.assertNotIn('local', headers['x-opencode-session'])
                self.assertFalse(json.loads(body)['store'])
            finally:
                relay.shutdown()
