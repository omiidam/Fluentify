"""Passenger WSGI entry point for Fluentify on cPanel.

cPanel's "Setup Python App" runs applications through Phusion Passenger, which
is **WSGI** only. Fluentify's web process (`webapp.py`) is a stdlib
`ThreadingHTTPServer`: it has its own socket, its own request loop and a
`BaseHTTPRequestHandler` subclass. Passenger owns the socket, so nothing in
`webapp.py` can be started there as-is - and rewriting the app onto a framework
to satisfy the host is exactly the migration this is not.

So this file bridges the two. It runs the *same* `Handler` in-process, hands it
a synthetic request built from the WSGI environ, and turns the bytes it would
have written to a socket back into a WSGI response. Every route - the page, the
static assets, `/health/*`, `/api/v1/*`, `/admin` - is the code that already
serves the desktop build, so there is no second implementation to drift.

What this bridge does NOT do, deliberately:

* it does not touch `webapp.py` or the router;
* it does not add dependencies (Passenger ships the WSGI contract itself);
* it does not swallow a crash into an empty 200 - a handler that dies before
  writing anything answers 500.

cPanel setup, environment variables and the verification steps are in
`deploy/cpanel/README.md`.

    python3 tools/check_cpanel.py     # offline checks on this file
    python3 -m unittest tests.test_cpanel_wsgi
"""

from __future__ import annotations

import io
import os
import sys
from email.message import Message
from pathlib import Path

# --------------------------------------------------------------------------
# The application root is the checkout that contains webapp.py. cPanel puts
# this file inside the app root (or one level below it) and starts the process
# there, but Passenger can also pass an absolute script path, so walk up to
# find the real one instead of trusting the working directory.
# --------------------------------------------------------------------------
def _find_app_root() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here, here.parent, here.parent.parent):
        if (candidate / "webapp.py").is_file():
            return candidate
    return here.parent


APP_ROOT = Path(os.environ.get("FLUENTIFY_APP_ROOT") or _find_app_root()).resolve()
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))
# `webapp.py` resolves quest_sync and the JSON banks from its own absolute ROOT,
# so this is belt-and-braces for anything that uses a relative path.
try:
    os.chdir(APP_ROOT)
except OSError:  # pragma: no cover - a read-only root is not fatal
    pass

from webapp import Handler  # noqa: E402  (import after sys.path is set up)

# Only the verbs the handler actually implements. Anything else is answered by
# the platform's 501 rather than silently treated as a GET.
_METHODS = {
    "GET": "do_GET",
    "POST": "do_POST",
    "PUT": "do_PUT",
    "PATCH": "do_PATCH",
    "DELETE": "do_DELETE",
    "OPTIONS": "do_OPTIONS",
}

_HEADER_DROP = {"connection", "transfer-encoding", "keep-alive", "upgrade"}


def _request_headers(environ: dict) -> Message:
    """WSGI environ -> the case-insensitive mapping BaseHTTPRequestHandler wants."""
    message = Message()
    for key, value in environ.items():
        if key.startswith("HTTP_"):
            name = key[5:].replace("_", "-").title()
            message[name] = value
    if environ.get("CONTENT_TYPE"):
        message["Content-Type"] = environ["CONTENT_TYPE"]
    if environ.get("CONTENT_LENGTH"):
        message["Content-Length"] = environ["CONTENT_LENGTH"]
    # The API refuses production requests that are not HTTPS, and it learns the
    # scheme from X-Forwarded-Proto because TLS ends at Apache. Not every
    # Passenger build sets that header, but WSGI always reports the scheme
    # itself - so state it from the transport fact rather than relaxing the
    # check to "allow when unknown".
    if "HTTP_X_FORWARDED_PROTO" not in environ:
        scheme = environ.get("wsgi.url_scheme") or (
            "https" if str(environ.get("HTTPS", "")).lower() in ("on", "1", "true")
            else "http")
        message["X-Forwarded-Proto"] = scheme
    return message


def _synthetic_handler(environ: dict):
    """A Handler instance wired to memory instead of a socket.

    `BaseHTTPRequestHandler.__init__` would read a socket and start serving, so
    the instance is built empty and given exactly the attributes the handler
    methods read. `_headers_buffer` is the list `send_response`, `send_header`
    and `end_headers` append to before `end_headers` flushes it to `wfile`.
    """
    method = (environ.get("REQUEST_METHOD") or "GET").upper()
    path = environ.get("PATH_INFO") or "/"
    query = environ.get("QUERY_STRING") or ""
    if query:
        # The app parses its own query string out of self.path (it needs
        # `?message=` for /api/chat and `?platform=`/`?version=` for the API).
        path = f"{path}?{query}"

    handler = Handler.__new__(Handler)
    handler.command = method
    handler.path = path
    handler.request_version = environ.get("SERVER_PROTOCOL") or "HTTP/1.1"
    handler.requestline = f"{method} {path} {handler.request_version}"
    handler.headers = _request_headers(environ)
    handler.rfile = io.BytesIO(_read_body(environ))
    handler.wfile = io.BytesIO()
    handler.client_address = (environ.get("REMOTE_ADDR") or "0.0.0.0", 0)
    handler.server = None
    handler.close_connection = True
    handler._headers_buffer = []
    return handler, method


def _read_body(environ: dict) -> bytes:
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except (TypeError, ValueError):
        length = 0
    if length <= 0:
        return b""
    stream = environ.get("wsgi.input")
    if stream is None:  # pragma: no cover - the spec requires it
        return b""
    # Read at most what was announced: the app validates the size itself.
    return stream.read(length)


def _error(status: int, reason: str, message: str) -> bytes:
    body = (message + "\n").encode("utf-8")
    head = (
        f"HTTP/1.0 {status} {reason}\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode("latin-1")
    return head + body


def invoke(environ: dict) -> bytes:
    """Run one request through the real handler and return its raw HTTP bytes."""
    handler, method = _synthetic_handler(environ)
    verb = _METHODS.get(method)
    if verb is None:
        return _error(501, "Not Implemented", "That method is not supported.")
    try:
        getattr(handler, verb)()
    except Exception as exc:  # never hand a blank reply to the client
        print(f"[wsgi] {method} {handler.path} raised {type(exc).__name__}: {exc}",
              file=sys.stderr)
        raw = handler.wfile.getvalue()
        # If the handler already sent a status line, keep its answer; only a
        # death before the first byte becomes a 500.
        if not raw.startswith(b"HTTP/"):
            return _error(500, "Internal Server Error", "The server could not complete that request.")
    return handler.wfile.getvalue()


def _split_response(raw: bytes) -> tuple[str, list[tuple[str, str]], bytes]:
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    status = "200 OK"
    if lines and lines[0]:
        parts = lines[0].decode("latin-1").split(" ", 2)
        if len(parts) >= 2 and parts[1].isdigit():
            status = f"{parts[1]} {parts[2] if len(parts) > 2 else ''}".strip()
    headers: list[tuple[str, str]] = []
    for line in lines[1:]:
        name, sep, value = line.decode("latin-1").partition(":")
        if not sep or not name.strip():
            continue
        if name.strip().lower() in _HEADER_DROP:
            continue
        headers.append((name.strip(), value.strip()))
    return status, headers, body


def application(environ, start_response):
    """The WSGI callable Passenger looks for."""
    status, headers, body = _split_response(invoke(environ))
    # The app already sets Content-Length and Content-Encoding; passing them
    # through unchanged is what keeps a gzipped page gzipped on the wire.
    start_response(status, headers)
    return [body]


# Passenger also accepts `wsgi.application`; keeping the module-level name means
# a generated Passenger config pointing at `passenger_wsgi.py` works either way.
wsgi = sys.modules[__name__]
