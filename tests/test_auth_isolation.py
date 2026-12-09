"""Cross-account isolation, proved through the authenticated HTTP API.

Run: python3 -m unittest tests.test_auth_isolation -v

This suite does what the other backend tests cannot: it starts the real
`webapp.py` process on a free loopback port, registers two ordinary accounts
over HTTP, and then has one account try to read and change the other's data.

Everything is checked from the response, not from a service call, because the
question here is whether the *route* leaks: an ownership check that exists in a
helper but is not used by the handler still leaks.

Covered: assessment sessions (get/answer/finish), the study plan (a plan stored
for one account must never come back to another), synced records and events,
the subscription row, the device list, and the client-supplied `user_id` a
caller might try to smuggle into a sync push.

The child process gets its own database, its own signing key and its own
temporary directory; the developer's `var/` is never touched.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# This process needs a database and a key of its own before `server` is
# imported (the study-plan helpers are imported directly to compute ids).
_SELF = Path(tempfile.mkdtemp(prefix="fluentify-isolation-"))
os.environ["FLUENTIFY_VAR"] = str(_SELF)
os.environ["FLUENTIFY_DB"] = str(_SELF / "test.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "isolation-test-secret-that-is-long-enough-0"
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server.intelligence import study_plan_ai  # noqa: E402

SENTINEL = "plan-sentinel-only-account-a-may-read"


def tearDownModule():
    import tests.dbutil as dbutil
    dbutil.cleanup()
    shutil.rmtree(_SELF, ignore_errors=True)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Client:
    """A tiny JSON client; a session per call keeps the tests readable."""

    def __init__(self, port: int):
        self.port = port

    def call(self, method: str, path: str, body=None, token: str | None = None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        conn.request(method, path, json.dumps(body) if body is not None else None, headers)
        res = conn.getresponse()
        raw = res.read()
        status = res.status
        conn.close()
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = {}
        return status, data

    def ok(self, method: str, path: str, body=None, token: str | None = None):
        status, data = self.call(method, path, body, token)
        if status not in (200, 201):
            raise AssertionError(f"{method} {path} -> {status} {data}")
        return data.get("data") or {}


def sid_from_token(token: str) -> str:
    """The session id inside an access token, without needing the signing key."""
    import base64
    body = token.split(".", 1)[0]
    padded = body + "=" * (-len(body) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded))
    return payload["sid"]


class IsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="fluentify-isolation-server-"))
        cls.db_path = cls.dir / "db.sqlite3"
        cls.port = free_port()
        env = dict(os.environ,
                   FLUENTIFY_VAR=str(cls.dir),
                   FLUENTIFY_DB=str(cls.db_path),
                   FLUENTIFY_SECRET="isolation-server-secret-that-is-long-enough",
                   FLUENTIFY_ENV="development",
                   FLUENTIFY_NO_DOTENV="1",
                   FLUENTIFY_PORT=str(cls.port),
                   FLUENTIFY_HOST="127.0.0.1")
        env.pop("ARVAN_AI_API_KEY", None)   # no model: the plan falls back to deterministic
        cls.log = open(cls.dir / "server.log", "w", encoding="utf-8")
        cls.proc = subprocess.Popen(
            [sys.executable, "-u", "webapp.py"], cwd=ROOT, env=env,
            stdout=cls.log, stderr=subprocess.STDOUT)
        cls.api = Client(cls.port)
        deadline = time.time() + 90
        while time.time() < deadline:
            if cls.proc.poll() is not None:
                raise RuntimeError("the server exited while starting:\n"
                                   + cls.log_tail())
            try:
                status, _ = cls.api.call("GET", "/health/ready")
                if status == 200:
                    break
            except OSError:
                pass
            time.sleep(0.4)
        else:
            raise RuntimeError("the server did not become ready:\n" + cls.log_tail())
        cls.a = cls.register("alice", "alice@example.com")
        cls.b = cls.register("bob", "bob@example.com")

    @classmethod
    def log_tail(cls) -> str:
        try:
            cls.log.flush()
            return (cls.dir / "server.log").read_text(encoding="utf-8")[-2000:]
        except Exception:  # noqa: BLE001
            return "(no log)"

    @classmethod
    def register(cls, username: str, email: str) -> dict:
        status, data = cls.api.call("POST", "/api/v1/auth/register", {
            "name": username.title() + " Tester", "username": username, "email": email,
            "password": "Strong-Pass1!", "age": 27,
        })
        if status != 201:
            raise AssertionError(f"could not register {username}: {status} {data}")
        payload = data["data"]
        return {"token": payload["access_token"], "user": payload["user"]}

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.terminate()
            cls.proc.wait(timeout=20)
        except Exception:  # noqa: BLE001
            cls.proc.kill()
        finally:
            cls.log.close()
            shutil.rmtree(cls.dir, ignore_errors=True)

    # ------------------------------------------------------------ helpers
    def db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def start_session(self, who: dict) -> str:
        return self.api.ok("POST", "/api/v1/intelligence/assessment/sessions",
                           {"purpose": "placement"}, who["token"])["id"]

    # ================================================== assessment sessions
    def test_assessment_session_cannot_be_read_by_another_account(self):
        session_id = self.start_session(self.a)
        status, data = self.api.call(
            "GET", f"/api/v1/intelligence/assessment/sessions/{session_id}",
            token=self.b["token"])
        self.assertEqual(status, 404, data)
        self.assertEqual(data["error"]["code"], "session_not_found")
        # the owner still reads it
        mine = self.api.ok("GET", f"/api/v1/intelligence/assessment/sessions/{session_id}",
                           token=self.a["token"])
        self.assertEqual(mine["id"], session_id)

    def test_assessment_session_cannot_be_answered_or_finished_by_another_account(self):
        session_id = self.start_session(self.a)
        next_item = self.api.ok(
            "GET", f"/api/v1/intelligence/assessment/sessions/{session_id}",
            token=self.a["token"]).get("next_item") or {}
        item_id = next_item.get("id", "missing")
        status, data = self.api.call(
            "POST", f"/api/v1/intelligence/assessment/sessions/{session_id}/answer",
            {"item_id": item_id, "answer": "b"}, self.b["token"])
        self.assertEqual(status, 404, data)
        status, data = self.api.call(
            "POST", f"/api/v1/intelligence/assessment/sessions/{session_id}/finish",
            {}, self.b["token"])
        self.assertEqual(status, 404, data)
        # untouched from the owner's side: still active
        after = self.api.ok("GET", f"/api/v1/intelligence/assessment/sessions/{session_id}",
                            token=self.a["token"])
        self.assertEqual(after["status"], "active")

    def test_assessment_sessions_require_auth(self):
        session_id = self.start_session(self.a)
        for method, path, body in (
                ("GET", f"/api/v1/intelligence/assessment/sessions/{session_id}", None),
                ("POST", f"/api/v1/intelligence/assessment/sessions/{session_id}/answer",
                 {"item_id": "x", "answer": "a"}),
                ("POST", f"/api/v1/intelligence/assessment/sessions/{session_id}/finish", {})):
            status, data = self.api.call(method, path, body)
            self.assertEqual(status, 401, data)

    # ========================================================= study plan
    def result(self) -> dict:
        return {"at": "2026-12-08T09:00:00.000Z", "overall": "B1",
                "skills": {"grammar": "B1", "vocabulary": "A2",
                           "reading": "B1", "listening": "A2"}}

    def store_private_plan(self) -> dict:
        result = self.result()
        plan = {"title": SENTINEL, "level": "B1",
                "sections": [{"id": "grammar", "title": "Grammar"}],
                "assessment_id": study_plan_ai.assessment_id(result)}
        with self.db() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO study_plans(id, owner_key, assessment_id,"
                " evaluation_version, level, fingerprint, source, model, plan,"
                " input_tokens, output_tokens, created_at, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("plan_private_a", "user:" + self.a["user"]["id"],
                 study_plan_ai.assessment_id(result),
                 study_plan_ai.EVALUATION_VERSION, "B1", "",
                 "deepseek", "test-model", json.dumps(plan), 0, 0,
                 "2026-12-08T09:00:00.000Z", "2026-12-08T09:00:00.000Z"))
        return result

    def test_a_stored_study_plan_is_never_returned_to_another_account(self):
        result = self.store_private_plan()
        mine = self.api.ok("POST", "/api/v1/study-plan", {"result": result},
                           self.a["token"])
        self.assertTrue(mine.get("reused"), mine)
        self.assertEqual((mine.get("plan") or {}).get("title"), SENTINEL)

        theirs = self.api.call("POST", "/api/v1/study-plan", {"result": result},
                              token=self.b["token"])
        self.assertNotIn(SENTINEL, json.dumps(theirs[1]),
                         "another account received the stored plan")
        status, data = theirs
        if status == 200:
            plan = (data.get("data") or {}).get("plan") or {}
            self.assertNotEqual(plan.get("title"), SENTINEL)
            self.assertFalse((data.get("data") or {}).get("reused"))
        else:
            # No model is configured here; a refusal is also a safe answer.
            self.assertIn(status, (401, 403, 429, 503), data)

    def test_a_study_plan_request_cannot_name_its_owner(self):
        """A `k` (device key) or `user_id` in the body must not move the owner."""
        result = self.store_private_plan()
        # Bob is signed in, so the server must use Bob's identity and ignore the
        # device key that would otherwise select the anonymous store.
        stolen = self.api.call("POST", "/api/v1/study-plan",
                               {"result": result, "k": "a" * 24,
                                "user_id": self.a["user"]["id"],
                                "owner": "user:" + self.a["user"]["id"]},
                               token=self.b["token"])
        self.assertNotIn(SENTINEL, json.dumps(stolen[1]))

    # ============================================================== sync
    def push(self, who: dict, payload: dict) -> dict:
        return self.api.ok("POST", "/api/v1/sync/push", payload, who["token"])

    def pull(self, who: dict) -> dict:
        return self.api.ok("GET", "/api/v1/sync/pull?since=0", token=who["token"])

    def test_synced_records_do_not_cross_accounts(self):
        record_id = "fluentify.settings.v1.isolation"
        self.push(self.a, {"records": [{
            "collection": "settings", "id": record_id,
            "data": {"value": "alice-only"}, "updated_at": "2026-01-01T00:00:00Z"}]})
        mine = [r for r in self.pull(self.a)["records"] if r["id"] == record_id]
        self.assertEqual([r["data"]["value"] for r in mine], ["alice-only"])
        theirs = [r for r in self.pull(self.b)["records"] if r["id"] == record_id]
        self.assertEqual(theirs, [], "another account received a synced record")

    def test_another_account_cannot_overwrite_or_delete_a_synced_record(self):
        record_id = "fluentify.settings.v1.overwrite"
        self.push(self.a, {"records": [{
            "collection": "settings", "id": record_id,
            "data": {"value": "alice-original"}, "updated_at": "2026-01-01T00:00:00Z"}]})
        # B writes the same key, later, and then deletes it on their side.
        self.push(self.b, {"records": [{
            "collection": "settings", "id": record_id,
            "data": {"value": "bob-value"}, "updated_at": "2026-06-01T00:00:00Z"}]})
        self.push(self.b, {"records": [{
            "collection": "settings", "id": record_id, "deleted": True,
            "updated_at": "2026-07-01T00:00:00Z"}]})
        values = [r["data"] and r["data"].get("value")
                  for r in self.pull(self.a)["records"] if r["id"] == record_id]
        self.assertEqual(values, ["alice-original"], "A's record was changed by B")
        self.assertFalse(any(r["deleted"] for r in self.pull(self.a)["records"]
                             if r["id"] == record_id))

    def test_sync_events_are_counted_per_account(self):
        event = {"id": "evt_isolation_0001", "kind": "mission", "payload": {"stars": 3}}
        self.push(self.a, {"events": [event]})
        theirs = [e for e in self.pull(self.b)["events"] if e["event_id"] == event["id"]]
        self.assertEqual(theirs, [], "another account received a synced event")
        self.assertTrue(self.pull(self.a)["events"])
        # B replaying A's event id does not modify A's row, and lands in B's own list
        self.push(self.b, {"events": [dict(event, payload={"stars": 0})]})
        mine = [e for e in self.pull(self.a)["events"] if e["event_id"] == event["id"]]
        self.assertEqual(json.loads(mine[0]["payload"]), {"stars": 3})

    def test_sync_push_ignores_a_client_supplied_user_id(self):
        record_id = "fluentify.quest.v1.id"
        self.push(self.a, {"user_id": self.a["user"]["id"],
                           "records": [{"collection": "quest", "id": record_id,
                                        "data": {"value": "tiny"}, "updated_at":
                                        "2026-02-01T00:00:00Z"}]})
        theirs = [r for r in self.pull(self.b)["records"] if r["id"] == record_id]
        self.assertEqual(theirs, [], "a body-supplied user_id moved the write")
        mine = [r for r in self.pull(self.a)["records"] if r["id"] == record_id]
        self.assertTrue(mine, "the record did not land on the authenticated account")

    def test_sync_status_is_per_account(self):
        self.push(self.a, {"records": [{"collection": "review", "id":
                                        "fluentify.review.v1.one", "data": {"value": "[]"},
                                        "updated_at": "2026-03-01T00:00:00Z"}]})
        state = self.api.ok("GET", "/api/v1/sync/status", token=self.a["token"])
        theirs = self.api.ok("GET", "/api/v1/sync/status", token=self.b["token"])
        self.assertGreaterEqual(state["records"], 1)
        # The counter each account is shown is the count of its own records.
        self.assertEqual(state["records"], len(self.pull(self.a)["records"]))
        self.assertEqual(theirs["records"], len(self.pull(self.b)["records"]))
        self.assertNotEqual(state["last_synced_at"], theirs["last_synced_at"])

    # ========================================================= subscription
    def test_a_subscription_row_belongs_to_one_account(self):
        for who in (self.a, self.b):
            sub = self.api.ok("GET", "/api/v1/me/subscription", token=who["token"])["subscription"]
            self.assertEqual(sub["user_id"], who["user"]["id"])
        with self.db() as conn:
            conn.execute("UPDATE subscriptions SET plan='plus', status='active'"
                         " WHERE user_id=?", (self.a["user"]["id"],))
        mine = self.api.ok("GET", "/api/v1/me/subscription", token=self.a["token"])["subscription"]
        theirs = self.api.ok("GET", "/api/v1/me/subscription", token=self.b["token"])["subscription"]
        self.assertEqual((mine["plan"], mine["user_id"]), ("plus", self.a["user"]["id"]))
        self.assertEqual((theirs["plan"], theirs["user_id"]), ("free", self.b["user"]["id"]))
        me = self.api.ok("GET", "/api/v1/me", token=self.b["token"])
        self.assertEqual(me["subscription"]["plan"], "free")

    def test_a_user_cannot_set_their_own_subscription_through_the_user_api(self):
        for method in ("PATCH", "PUT", "POST"):
            status, _ = self.api.call(method, "/api/v1/me/subscription",
                                      {"plan": "plus", "status": "active"},
                                      self.b["token"])
            self.assertIn(status, (404, 405), f"{method} reached a user subscription writer")
        sub = self.api.ok("GET", "/api/v1/me/subscription", token=self.b["token"])["subscription"]
        self.assertEqual(sub["plan"], "free")

    # ================================================================ admin
    def test_an_ordinary_account_cannot_reach_the_admin_api(self):
        for method, path in (
                ("GET", "/api/v1/admin/me"),
                ("GET", "/api/v1/admin/dashboard"),
                ("GET", "/api/v1/admin/users"),
                ("GET", "/api/v1/intelligence/admin/health"),
                ("GET", "/api/v1/admin/audit-logs")):
            status, data = self.api.call(method, path, token=self.a["token"])
            self.assertIn(status, (401, 403), f"{path} answered {status} to a user token")
            self.assertIn(data.get("error", {}).get("code", ""),
                          ("admin_auth_required", "admin_session_ended", "forbidden"))

    def test_an_ordinary_account_cannot_suspend_another_account(self):
        status, data = self.api.call(
            "PATCH", f"/api/v1/admin/users/{self.b['user']['id']}",
            {"status": "suspended"}, self.a["token"])
        self.assertIn(status, (401, 403), data)
        self.assertEqual(self.api.ok("GET", "/api/v1/me", token=self.b["token"])["user"]["status"],
                         "active")

    def test_an_ordinary_account_cannot_read_another_accounts_privacy_through_admin(self):
        for method, path in (
                ("GET", f"/api/v1/admin/users/{self.b['user']['id']}"),
                ("DELETE", f"/api/v1/admin/users/{self.b['user']['id']}/sessions")):
            status, data = self.api.call(method, path, token=self.a["token"])
            self.assertIn(status, (401, 403), data)
        status, data = self.api.call("GET", f"/api/v1/me", token=self.b["token"])
        self.assertEqual(status, 200, data)

    # ============================================================== devices
    def test_device_list_shows_only_the_callers_sessions(self):
        self.api.ok("POST", "/api/v1/auth/login",
                    {"identifier": "alice", "password": "Strong-Pass1!"})
        mine = self.api.ok("GET", "/api/v1/me/devices", token=self.a["token"])["devices"]
        theirs = self.api.ok("GET", "/api/v1/me/devices", token=self.b["token"])["devices"]
        self.assertTrue(mine)
        self.assertEqual(len(theirs), 1)
        mine_ids = {d["id"] for d in mine}
        self.assertFalse(mine_ids & {d["id"] for d in theirs},
                         "one account's device list contains another's session")
        self.assertIn(sid_from_token(self.a["token"]), mine_ids)
        self.assertEqual(sum(1 for d in mine if d["current"]), 1)

    def test_one_account_cannot_revoke_anothers_session(self):
        target = sid_from_token(self.a["token"])
        status, data = self.api.call("DELETE", f"/api/v1/me/devices/{target}",
                                     token=self.b["token"])
        self.assertIn(status, (200, 404), data)
        # whether it answers quietly or not, A's session must survive
        status, data = self.api.call("GET", "/api/v1/me", token=self.a["token"])
        self.assertEqual(status, 200, data)

    def test_logout_all_ends_only_my_own_sessions(self):
        # A fresh pair of accounts, so this test cannot disturb the shared ones.
        leaving = self.register("carol", "carol@example.com")
        bystander = self.register("dave", "dave@example.com")
        status, data = self.api.call("POST", "/api/v1/auth/logout-all", {},
                                     leaving["token"])
        self.assertEqual(status, 200, data)
        self.assertEqual(self.api.call("GET", "/api/v1/me", token=leaving["token"])[0], 401)
        self.assertEqual(self.api.call("GET", "/api/v1/me", token=bystander["token"])[0], 200)
        self.assertEqual(self.api.call("GET", "/api/v1/me", token=self.a["token"])[0], 200)


if __name__ == "__main__":
    unittest.main()
