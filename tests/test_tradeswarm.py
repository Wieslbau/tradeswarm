import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tradeswarm.config import Config
from tradeswarm.engine import Engine
from tradeswarm.market import MarketSimulator
from tradeswarm.server import make_server
from tradeswarm.strategies import Agent, RSIAgent, Signal


class SimulatorTests(unittest.TestCase):
    def test_reproducible(self):
        one, two = Engine(Config(seed=9)), Engine(Config(seed=9))
        for _ in range(100):
            one.step()
            two.step()
        self.assertEqual(one.snapshot(), two.snapshot())

    def test_fees_in_realized_profit_and_win_rate(self):
        market = MarketSimulator(Config())
        agent = Agent(10000, 0.001)
        buy = agent.execute(Signal('BTC', 'buy', 0.5), market, 1)
        self.assertIsNotNone(buy)
        sell = agent.execute(Signal('BTC', 'sell', 1), market, 2)
        self.assertLess(sell.pnl, 0)
        self.assertEqual(agent.losses, 1)
        self.assertAlmostEqual(agent.cash - 10000, sell.pnl)
        self.assertIsNone(agent.execute(Signal('BTC', 'invalid', 1), market, 3))
        self.assertIsNone(agent.execute(Signal('BTC', 'buy', -1), market, 3))

    def test_rsi_flat_prices(self):
        self.assertEqual(RSIAgent._rsi([10] * 15), 50)

    def test_pause_reset_and_restart(self):
        engine = Engine(Config(tick_interval=0.001))
        for _ in range(10):
            engine.start()
            engine.pause()
        engine.reset(1234)
        self.assertEqual(engine.snapshot()['tick'], 0)
        self.assertFalse(engine.running)
        self.assertEqual(engine.snapshot()['total_equity'], 1234 * 6)
        with self.assertRaises(ValueError):
            engine.reset(float('nan'))
        with self.assertRaises(ValueError):
            engine.set_speed(0)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.server = make_server(cls.engine, '127.0.0.1', 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.engine.pause()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, payload, path='/api/control', headers=None):
        return urlopen(Request(self.base + path, data=json.dumps(payload).encode(), headers=headers or {'Content-Type':'application/json'}, method='POST'))

    def test_dashboard_and_api(self):
        self.assertIn('TradeSwarm', urlopen(self.base).read().decode())
        data = json.load(urlopen(self.base + '/api/state'))
        self.assertEqual(len(data['agents']), 6)
        with self.post({'action':'speed','speed':2}) as response:
            self.assertEqual(json.load(response)['speed'], 2)
        with self.post({'action':'reset','capital':5000}) as response:
            self.assertEqual(json.load(response)['total_equity'], 30000)

    def test_invalid_input_and_origin(self):
        for payload in [{'action':'speed','speed':0}, {'action':'reset','capital':'nan'}, {'action':'nope'}]:
            with self.assertRaises(HTTPError) as err:
                self.post(payload)
            self.assertEqual(err.exception.code, 400)
        with self.assertRaises(HTTPError) as err:
            self.post({'action':'pause'}, headers={'Content-Type':'application/json','Origin':'https://evil.example'})
        self.assertEqual(err.exception.code, 403)
        with self.assertRaises(HTTPError) as err:
            self.post({'action':'pause'}, path='/anything')
        self.assertEqual(err.exception.code, 404)


if __name__ == '__main__':
    unittest.main()
