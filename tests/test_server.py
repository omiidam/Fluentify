"""Backend acceptance tests for the central service.

Run: python3 -m unittest tests.test_server -v
They use a throwaway SQLite database and signing key, never the development
one, so a failed test cannot leave an account or session behind.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="fluentify-test-"))
os.environ["FLUENTIFY_VAR"] = str(TMP)
os.environ["FLUENTIFY_DB"] = str(TMP / "test.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "test-secret-that-is-long-enough-for-hmac-000"
os.environ["FLUENTIFY_ENV"] = "development"
os.environ["FLUENTIFY_CONTENT_DIR"] = str(TMP / "content")
os.environ["FLUENTIFY_NO_DOTENV"] = "1"  # never load a developer's real secrets

from server import admin, appdata, auth, config, db, security, sync  # noqa: E402
from tests import dbutil  # noqa: E402


def tearDownModule():
    dbutil.cleanup()
    shutil.rmtree(TMP, ignore_errors=True)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("server")
        db.migrate()
        cls.admin = admin.create_admin("root@test.local", "Admin-Test-1234!", "Root", "superadmin")
        cls.support = admin.create_admin("help@test.local", "Support-Test-123!", "Help", "support")

    def register(self, username="sara", email="sara@example.com", age=22,
                 password="Strong-Pass1!"):
        return auth.register({"name": "Sara Ahmadi", "username": username,
                              "email": email, "password": password, "age": age})

    def test_password_hash_and_token(self):
        stored = security.hash_password("Strong-Pass1!")
        # Argon2id when the package is installed, stdlib scrypt otherwise; both
        # record their scheme and parameters in the stored string.
        self.assertTrue(stored.startswith(("scrypt$", "$argon2id$")))
        self.assertTrue(security.verify_password("Strong-Pass1!", stored))
        self.assertFalse(security.verify_password("wrong", stored))
        token, ttl = security.access_token(subject="u1", session_id="s1", kind="user", ttl=60)
        self.assertEqual(security.read_token(token, "user")["sub"], "u1")
        self.assertIsNone(security.read_token(token + "x", "user"))
        self.assertIsNone(security.read_token(token, "admin"))

    def test_register_login_refresh_revoke(self):
        result = self.register()
        self.assertEqual(result["user"]["audience"], "adult")
        self.assertTrue(result["access_token"])
        refresh = result["refresh_token"]
        with self.assertRaises(auth.ApiError) as caught:
            self.register()
        self.assertEqual(caught.exception.status, 409)
        with self.assertRaises(auth.ApiError):
            auth.login({"identifier": "sara", "password": "wrong"})
        signed = auth.login({"identifier": "sara", "password": "Strong-Pass1!"})
        rotated = auth.refresh(signed["refresh_token"])
        self.assertTrue(rotated["access_token"])
        with self.assertRaises(auth.ApiError):
            # the presented token was rotated away
            auth.refresh(signed["refresh_token"])
        auth.logout(rotated["refresh_token"])
        with self.assertRaises(auth.ApiError):
            auth.refresh(rotated["refresh_token"])

    def test_kids_audience_and_weak_password(self):
        result = self.register("kid", "kid@example.com", age=9, password="Strong-Pass1!")
        self.assertEqual(result["user"]["audience"], "kids")
        with self.assertRaises(auth.ApiError):
            self.register("weak", "weak@example.com", password="password")

    def test_suspension_blocks_login_and_refresh(self):
        result = self.register("mark", "mark@example.com")
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        admin.set_user_status(principal, result["user"]["id"], "suspended")
        with self.assertRaises(auth.ApiError) as caught:
            auth.login({"identifier": "mark", "password": "Strong-Pass1!"})
        self.assertEqual(caught.exception.status, 403)
        with self.assertRaises(auth.ApiError):
            auth.refresh(result["refresh_token"])
        admin.set_user_status(principal, result["user"]["id"], "active")
        self.assertTrue(auth.login({"identifier": "mark", "password": "Strong-Pass1!"}))

    def test_support_role_cannot_publish(self):
        principal = admin.authenticate(
            admin.login({"email": "help@test.local", "password": "Support-Test-123!"})["access_token"])
        with self.assertRaises(auth.ApiError) as caught:
            admin.require(principal, "config.write")
        self.assertEqual(caught.exception.status, 403)
        admin.require(principal, "users.read")

    def test_config_validation_and_rollback(self):
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        with self.assertRaises(auth.ApiError):
            appdata.validate_config({"maintenance": {"enabled": True}, "evil": "x"})
        with self.assertRaises(auth.ApiError):
            appdata.validate_config({"application": {"minimum_version": "1.2"}})
        document = dict(db.DEFAULT_CONFIG)
        document["maintenance"] = dict(document["maintenance"], enabled=True,
                                       message_en="Service maintenance")
        first = appdata.publish_config(principal, document, "test")
        self.assertEqual(first["version"], 2)
        document["maintenance"] = dict(document["maintenance"], enabled=False)
        second = appdata.publish_config(principal, document, "off")
        self.assertEqual(second["version"], 3)
        restored = appdata.rollback_config(principal, first["version"])
        self.assertTrue(restored["document"]["maintenance"]["enabled"])

    def test_flags_target_kids_and_adults(self):
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        appdata.update_flag(principal, "kids_games", {"enabled": True})
        kids = appdata.effective_flags("web", "1.0.0", "kids", "u1")
        adult = appdata.effective_flags("web", "1.0.0", "adult", "u1")
        self.assertTrue(kids["kids_games"])
        self.assertFalse(adult["kids_games"])
        appdata.update_flag(principal, "kids_games", {"enabled": False})
        self.assertFalse(appdata.effective_flags("web", "1.0.0", "kids", "u1")["kids_games"])

        # A paid-only flag is decided from the stored subscription, not from
        # anything the client sends.
        user_id = self.register("paid", "paid@example.com")["user"]["id"]
        with db.db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        appdata.update_flag(principal, "chatbot", {"subscription_required": True})
        self.assertFalse(appdata.bootstrap(row, "web", "1.0.0")["features"]["chatbot"])
        admin.set_subscription(principal, user_id, {"plan": "plus", "status": "active"})
        self.assertTrue(appdata.bootstrap(row, "web", "1.0.0")["features"]["chatbot"])
        admin.set_subscription(principal, user_id, {"plan": "free", "status": "active"})
        self.assertFalse(appdata.bootstrap(row, "web", "1.0.0")["features"]["chatbot"])
        appdata.update_flag(principal, "chatbot", {"subscription_required": False})

    def test_bootstrap_respects_status(self):
        result = self.register("boot", "boot@example.com")
        with db.db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=?",
                               (result["user"]["id"],)).fetchone()
        data = appdata.bootstrap(row, "web", "1.0.0")
        self.assertEqual(data["account"]["status"], "active")
        self.assertIn("chatbot", data["features"])
        self.assertEqual(data["offline_grace_days"], config.OFFLINE_GRACE_DAYS)

    def test_sync_is_idempotent_and_per_account(self):
        a = self.register("sync-a", "sync-a@example.com")["user"]["id"]
        b = self.register("sync-b", "sync-b@example.com")["user"]["id"]
        event = {"id": "evt_shared_0001", "kind": "mission", "payload": {"stars": 2}}
        one = sync.push(a, {"events": [event], "records": []})
        two = sync.push(a, {"events": [event], "records": []})
        self.assertEqual(one["accepted_events"], 1)
        self.assertEqual(two["accepted_events"], 0)
        record = {"collection": "settings", "id": "fluentify.quest.v1.x",
                  "data": {"value": "{}"}, "updated_at": "2026-01-01T00:00:00Z"}
        sync.push(a, {"records": [record]})
        self.assertEqual(len(sync.pull(a)["records"]), 1)
        self.assertEqual(len(sync.pull(b)["records"]), 0)

    def test_release_check_and_sha_validation(self):
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        with self.assertRaises(auth.ApiError):
            appdata.create_release(principal, {"version_name": "1.0", "version_code": 1})
        created = appdata.create_release(principal, {
            "version_name": "1.2.0", "version_code": 12, "minimum_version": "1.1.0",
            "update_policy": "recommended", "publish": True})
        self.assertEqual(created["status"], "published")
        update = appdata.check_update("android", "1.0.0")
        self.assertTrue(update["update_available"])
        self.assertTrue(update["required"])

    def test_content_package_is_hashed(self):
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        with self.assertRaises(auth.ApiError):
            appdata.publish_content(principal, {"files": ["../../etc/passwd"]})
        package = appdata.publish_content(principal, {"files": ["phrases.json"],
                                                      "category": "learning"})
        self.assertEqual(package["version"], 1)
        for item in package["files"]:
            self.assertEqual(len(item["sha256"]), 64)
            self.assertGreater(item["size"], 0)

    def test_mfa_login_requires_valid_code(self):
        mfa_admin = admin.create_admin("mfa@test.local", "Mfa-Test-1234!", "MFA", "operations")
        enrolled = admin.enrol_mfa(mfa_admin)
        with self.assertRaises(auth.ApiError):
            admin.login({"email": "mfa@test.local", "password": "Mfa-Test-1234!"})
        with self.assertRaises(auth.ApiError):
            admin.login({"email": "mfa@test.local", "password": "Mfa-Test-1234!",
                         "code": "000000"})
        code = security.totp_now(enrolled["secret"])
        result = admin.login({"email": "mfa@test.local", "password": "Mfa-Test-1234!",
                              "code": code})
        self.assertTrue(result["access_token"])

    def test_content_status_workflow(self):
        principal = admin.authenticate(
            admin.login({"email": "root@test.local", "password": "Admin-Test-1234!"})["access_token"])
        draft = appdata.publish_content(principal, {
            "files": ["phrases.json"], "category": "learning", "status": "draft"})
        self.assertEqual(draft["status"], "draft")
        ids = [p["id"] for p in appdata.content_manifest("adult")["packages"]]
        self.assertNotIn(draft["id"], ids)
        for status in ("review", "approved", "published"):
            appdata.set_package_status(principal, draft["id"], status)
        ids = [p["id"] for p in appdata.content_manifest("adult")["packages"]]
        self.assertIn(draft["id"], ids)
        with self.assertRaises(auth.ApiError):
            appdata.set_package_status(principal, draft["id"], "draft")
        appdata.set_package_status(principal, draft["id"], "retired")
        ids = [p["id"] for p in appdata.content_manifest("adult")["packages"]]
        self.assertNotIn(draft["id"], ids)

    def test_passwords_never_stored_in_plain_text(self):
        self.register("plain", "plain@example.com")
        with db.db() as conn:
            stored = conn.execute("SELECT password_hash FROM users WHERE username='plain'").fetchone()[0]
        self.assertNotIn("Strong-Pass1!", stored)


if __name__ == "__main__":
    unittest.main()
