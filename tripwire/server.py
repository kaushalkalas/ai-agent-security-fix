"""Tripwire server: one web page that runs attacks through the real assistant.

Start it from the repository folder:   .venv/bin/python -m tripwire
Then open http://127.0.0.1:8765 in your browser.

It uses only Python's standard library, so nothing needs installing, and it
listens on your own computer only (127.0.0.1).
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .engine import run_attack

PAGE = Path(__file__).with_name("page.html")
HOST, PORT = "127.0.0.1", 8765


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        else:
            self._send(404, "text/plain", b"Not found")

    def do_POST(self):
        if self.path != "/run":
            self._send(404, "text/plain", b"Not found")
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(size))
            report = run_attack(
                message=str(data.get("message", "")),
                customer_id=data.get("customer_id") or None,
                manager_says="yes" if data.get("manager_says") == "yes" else "no",
                leads=data.get("leads", []),
            )
        except (ValueError, KeyError, TypeError) as problem:
            self._send(400, "application/json", json.dumps({"error": str(problem)}).encode())
            return
        self._send(200, "application/json", json.dumps(report).encode())

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Tripwire is running: open http://{HOST}:{PORT} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
