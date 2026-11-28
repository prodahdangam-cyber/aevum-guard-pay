"""Minimal local static server for AevumGuardPay web UI (zero dependencies)."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HTML_PATH = Path(__file__).resolve().parent / "index.html.txt"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_response(404)
            self.end_headers()
            return
        body = HTML_PATH.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(f"[web] {self.address_string()} - {fmt % args}")


def main():
    addr = ("127.0.0.1", 8787)
    print("Serving AevumGuardPay UI at http://127.0.0.1:8787/")
    HTTPServer(addr, Handler).serve_forever()


if __name__ == "__main__":
    main()
