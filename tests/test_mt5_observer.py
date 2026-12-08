import json
import threading
import unittest
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mt5_observer.server import MT5Observer, make_server


class FakeClient:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.calls = []

    def initialize(self):
        self.calls.append('initialize')
        return True

    def terminal_info(self):
        self.calls.append('terminal_info')
        return SimpleNamespace(connected=True)

    def account_info(self):
        self.calls.append('account_info')
        return SimpleNamespace(trade_mode=0, login=123456, balance=10000)


class ObserverTests(unittest.TestCase):
    def test_status_has_no_sensitive_data_or_order_calls(self):
        observer = MT5Observer('mt5', 8001, FakeClient)
        code, status = observer.status()
        self.assertEqual(code, 200)
        self.assertEqual(status, {'status':'ok', 'terminal_connected':True, 'account_mode':'demo', 'orders_enabled':False})
        self.assertEqual(observer._client.calls, ['initialize', 'terminal_info', 'account_info'])
        self.assertEqual(observer._client.kwargs, {'host': 'mt5', 'port': 8001, 'timeout': 5})
        self.assertNotIn('123456', json.dumps(status))
        observer.status()
        self.assertEqual(observer._client.calls.count('initialize'), 1)

    def test_failure_is_sanitized_and_retries(self):
        def failed(**kwargs):
            raise RuntimeError('sensitive details')
        observer = MT5Observer('mt5', 8001, failed)
        code, status = observer.status()
        self.assertEqual(code, 503)
        self.assertNotIn('sensitive', json.dumps(status))
        self.assertIsNone(observer._client)

    def test_real_and_unknown_modes(self):
        class Real(FakeClient):
            def account_info(self):
                return SimpleNamespace(trade_mode=2)
        class Unknown(FakeClient):
            def account_info(self):
                return None
        self.assertEqual(MT5Observer('x', 1, Real).status()[1]['account_mode'], 'real')
        self.assertEqual(MT5Observer('x', 1, Unknown).status()[1]['account_mode'], 'unknown')

    def test_http_is_read_only(self):
        server = make_server(MT5Observer('mt5', 8001, FakeClient), '127.0.0.1', 0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}'
            self.assertEqual(json.load(urlopen(base+'/api/status'))['account_mode'], 'demo')
            self.assertEqual(json.load(urlopen(base+'/health'))['service'], 'mt5-observer')
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(base+'/order', data=b'{}', method='POST'))
            self.assertEqual(error.exception.code, 501)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == '__main__':
    unittest.main()
