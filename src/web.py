"""
TrendScout AI - Private Web App (computer and phone over Tailscale)

Serves the dashboard and chat room. Safe defaults:
- Listens only on 127.0.0.1 unless TRENDSCOUT_HOST is set.
- Any address other than 127.0.0.1 REQUIRES APP_PASSCODE, or it will not start.
- With APP_PASSCODE set, every chat request must send the matching X-Passcode.
- GEMINI_API_KEY stays on this computer and is never sent to the browser.

Phone access: install Tailscale on both devices, then set TRENDSCOUT_HOST
to this computer's Tailscale address (starts with 100.). Only your own
Tailscale devices can reach that address.

Usage:
  export GEMINI_API_KEY=your-key
  export APP_PASSCODE=a-long-passphrase          # required for phone access
  export TRENDSCOUT_HOST=100.x.y.z               # your Tailscale IP
  python3 -m src.web
"""

import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src import chat, site

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY_BYTES = 16 * 1024
MAX_QUESTION_CHARS = 1000
MAX_ANSWER_CHARS = 4000
MAX_HISTORY_TURNS = 10
STATIC_FILES = {
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/icon-180.png": ("icon-180.png", "image/png"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
}


def passcode_ok(supplied, expected):
    return hmac.compare_digest((supplied or "").encode("utf-8"), expected.encode("utf-8"))


def make_handler(api_key, passcode):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body, content_type):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status, payload):
            self._send(status, json.dumps(payload), "application/json; charset=utf-8")

        def do_GET(self):
            self.path = self.path.split("?", 1)[0]  # ignore cache-busting query strings
            if self.path in ("/", "/index.html"):
                page = site.build_page(include_chat=True, require_passcode=bool(passcode))
                self._send(200, page, "text/html; charset=utf-8")
                return
            if self.path in STATIC_FILES:
                filename, content_type = STATIC_FILES[self.path]
                target = PUBLIC / filename
                if target.exists():
                    self._send(200, target.read_bytes(), content_type)
                    return
            self._send(404, "Not found", "text/plain; charset=utf-8")

        def do_POST(self):
            if self.path != "/api/chat":
                self._json(404, {"error": "Not found"})
                return
            if passcode and not passcode_ok(self.headers.get("X-Passcode"), passcode):
                self._json(401, {"error": "Wrong passcode."})
                return
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                self._json(415, {"error": "Send JSON."})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json(400, {"error": "Bad request."})
                return
            if length <= 0 or length > MAX_BODY_BYTES:
                self._json(413, {"error": "Message too large."})
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "Bad JSON."})
                return
            if not isinstance(body, dict):
                self._json(400, {"error": "Bad JSON."})
                return

            question = body.get("question")
            if not isinstance(question, str) or not question.strip():
                self._json(400, {"error": "Question is required."})
                return
            question = question.strip()[:MAX_QUESTION_CHARS]

            history = []
            raw_history = body.get("history", [])
            if isinstance(raw_history, list):
                for pair in raw_history[-MAX_HISTORY_TURNS:]:
                    if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
                        history.append((pair[0][:MAX_QUESTION_CHARS], pair[1][:MAX_ANSWER_CHARS]))

            try:
                answer = chat.ask(question, history, api_key)
            except RuntimeError as error:
                self._json(502, {"error": str(error)})
                return
            except Exception:
                # Never send internal details to the browser; keep the connection healthy.
                self._json(500, {"error": "Something went wrong. Try again."})
                return
            self._json(200, {"answer": answer})

        def log_message(self, format, *args):
            return

    return Handler


def is_loopback(host):
    return host in (LOOPBACK, "localhost", "::1")


def make_server(port=DEFAULT_PORT, api_key=None, host=None, passcode=None):
    host = host if host is not None else os.environ.get("TRENDSCOUT_HOST", LOOPBACK)
    api_key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY", "")
    passcode = passcode if passcode is not None else os.environ.get("APP_PASSCODE", "")
    if not is_loopback(host) and not passcode:
        raise ValueError("Set APP_PASSCODE before listening on a non-local address.")
    return ThreadingHTTPServer((host, port), make_handler(api_key, passcode))


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    port = int(argv[0]) if argv else DEFAULT_PORT
    if not os.environ.get("GEMINI_API_KEY"):
        print("Set GEMINI_API_KEY in your environment first.", file=sys.stderr)
        return 1
    host = os.environ.get("TRENDSCOUT_HOST", LOOPBACK)
    try:
        server = make_server(port, host=host)
    except ValueError as error:
        print(f"Not starting: {error}", file=sys.stderr)
        return 1
    print(f"TrendScout running at http://{host}:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
