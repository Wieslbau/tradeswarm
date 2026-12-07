"""Lokaler Web-Server für das Simulations-Dashboard (Standardbibliothek)."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .engine import Engine

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class Handler(BaseHTTPRequestHandler):
    engine: Engine

    def _send_json(self, data, status=200):
        body = json.dumps(data, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            path = STATIC_DIR / "index.html"
            if not path.is_file():
                self.send_error(404)
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/state":
            self._send_json(self.engine.snapshot())
        elif self.path == "/api/health":
            self._send_json({"status": "ok", "version": "1.0.0"})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/api/control":
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            self._send_json({"error": "Origin nicht erlaubt"}, 403)
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json({"error": "application/json erforderlich"}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Ungültige Nachrichtengröße")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("JSON-Objekt erforderlich")
            action = payload.get("action")
            if action == "start":
                self.engine.start()
            elif action == "pause":
                self.engine.pause()
            elif action == "reset":
                capital = payload.get("capital")
                if isinstance(capital, bool):
                    raise ValueError("Ungültiges Startkapital")
                self.engine.reset(float(capital) if capital is not None else None)
            elif action == "speed":
                speed = payload.get("speed")
                if isinstance(speed, bool):
                    raise ValueError("Ungültige Geschwindigkeit")
                self.engine.set_speed(float(speed))
            else:
                raise ValueError("Unbekannte Aktion")
        except (ValueError, TypeError, UnicodeDecodeError) as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        self._send_json(self.engine.snapshot())

    def log_message(self, fmt, *args):
        pass


def make_server(engine: Engine, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    class BoundHandler(Handler):
        pass
    BoundHandler.engine = engine
    return ThreadingHTTPServer((host, port), BoundHandler)


def serve(engine: Engine, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = make_server(engine, host, port)
    print(f"🐝 TradeSwarm Dashboard läuft auf http://{host}:{port}", flush=True)
    print("   Beenden mit STRG+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")
    finally:
        engine.pause()
        server.server_close()
