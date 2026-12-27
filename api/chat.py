"""
TrendScout AI - Cloud chat endpoint (Vercel Python function).

POST /api/chat with JSON {"question": "...", "history": [[q, a], ...]}
and an X-Passcode header that must match the APP_PASSCODE environment
variable. The Gemini key comes from GEMINI_API_KEY. Both are set in Vercel,
never in the repo.

If APP_PASSCODE or GEMINI_API_KEY is missing, the endpoint refuses to answer.
"""

import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src import chat, snapshot  # noqa: E402

MAX_BODY_BYTES = 16 * 1024
MAX_QUESTION_CHARS = 1000
MAX_HISTORY_TURNS = 10
MAX_ANSWER_CHARS = 4000


def handle_chat(body, passcode, env, ask=None, load=None):
    """Return (status, payload). Pure logic, so it can be tested without a server."""
    ask = ask or chat.ask
    load = load or snapshot.load

    expected = env.get("APP_PASSCODE")
    api_key = env.get("GEMINI_API_KEY")
    if not expected or not api_key:
        return 503, {"error": "Server not configured. Set APP_PASSCODE and GEMINI_API_KEY in Vercel."}

    if not hmac.compare_digest((passcode or "").encode("utf-8"), expected.encode("utf-8")):
        return 401, {"error": "Wrong passcode."}

    if len(body) > MAX_BODY_BYTES:
        return 413, {"error": "Message too large."}
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return 400, {"error": "Bad JSON."}
    if not isinstance(data, dict):
        return 400, {"error": "Bad JSON."}

    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        return 400, {"error": "Question is required."}
    question = question.strip()[:MAX_QUESTION_CHARS]

    history = []
    raw_history = data.get("history", [])
    if isinstance(raw_history, list):
        for pair in raw_history[-MAX_HISTORY_TURNS:]:
            if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
                history.append((pair[0][:MAX_QUESTION_CHARS], pair[1][:MAX_ANSWER_CHARS]))

    context = snapshot.build_context(load() or {})
    try:
        answer = ask(question, history, api_key, context=context)
    except RuntimeError as error:
        return 502, {"error": str(error)}
    return 200, {"answer": answer}


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            self._send(415, {"error": "Send JSON."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send(400, {"error": "Bad request."})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            self._send(413, {"error": "Message too large."})
            return
        body = self.rfile.read(length)
        status, payload = handle_chat(body, self.headers.get("X-Passcode"), os.environ)
        self._send(status, payload)

    def do_GET(self):
        self._send(405, {"error": "Use POST."})

    def log_message(self, format, *args):
        return
