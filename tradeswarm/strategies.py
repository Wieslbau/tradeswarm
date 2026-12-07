"""Handels-Agenten (Strategien) des TradeSwarm.

Jeder Agent ist eine eigenständige Strategie mit eigenem Portfolio.
Die Engine fragt jeden Tick alle Agenten nach Signalen und führt sie aus.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .market import MarketSimulator


@dataclass
class Signal:
    symbol: str
    action: str  # "buy" | "sell"
    size_pct: float  # Anteil des verfügbaren Kapitals (0..1)
    reason: str = ""


@dataclass
class Position:
    qty: float = 0.0
    avg_price: float = 0.0


@dataclass
class Trade:
    tick: int
    symbol: str
    action: str
    qty: float
    price: float
    pnl: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "tick": self.tick, "symbol": self.symbol, "action": self.action,
            "qty": round(self.qty, 4), "price": round(self.price, 2),
            "pnl": round(self.pnl, 2), "reason": self.reason,
        }


class Agent:
    """Basis-Klasse für alle Agenten."""

    name = "Agent"
    description = ""
    color = "#888888"

    def __init__(self, start_capital: float, fee_pct: float = 0.001):
        self.cash = start_capital
        self.start_capital = start_capital
        self.fee_pct = fee_pct
        self.positions: dict[str, Position] = {}
        self.equity_history: list[float] = [start_capital]
        self.trades: list[Trade] = []
        self.trade_count = 0
        self.wins = 0
        self.losses = 0

    # -- Portfolio -------------------------------------------------------
    def equity(self, market: MarketSimulator) -> float:
        total = self.cash
        for sym, pos in self.positions.items():
            asset = market.get(sym)
            if asset and pos.qty:
                total += pos.qty * asset.price
        return total

    def execute(self, signal: Signal, market: MarketSimulator, tick: int) -> Trade | None:
        if signal.action not in ("buy", "sell") or not 0 < signal.size_pct <= 1:
            return None
        asset = market.get(signal.symbol)
        if asset is None:
            return None
        price = asset.price
        pos = self.positions.setdefault(signal.symbol, Position())
        if signal.action == "buy":
            budget = self.cash * signal.size_pct
            if budget <= 0:
                return None
            qty = budget / price
            cost = qty * price * (1 + self.fee_pct)
            if cost > self.cash:
                qty = self.cash / (price * (1 + self.fee_pct))
                cost = self.cash
            self.cash -= cost
            pos.avg_price = (pos.avg_price * pos.qty + cost) / (pos.qty + qty) if pos.qty else cost / qty
            pos.qty += qty
            trade = Trade(tick, signal.symbol, "buy", qty, price, 0.0, signal.reason)
        else:  # sell
            if pos.qty <= 0:
                return None
            qty = min(pos.qty * signal.size_pct, pos.qty)
            proceeds = qty * price * (1 - self.fee_pct)
            self.cash += proceeds
            pnl = proceeds - pos.avg_price * qty
            if pnl >= 0:
                self.wins += 1
            else:
                self.losses += 1
            pos.qty -= qty
            trade = Trade(tick, signal.symbol, "sell", qty, price, pnl, signal.reason)
        self.trade_count += 1
        self.trades.append(trade)
        if len(self.trades) > 200:
            self.trades.pop(0)
        return trade

    # -- Strategie -------------------------------------------------------
    def decide(self, market: MarketSimulator) -> list[Signal]:
        raise NotImplementedError

    def snapshot(self, market: MarketSimulator) -> dict:
        eq = self.equity(market)
        pnl_pct = (eq - self.start_capital) / self.start_capital * 100 if self.start_capital else 0.0
        total_trades = self.wins + self.losses
        win_rate = (self.wins / total_trades * 100) if total_trades else 0.0
        return {
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "cash": round(self.cash, 2),
            "equity": round(eq, 2),
            "pnl_pct": round(pnl_pct, 2),
            "wins": self.wins,
            "losses": self.losses,
            "win_rate": round(win_rate, 1),
            "trades_count": self.trade_count,
            "positions": [
                {"symbol": s, "qty": round(p.qty, 4),
                 "value": round(p.qty * market.get(s).price, 2) if market.get(s) else 0.0}
                for s, p in self.positions.items() if p.qty > 1e-9
            ],
            "equity_history": [round(e, 2) for e in self.equity_history[-120:]],
            "recent_trades": [t.to_dict() for t in self.trades[-8:]],
        }


# ---------------------------------------------------------------------------
# Konkrete Strategien
# ---------------------------------------------------------------------------

class MomentumAgent(Agent):
    name = "Momentum"
    description = "Kauft bei Aufwärtstrend, verkauft bei Abwärtstrend (20-Tick-Vergleich)."
    color = "#22c55e"

    def decide(self, market):
        signals = []
        for sym, asset in market.assets.items():
            if len(asset.history) < 25:
                continue
            recent = asset.history[-1]
            past = asset.history[-21]
            momentum = (recent - past) / past if past else 0
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            if momentum > 0.015 and not has:
                signals.append(Signal(sym, "buy", 0.5, f"Momentum +{momentum*100:.1f}%"))
            elif momentum < -0.015 and has:
                signals.append(Signal(sym, "sell", 1.0, f"Momentum {momentum*100:.1f}%"))
        return signals


class MeanReversionAgent(Agent):
    name = "Mean Reversion"
    description = "Kauft nach starken Rücksetzern, verkauft nach Übertreibungen (RSI-ähnlich)."
    color = "#3b82f6"

    def decide(self, market):
        signals = []
        for sym, asset in market.assets.items():
            if len(asset.history) < 15:
                continue
            window = asset.history[-15:]
            avg = sum(window) / len(window)
            deviation = (asset.price - avg) / avg if avg else 0
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            if deviation < -0.02 and not has:
                signals.append(Signal(sym, "buy", 0.5, f"Abweichung {deviation*100:.1f}% unter Mittel"))
            elif deviation > 0.02 and has:
                signals.append(Signal(sym, "sell", 1.0, f"Abweichung {deviation*100:.1f}% über Mittel"))
        return signals


class TrendFollowerAgent(Agent):
    name = "Trend Follower"
    description = "Moving-Average-Crossover (schnell 5 / langsam 20 Ticks)."
    color = "#f59e0b"

    def decide(self, market):
        signals = []
        for sym, asset in market.assets.items():
            if len(asset.history) < 25:
                continue
            fast = sum(asset.history[-5:]) / 5
            slow = sum(asset.history[-20:]) / 20
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            if fast > slow and not has:
                signals.append(Signal(sym, "buy", 0.6, "MA-Crossover bullisch"))
            elif fast < slow and has:
                signals.append(Signal(sym, "sell", 1.0, "MA-Crossover bärisch"))
        return signals


class RSIAgent(Agent):
    name = "RSI Hunter"
    description = "Handelt nach RSI (14): kauft unter 30, verkauft über 70."
    color = "#a855f7"

    @staticmethod
    def _rsi(prices: list[float], period: int = 14) -> float:
        if len(prices) < period + 1:
            return 50.0
        gains, losses = [], []
        for i in range(1, period + 1):
            diff = prices[-i] - prices[-i - 1]
            (gains if diff > 0 else losses).append(abs(diff))
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        if avg_loss == 0:
            return 100.0 if avg_gain else 50.0
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def decide(self, market):
        signals = []
        for sym, asset in market.assets.items():
            rsi = self._rsi(asset.history)
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            if rsi < 30 and not has:
                signals.append(Signal(sym, "buy", 0.5, f"RSI {rsi:.0f} überverkauft"))
            elif rsi > 70 and has:
                signals.append(Signal(sym, "sell", 1.0, f"RSI {rsi:.0f} überkauft"))
        return signals


class NoiseAgent(Agent):
    name = "Noise (Baseline)"
    description = "Zufalls-Baseline zum Vergleich – kein echtes Signal."
    color = "#64748b"

    def __init__(self, start_capital, fee_pct=0.001):
        super().__init__(start_capital, fee_pct)
        self.rng = random.Random(123)

    def decide(self, market):
        signals = []
        for sym in market.assets:
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            r = self.rng.random()
            if r < 0.02 and not has:
                signals.append(Signal(sym, "buy", 0.4, "Zufall"))
            elif r > 0.98 and has:
                signals.append(Signal(sym, "sell", 1.0, "Zufall"))
        return signals


class SwarmConsensusAgent(Agent):
    name = "Swarm Consensus"
    description = "Aggregiert die Signale aller anderen Agenten – Schwarm-Intelligenz."
    color = "#ef4444"

    def __init__(self, start_capital, fee_pct=0.001):
        super().__init__(start_capital, fee_pct)
        self._votes: dict[str, list[str]] = {}

    def decide(self, market):
        # Nutzt die letzten Trades der anderen Agenten als Stimmungsbild.
        # (Wird von der Engine vor decide() mit votes befüllt.)
        signals = []
        for sym, votes in self._votes.items():
            buys = votes.count("buy")
            sells = votes.count("sell")
            pos = self.positions.get(sym)
            has = pos is not None and pos.qty > 0
            if buys >= 2 and not has:
                signals.append(Signal(sym, "buy", 0.6, f"Schwarm: {buys} Kauf-Signale"))
            elif sells >= 2 and has:
                signals.append(Signal(sym, "sell", 1.0, f"Schwarm: {sells} Verkauf-Signale"))
        return signals


def build_swarm(start_capital: float, fee_pct: float) -> list[Agent]:
    return [
        MomentumAgent(start_capital, fee_pct),
        MeanReversionAgent(start_capital, fee_pct),
        TrendFollowerAgent(start_capital, fee_pct),
        RSIAgent(start_capital, fee_pct),
        NoiseAgent(start_capital, fee_pct),
        SwarmConsensusAgent(start_capital, fee_pct),
    ]
