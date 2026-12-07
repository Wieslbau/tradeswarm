"""Command-Line-Interface für TradeSwarm."""
from __future__ import annotations

import argparse

from .config import Config
from .engine import Engine
from .server import serve


def run_demo(ticks: int, capital: float, seed: int) -> None:
    config = Config(start_capital=capital, seed=seed)
    engine = Engine(config)
    print(f"🐝 TradeSwarm Demo – {ticks} Ticks, Startkapital ${capital:,.0f} pro Agent\n")
    for _ in range(ticks):
        engine.step()
    snap = engine.snapshot()
    print(f"{'Rang':<5} {'Agent':<18} {'Equity':>12} {'PnL %':>8} {'Win-Rate':>9} {'Trades':>7}")
    print("-" * 65)
    for i, a in enumerate(snap["agents"], 1):
        print(f"{i:<5} {a['name']:<18} ${a['equity']:>11,.2f} {a['pnl_pct']:>+7.2f}% {a['win_rate']:>8.1f}% {a['trades_count']:>7}")
    print("-" * 65)
    print(f"Gesamt-Equity: ${snap['total_equity']:,.2f} ({snap['total_pnl_pct']:+.2f}%)  |  Bester Agent: {snap['best_agent']}")
    print(f"Ausgeführte Trades: {sum(a.trade_count for a in engine.agents)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="tradeswarm", description="TradeSwarm – Swarm Trading Simulator")
    parser.add_argument("--port", type=int, default=8000, help="Port für das Web-Dashboard (Standard: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Host für das Web-Dashboard (Standard: nur lokal)")
    parser.add_argument("--capital", type=float, default=10_000.0, help="Startkapital pro Agent")
    parser.add_argument("--seed", type=int, default=42, help="Zufalls-Seed für reproduzierbare Läufe")
    parser.add_argument("--demo", action="store_true", help="Nur Headless-Demo (kein Server)")
    parser.add_argument("--ticks", type=int, default=200, help="Ticks für die Demo")
    args = parser.parse_args(argv)

    if not 1 <= args.capital <= 1_000_000_000:
        parser.error("--capital muss zwischen 1 und 1.000.000.000 liegen")
    if not 0 <= args.ticks <= 1_000_000:
        parser.error("--ticks muss zwischen 0 und 1.000.000 liegen")
    if not 1 <= args.port <= 65535:
        parser.error("--port muss zwischen 1 und 65535 liegen")

    if args.demo:
        run_demo(args.ticks, args.capital, args.seed)
        return

    config = Config(start_capital=args.capital, seed=args.seed)
    engine = Engine(config)
    engine.start()
    serve(engine, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
