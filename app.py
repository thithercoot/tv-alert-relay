#!/usr/bin/env python3
"""TradingView webhook relay. Forwards POSTs to a Cursor routine webhook."""

from __future__ import annotations

import hmac
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

FORWARD_URL = os.environ.get(
    "FORWARD_URL",
    "https://api2.cursor.sh/automations/webhook/0511d5c8-df3c-5c58-8fe4-70a7c2df5f8f",
)
FORWARD_SECRET = os.environ.get("FORWARD_SECRET", "")
PATH_TOKEN = os.environ.get("PATH_TOKEN", "")
PORT = int(os.environ.get("PORT", "10000"))
FORWARD_TIMEOUT = float(os.environ.get("FORWARD_TIMEOUT", "20"))


def _die(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
    raise SystemExit(1)


if not FORWARD_SECRET:
    _die("FORWARD_SECRET is not set")
if not PATH_TOKEN:
    _die("PATH_TOKEN is not set")
if not FORWARD_URL:
    _die("FORWARD_URL is not set")


def _tokens_equal(a: str, b: str) -> bool:
    if len(a) != len(b):
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def forward(raw_body: str) -> int:
    payload = {
        "source": "tradingview",
        "body": raw_body,
        "received_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    req = Request(
        FORWARD_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {FORWARD_SECRET}",
            "Content-Type": "application/json",
            "User-Agent": "tv-alert-relay/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=FORWARD_TIMEOUT) as resp:
            return int(resp.status)
    except HTTPError as e:
        return int(e.code)
    except (URLError, TimeoutError, OSError):
        return 0


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        # Request line only; never headers or body.
        sys.stderr.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] in ("/", "/health"):
            self._send(200, b"ok", "text/plain; charset=utf-8")
            return
        self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        expected = "/tv/" + PATH_TOKEN
        if not _tokens_equal(path, expected):
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return

        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = 0
        if length < 0 or length > 1_000_000:
            self._send(413, b"payload too large", "text/plain; charset=utf-8")
            return
        raw = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""

        upstream_status = forward(raw)
        sys.stderr.write(
            "%s - forwarded POST /tv/<token> upstream_status=%s\n"
            % (self.log_date_time_string(), upstream_status)
        )
        body = json.dumps({"ok": True, "upstream_status": upstream_status}).encode("utf-8")
        self._send(200, body, "application/json")


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"tv-alert-relay listening on 0.0.0.0:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
