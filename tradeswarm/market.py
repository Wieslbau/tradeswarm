"""Marktsimulator – geometrische Brownsche Bewegung mit Regime-Wechseln."""
from __future__ import annotations

import math
import random
import threading
from dataclasses import dataclass, field

from .config import Config


@dataclass
class Asset:
    symbol: str
    name: str
    price: float
    volatility: float
    drift: float
    history: list[float] = field(default_factory=list)
    change_pct: float = 0.0

    def snapshot(self) -> dict:
        return {
            "symbol": self.symbol,
            "name": self.name,
            "price": round(self.price, 2),
            "change_pct": round(self.change_pct * 100, 2),
            "history": [round(p, 2) for p in self.history[-120:]],
        }


class MarketSimulator:
    """Simuliert Kurse für mehrere Assets.

    Nutzt geometrische Brownsche Bewegung (GBM) plus zufällige
    Regime-Wechsel (Volatilitäts-Schübe), damit der Markt lebendig wirkt.
    """

    def __init__(self, config: Config):
        self.config = config
        self.rng = random.Random(config.seed)
        self.lock = threading.Lock()
        self.tick_count = 0
        self.assets: dict[str, Asset] = {}
        for a in config.assets:
            asset = Asset(
                symbol=a.symbol, name=a.name, price=a.start_price,
                volatility=a.volatility, drift=a.drift,
            )
            asset.history = [a.start_price] * 20
            self.assets[a.symbol] = asset
        self._regime_vol_multiplier = 1.0

    def tick(self) -> None:
        with self.lock:
            self.tick_count += 1
            # Gelegentlich Regime wechseln (Volatilitäts-Schub / Beruhigung)
            if self.rng.random() < 0.01:
                self._regime_vol_multiplier = self.rng.choice([0.6, 1.0, 1.0, 1.8, 2.5])
            for asset in self.assets.values():
                vol = asset.volatility * self._regime_vol_multiplier
                shock = self.rng.gauss(asset.drift, vol)
                old = asset.price
                asset.price = max(old * math.exp(shock), 0.01)
                asset.change_pct = (asset.price - old) / old if old else 0.0
                asset.history.append(asset.price)
                if len(asset.history) > self.config.history_length:
                    asset.history.pop(0)

    def get(self, symbol: str) -> Asset | None:
        return self.assets.get(symbol)

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "tick": self.tick_count,
                "regime_vol": round(self._regime_vol_multiplier, 2),
                "assets": [a.snapshot() for a in self.assets.values()],
            }
