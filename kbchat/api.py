#!/usr/bin/env python3
"""HTTP channel: the contract over JSON, on the standard library alone.

    python3 -m kbchat.api --port 8767
    curl -s localhost:8767/chat -d '{"message":"define busy"}' | python3 -m json.tool

The app ships no dependencies, so this is a `http.server` handler rather than
the brief's FastAPI app. The route logic is one function, `respond()`, which is
also what a FastAPI mount would call:

    from fastapi import FastAPI
    from kbchat.api import get_assistant, respond
    app = FastAPI()

    @app.post("/chat")
    def chat(body: dict):
        return respond(get_assistant(), body)

Endpoints:
    GET  /health   -> knowledge-base counts, no model, no network
    POST /chat     -> {"message": "...", "session_id": "..."} -> contract JSON
"""

import argparse
import json
import sys
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import Assistant
from .contract import validate
from .view.render import render

_ASSISTANT: Assistant | None = None
# SQLite has one connection here, so requests take turns. The server is still
# threaded (keep-alive, slow clients), but the knowledge base is answered one
# message at a time.
_DB_LOCK = threading.Lock()

# Rate limit: a simple sliding window per client address. A local assistant
# needs one mostly so a runaway script cannot fill the turn log.
RATE_LIMIT = 60          # requests
RATE_WINDOW = 60.0       # seconds
_HITS: dict[str, deque] = defaultdict(deque)


def rate_limited(client: str) -> bool:
    now = time.monotonic()
    hits = _HITS[client]
    while hits and now - hits[0] > RATE_WINDOW:
        hits.popleft()
    if len(hits) >= RATE_LIMIT:
        return True
    hits.append(now)
    return False


def get_assistant(kb_path: str | None = None) -> Assistant:
    global _ASSISTANT
    if _ASSISTANT is None:
        _ASSISTANT = Assistant.load(kb_path)
    return _ASSISTANT


def respond(assistant: Assistant, body: dict, *, debug: bool = False) -> dict:
    """The whole API: one message in, one contract reply out."""
    message = str(body.get("message") or body.get("q") or "").strip()
    if not message:
        return {"error": "message is required"}
    session_id = str(body.get("session_id") or "api")
    reply = assistant.ask(message, session_id=session_id)
    payload = reply.to_dict()
    validate(payload)
    if debug:
        payload["trace"] = json.loads(render(reply, "json", debug=True))
    return payload


class Handler(BaseHTTPRequestHandler):
    server_version = "kbchat/1.0"

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        if self.path.split("?")[0] not in ("/health", "/"):
            self._send(404, {"error": "not found"})
            return
        assistant = get_assistant()
        with _DB_LOCK:
            stats = assistant.stats()
        self._send(200, {"ok": True, "model": None, "network": False, **stats})

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        if self.path.split("?")[0] != "/chat":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, TypeError):
            self._send(400, {"error": "body must be JSON"})
            return
        if not isinstance(body, dict):
            self._send(400, {"error": "body must be a JSON object"})
            return
        if rate_limited(self.client_address[0]):
            self._send(429, {"error": "too many requests; wait a minute"})
            return
        with _DB_LOCK:
            payload = respond(get_assistant(), body)
        self._send(200, payload)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--kb", default=None)
    args = parser.parse_args()
    get_assistant(args.kb)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"kbchat on http://{args.host}:{args.port} — POST /chat, GET /health")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
