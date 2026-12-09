"""The cPanel WSGI bridge must answer exactly what the threaded server answers.

cPanel deploys Python through Phusion Passenger, which speaks WSGI. Fluentify's
web process is a stdlib `ThreadingHTTPServer`, so `deploy/cpanel/passenger_wsgi.py`
runs the same `Handler` in-process and translates its socket output into a WSGI
response. That translation is the only new code on the production path, which
makes it the one thing worth testing before anything is uploaded.

These tests drive the WSGI callable directly (routing, status, JSON envelope,
request bodies, auth) and then once over a real HTTP socket with `wsgiref`, so a
mistake in the environ mapping cannot hide behind a unit test.

    python3 -m unittest tests.test_cpanel_wsgi -v
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server
from socketserver import ThreadingMixIn

TMP = Path(tempfile.mkdtemp(prefix="fluentify-cpanel-"))
os.environ["FLUENTIFY_VAR"] = str(TMP)
os.environ["FLUENTIFY_DB"] = str(TMP / "cpanel.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "cpanel-test-secret-long-enough-for-hmac-0000"
# FLUENTIFY_ENV is deliberately NOT set here: `server.config` computes
# ADMIN_MFA_REQUIRED and COOKIE_SECURE at import time, so a module that claims
# production during import forces those settings on every later suite in the
# same process. The production behaviour is exercised per test instead.
os.environ["FLUENTIFY_CONTENT_DIR"] = str(TMP / "content")
os.environ["FLUENTIFY_NO_DOTENV"] = "1"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import db  # noqa: E402

from deploy.cpanel import passenger_wsgi as bridge  # noqa: E402

# This suite's own database. It is re-pointed in setUp, not only here: every
# module in `unittest discover` shares one process, and a module that sets
# FLUENTIFY_DB at import time is setting it for whichever suite imports last.
DB_FILE = TMP / "cpanel.sqlite3"


def environ_for(path: str, method: str = "GET", body: bytes = b"",
                headers: dict | None = None, https: bool = True) -> dict:
    """A WSGI environ shaped the way Passenger builds one."""
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "REMOTE_ADDR": "203.0.113.7",
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": io.StringIO(),
        "wsgi.url_scheme": "https" if https else "http",
        "CONTENT_LENGTH": str(len(body)) if body else "",
        "CONTENT_TYPE": "application/json" if body else "",
    }
    if https:
        environ["HTTP_X_FORWARDED_PROTO"] = "https"
    for name, value in (headers or {}).items():
        environ["HTTP_" + name.upper().replace("-", "_")] = value
    return environ


def call(path: str, method: str = "GET", body: dict | None = None,
         headers: dict | None = None, https: bool = True):
    """Invoke the bridge and return (status, headers, decoded body)."""
    raw_body = json.dumps(body).encode() if body is not None else b""
    captured: dict = {}

    def start_response(status, response_headers):
        captured["status"] = status
        captured["headers"] = response_headers

    payload = b"".join(bridge.application(
        environ_for(path, method, raw_body, headers, https), start_response))
    status = int(captured["status"].split(" ")[0])
    return status, dict(captured["headers"]), payload


class WebSocketBridgeTests(unittest.TestCase):
    """The page, the health checks and the API all come through one callable.

    `FLUENTIFY_ENV` is set per test rather than at import time: every suite in
    this repository shares one process under `unittest discover`, and a module
    that sets a global here is setting it for whichever suite imports last.
    """

    def setUp(self):
        self._env = os.environ.get("FLUENTIFY_ENV")
        os.environ["FLUENTIFY_ENV"] = "production"
        os.environ["FLUENTIFY_DB"] = str(DB_FILE)
        # A real cPanel boot migrates before the first request; so does this.
        db.migrate()

    def tearDown(self):
        if self._env is None:
            os.environ.pop("FLUENTIFY_ENV", None)
        else:
            os.environ["FLUENTIFY_ENV"] = self._env

    def test_the_page_is_served(self):
        status, headers, payload = call("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        html = payload.decode("utf-8")
        self.assertIn("<!DOCTYPE html", html)
        # The inlined client config is generated per request; a page without it
        # would load offline-only with no error anywhere.
        self.assertIn("window.CLOUD_CONFIG", html)

    def test_health_live_and_ready(self):
        status, headers, payload = call("/health/live")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload), {"status": "ok"})

        status, headers, payload = call("/health/ready")
        self.assertEqual(status, 200)
        ready = json.loads(payload)
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(ready["database"], "ok")

    def test_unknown_api_path_is_a_json_404(self):
        status, headers, payload = call("/api/v1/does-not-exist")
        self.assertEqual(status, 404)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(json.loads(payload)["error"]["code"], "not_found")

    def test_a_write_request_carries_its_body(self):
        """A POST body has to survive environ -> rfile, or every write breaks."""
        status, headers, payload = call("/api/v1/auth/register", "POST", {
            "name": "Nima Rahimi", "username": "nimarahimi",
            "email": "nima@example.com", "password": "Cpanel-Pass1!", "age": 30,
        })
        self.assertEqual(status, 201, payload[:400])
        account = json.loads(payload)["data"]
        self.assertTrue(account["access_token"])
        self.assertEqual(account["user"]["email"], "nima@example.com")

    def test_a_bearer_token_authorises_the_next_request(self):
        _, _, payload = call("/api/v1/auth/register", "POST", {
            "name": "Sara Ahmadi", "username": "saraahmadi",
            "email": "sara@example.com", "password": "Cpanel-Pass1!", "age": 28,
        })
        token = json.loads(payload)["data"]["access_token"]

        status, headers, payload = call("/api/v1/me",
                                        headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(status, 200, payload[:400])
        self.assertEqual(json.loads(payload)["data"]["user"]["email"], "sara@example.com")

    def test_signed_out_api_call_is_401_not_the_page(self):
        status, headers, payload = call("/api/v1/sync/status")
        self.assertEqual(status, 401)
        self.assertEqual(json.loads(payload)["error"]["code"], "auth_required")

    def test_production_refuses_plain_http(self):
        """Behind Passenger the only way to know the scheme is the proxy header."""
        status, headers, payload = call("/api/v1/me", https=False)
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(payload)["error"]["code"], "https_required")

    def test_options_answers_the_cors_preflight(self):
        """A cross-origin APK preflight must get the allowed methods back.

        The API answers its own preflight (200 with an ok envelope); the
        handler's 204 branch is only reached for paths the API does not own.
        """
        status, headers, payload = call(
            "/api/v1/auth/login", "OPTIONS",
            headers={"Origin": "https://appassets.androidplatform.net"})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(payload)["ok"])
        self.assertEqual(headers["Access-Control-Allow-Origin"],
                         "https://appassets.androidplatform.net")
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")

    def test_a_foreign_origin_is_refused(self):
        status, _, payload = call("/api/v1/me",
                                  headers={"Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertEqual(json.loads(payload)["error"]["code"], "origin_denied")

    def test_an_unsupported_verb_is_501(self):
        status, _, _ = call("/api/v1/me", "TRACE")
        self.assertEqual(status, 501)

    def test_transport_headers_are_not_forwarded(self):
        """A bridge that forwards Connection: keep-alive breaks the server."""
        _, headers, _ = call("/health/live")
        for name in headers:
            self.assertNotIn(name.lower(), {"connection", "transfer-encoding", "keep-alive"})

    def test_the_bridge_keeps_the_apps_own_gzip(self):
        """The page is ~1.5 MB; double-compressing or dropping the encoding breaks it."""
        status, headers, payload = call("/", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Encoding"), "gzip")
        import gzip
        html = gzip.decompress(payload).decode("utf-8")
        self.assertIn("<!DOCTYPE html", html)
        self.assertEqual(int(headers["Content-Length"]), len(payload))


class _ThreadedWSGI(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class BridgeOverSocketTests(unittest.TestCase):
    """The same callable behind a real WSGI server, fetched with urllib."""

    @classmethod
    def setUpClass(cls):
        cls.server = make_server("127.0.0.1", 0, bridge.application,
                                 server_class=_ThreadedWSGI,
                                 handler_class=WSGIRequestHandler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}")
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()

    def test_the_page_arrives_over_http(self):
        status, headers, payload = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("<!DOCTYPE html", payload.decode("utf-8"))

    def test_health_ready_over_http(self):
        status, headers, payload = self.get("/health/ready")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload)["status"], "ready")


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)
