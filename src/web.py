"""
TrendScout AI - Local Web App

Serves the dashboard with the chat room on your own computer only.
Binds to 127.0.0.1, so other devices on your network cannot reach it.
The Gemini key is read from GEMINI_API_KEY and never sent to the browser.

Usage:
  export GEMINI_API_KEY=your-key
  python3 -m src.web            # then open http://127.0.0.1:8000
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src import chat, site

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY_BYTES = 16 * 1024
MAX_QUESTION_CHARS = 1000
MAX_HISTORY_TURNS = 10


def make_handler(api_key):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body, content_type):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status, payload):
            self._send(status, json.dumps(payload), "application/json; charset=utf-8")

        def do_GET(self):
            if self.path not in ("/", "/index.html"):
                self._send(404, "Not found", "text/plain; charset=utf-8")
                return
            self._send(200, site.build_page(include_chat=True), "text/html; charset=utf-8")

        def do_POST(self):
            if self.path != "/api/chat":
                self._json(404, {"error": "Not found"})
                return
            # Requiring JSON blocks simple cross-site form posts.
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

            question = body.get("question") if isinstance(body, dict) else None
            if not isinstance(question, str) or not question.strip():
                self._json(400, {"error": "Question is required."})
                return
            question = question.strip()[:MAX_QUESTION_CHARS]

            raw_history = body.get("history", []) if isinstance(body, dict) else []
            history = []
            if isinstance(raw_history, list):
                for pair in raw_history[-MAX_HISTORY_TURNS:]:
                    if (isinstance(pair, list) and len(pair) == 2
                            and all(isinstance(x, str) for x in pair)):
                        history.append((pair[0][:MAX_QUESTION_CHARS], pair[1][:4000]))

            try:
                answer = chat.ask(question, history, api_key)
            except RuntimeError as error:
                self._json(502, {"error": str(error)})
                return
            self._json(200, {"answer": answer})

        def log_message(self, format, *args):
            return  # keep the terminal quiet

    return Handler


def make_server(port=DEFAULT_PORT, api_key=None):
    api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
    return ThreadingHTTPServer((HOST, port), make_handler(api_key))


def main(argv=None):
    port = int(argv[0]) if argv else DEFAULT_PORT
    if not os.environ.get("GEMINI_API_KEY"):
        print("Set GEMINI_API_KEY in your environment first. The chat needs it.", file=sys.stderr)
        return 1
    server = make_server(port)
    print(f"TrendScout running at http://{HOST}:{port} (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
