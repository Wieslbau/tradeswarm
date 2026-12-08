"""Zentrale Konfiguration für TradeSwarm."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AssetConfig:
    symbol: str
    name: str
    start_price: float
    volatility: float  # Volatilität pro Tick (z. B. 0.012 = 1,2 %)
    drift: float = 0.0002  # Drift pro Tick


@dataclass
class Config:
    start_capital: float = 10_000.0
    tick_interval: float = 0.5  # Sekunden zwischen Ticks (Live-Modus)
    history_length: int = 500
    seed: int | None = 42
    fee_pct: float = 0.001  # 0,1 % Gebühr pro Trade
    assets: list[AssetConfig] = field(default_factory=lambda: [
        AssetConfig("BTC", "Bitcoin", 67_000.0, 0.008),
        AssetConfig("ETH", "Ethereum", 3_500.0, 0.010),
        AssetConfig("AAPL", "Apple Inc.", 210.0, 0.006),
        AssetConfig("TSLA", "Tesla Inc.", 250.0, 0.014),
        AssetConfig("NVDA", "NVIDIA Corp.", 880.0, 0.012),
        AssetConfig("SPY", "S&P 500 ETF", 520.0, 0.004),
    ])
