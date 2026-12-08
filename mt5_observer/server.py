"""Read-only MT5 connection observer. This process never submits orders."""
from __future__ import annotations

import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger("mt5-observer")


class MT5Observer:
    """One serialized RPC client; only query terminal and account mode."""

    def __init__(self, host: str, port: int, client_factory=None):
        self.host, self.port = host, port
        self.client_factory = client_factory
        self._client = None
        self._lock = threading.Lock()

    def status(self) -> tuple[int, dict]:
        with self._lock:
            try:
                if self._client is None:
                    if self.client_factory is None:
                        from mt5linux import MetaTrader5
                        self.client_factory = MetaTrader5
                    self._client = self.client_factory(
                        host=self.host, port=self.port, timeout=5,
                    )
                    if not self._client.initialize():
                        self._client = None
                        return 503, {"status": "unavailable", "reason": "terminal_initialization_failed"}
                terminal = self._client.terminal_info()
                account = self._client.account_info()
                if terminal is None:
                    self._client = None
                    return 503, {"status": "unavailable", "reason": "terminal_info_unavailable"}
                # MT5 account trade_mode: 0 demo, 1 contest, 2 real.
                mode = {0: "demo", 1: "contest", 2: "real"}.get(
                    getattr(account, "trade_mode", None), "unknown"
                )
                return 200, {
                    "status": "ok",
                    "terminal_connected": bool(getattr(terminal, "connected", False)),
                    "account_mode": mode,
                    "orders_enabled": False,
                }
            except Exception:
                # Avoid returning/logging credentials or detailed RPC exceptions.
                self._client = None
                log.warning("MT5 status unavailable")
                return 503, {"status": "unavailable", "reason": "mt5_unreachable"}


class Handler(BaseHTTPRequestHandler):
    observer: MT5Observer

    def do_GET(self):
        if self.path == "/health":
            code, body = 200, {"status": "ok", "service": "mt5-observer"}
        elif self.path == "/api/status":
            code, body = self.observer.status()
        else:
            self.send_error(404)
            return
        data = json.dumps(body, allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


def make_server(observer: MT5Observer, host="127.0.0.1", port=8084):
    class BoundHandler(Handler):
        pass
    BoundHandler.observer = observer
    return ThreadingHTTPServer((host, port), BoundHandler)


def main():
    logging.basicConfig(level=logging.INFO)
    observer = MT5Observer(os.environ.get("MT5_RPC_HOST", "mt5"), int(os.environ.get("MT5_RPC_PORT", "8001")))
    server = make_server(observer, "0.0.0.0", 8084)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
