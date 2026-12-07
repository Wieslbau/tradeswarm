"""Trading-Engine – verbindet Markt, Agenten und Portfolio."""
from __future__ import annotations

import threading

from .config import Config
from .market import MarketSimulator
from .strategies import SwarmConsensusAgent, build_swarm


class Engine:
    def __init__(self, config: Config | None = None):
        self.config = config or Config()
        self.market = MarketSimulator(self.config)
        self.agents = build_swarm(self.config.start_capital, self.config.fee_pct)
        self.lock = threading.Lock()
        self._control = threading.RLock()
        self.running = False
        self.speed = 1.0  # 1.0 = normal, 2.0 = doppelt so schnell
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.all_trades: list[dict] = []

    # -- Kernschritt ------------------------------------------------------
    def step(self) -> None:
        with self.lock:
            self.market.tick()
            tick = self.market.tick_count
            # 1) Signale aller Agenten sammeln (für Swarm Consensus)
            votes: dict[str, list[str]] = {}
            all_signals: dict[str, list] = {}
            for agent in self.agents:
                if isinstance(agent, SwarmConsensusAgent):
                    continue
                signals = agent.decide(self.market)
                all_signals[agent.name] = signals
                for s in signals:
                    votes.setdefault(s.symbol, []).append(s.action)
            # 2) Consensus-Agent mit Votes füttern
            for agent in self.agents:
                if isinstance(agent, SwarmConsensusAgent):
                    agent._votes = votes
                    all_signals[agent.name] = agent.decide(self.market)
            # 3) Signale ausführen
            for agent in self.agents:
                for signal in all_signals.get(agent.name, []):
                    trade = agent.execute(signal, self.market, tick)
                    if trade:
                        self.all_trades.append({
                            "agent": agent.name, "color": agent.color, **trade.to_dict(),
                        })
                agent.equity_history.append(agent.equity(self.market))
                if len(agent.equity_history) > self.config.history_length:
                    agent.equity_history.pop(0)
            if len(self.all_trades) > 500:
                self.all_trades = self.all_trades[-500:]

    # -- Live-Loop --------------------------------------------------------
    def start(self) -> None:
        with self._control:
            if self.running:
                return
            self._stop.clear()
            self.running = True
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.step()
            if self._stop.wait(self.config.tick_interval / self.speed):
                break

    def pause(self) -> None:
        with self._control:
            self._stop.set()
            if self._thread is not None:
                self._thread.join()
                self._thread = None
            self.running = False

    def set_speed(self, speed: float) -> None:
        if not 0.1 <= speed <= 10:
            raise ValueError("Geschwindigkeit muss zwischen 0,1 und 10 liegen")
        with self._control:
            self.speed = speed

    def reset(self, start_capital: float | None = None) -> None:
        if start_capital is not None and not 1 <= start_capital <= 1_000_000_000:
            raise ValueError("Startkapital muss zwischen 1 und 1.000.000.000 liegen")
        with self._control:
            was_running = self.running
            self.pause()
            with self.lock:
                if start_capital is not None:
                    self.config.start_capital = start_capital
                self.market = MarketSimulator(self.config)
                self.agents = build_swarm(self.config.start_capital, self.config.fee_pct)
                self.all_trades = []
            if was_running:
                self.start()

    # -- Snapshot für API / Dashboard -------------------------------------
    def snapshot(self) -> dict:
        with self.lock:
            agents = [a.snapshot(self.market) for a in self.agents]
            agents_sorted = sorted(agents, key=lambda a: a["equity"], reverse=True)
            total_equity = sum(a["equity"] for a in agents)
            total_start = self.config.start_capital * len(agents)
            return {
                "tick": self.market.tick_count,
                "running": self.running,
                "speed": self.speed,
                "total_equity": round(total_equity, 2),
                "total_pnl_pct": round((total_equity - total_start) / total_start * 100, 2) if total_start else 0.0,
                "best_agent": agents_sorted[0]["name"] if agents_sorted else None,
                "market": self.market.snapshot(),
                "agents": agents_sorted,
                "trades": self.all_trades[-30:][::-1],
            }

    def leaderboard(self) -> list[dict]:
        snap = self.snapshot()
        return [
            {"rank": i + 1, "name": a["name"], "equity": a["equity"],
             "pnl_pct": a["pnl_pct"], "win_rate": a["win_rate"],
             "trades": a["trades_count"]}
            for i, a in enumerate(snap["agents"])
        ]
