"""Authentication security tests: hashing, uniqueness, sessions, recovery.

Run: python3 -m unittest tests.test_auth_security -v

Everything here uses a throwaway SQLite file and synthetic accounts. No real
credential, no developer database, and no network. The point of the file is to
exercise the guarantees the sign-in screen stands on, not to re-test the routes:

  * a password is stored with the current KDF, unique salts, and an older hash
    is upgraded on the next successful sign-in;
  * two registrations racing for the same address cannot both win, and the
    loser is told so instead of crashing;
  * a session is rotated, revoked by logout, revoked by password change for
    other devices, and kept alive for the device that made the change;
  * a reset token is single-use, expires, and takes every other link with it;
  * sign-in failures and recovery requests do not reveal whether an account
    exists;
  * no audit row or stored record contains a password.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

TMP = Path(tempfile.mkdtemp(prefix="fluentify-authsec-"))
os.environ["FLUENTIFY_VAR"] = str(TMP)
os.environ["FLUENTIFY_DB"] = str(TMP / "test.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "auth-security-test-secret-long-enough-000"
os.environ["FLUENTIFY_ENV"] = "development"
os.environ["FLUENTIFY_CONTENT_DIR"] = str(TMP / "content")
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("FLUENTIFY_REQUIRE_VERIFICATION", None)
os.environ.pop("FLUENTIFY_EXPOSE_RESET_TOKEN", None)

from server import auth, config, db, security  # noqa: E402
from tests import dbutil  # noqa: E402

PASSWORD = "Strong-Pass1!"
_counter = 0


def tearDownModule():
    dbutil.cleanup()
    shutil.rmtree(TMP, ignore_errors=True)


def unique(prefix: str) -> tuple[str, str]:
    global _counter
    _counter += 1
    name = f"{prefix}{_counter}"
    return name, f"{name}@example.com"


def legacy_scrypt(password: str, n: int = 2 ** 14) -> str:
    """A hash in the shape the server used before the parameters were raised."""
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=8, p=1, dklen=32,
                            maxmem=256 * n * 8)
    b64 = lambda raw: __import__("base64").urlsafe_b64encode(raw).rstrip(b"=").decode()
    return f"scrypt${n}$8$1${b64(salt)}${b64(digest)}"


def make_user(prefix: str = "user", password: str = PASSWORD) -> dict:
    username, email = unique(prefix)
    return auth.register({"name": "Test Learner", "username": username, "email": email,
                          "password": password, "age": 24}, ip="10.1.0.1")


def sid_of(result: dict) -> str:
    return (security.read_token(result["access_token"], "user") or {}).get("sid", "")


class HashingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-hash")
        db.migrate()

    def test_current_scheme_and_parameters(self):
        stored = security.hash_password(PASSWORD)
        if security.ARGON2:
            self.assertTrue(stored.startswith("$argon2id$"))
            self.assertIn("m=19456", stored)
            self.assertIn("t=2", stored)
        else:
            self.assertTrue(stored.startswith("scrypt$"))
            scheme, n, r, p, salt, digest = stored.split("$")
            self.assertEqual((int(n), int(r), int(p)), (security.N, security.R, security.P))
            self.assertGreaterEqual(int(n), 2 ** 16)
            self.assertEqual(len(salt), 22)
            self.assertEqual(len(digest), 43)
        self.assertTrue(security.verify_password(PASSWORD, stored))
        self.assertFalse(security.verify_password(PASSWORD + "x", stored))
        self.assertFalse(security.needs_rehash(stored))

    def test_every_password_gets_its_own_salt(self):
        one = security.hash_password(PASSWORD)
        two = security.hash_password(PASSWORD)
        self.assertNotEqual(one, two)
        self.assertTrue(security.verify_password(PASSWORD, one))
        self.assertTrue(security.verify_password(PASSWORD, two))

    def test_older_scrypt_hash_still_verifies_and_is_flagged_for_upgrade(self):
        old = legacy_scrypt(PASSWORD)
        self.assertTrue(security.verify_password(PASSWORD, old))
        self.assertTrue(security.needs_rehash(old))

    def test_garbage_and_plaintext_are_refused(self):
        for stored in ("", PASSWORD, "scrypt$x$8$1$a$b", "bcrypt$xx", "scrypt$1024$8$1$a$b"):
            self.assertFalse(security.verify_password(PASSWORD, stored), stored)

    def test_absurd_parameters_are_not_attempted(self):
        # A crafted row must not make the server reserve 512 MiB.
        salt = "AAAAAAAAAAAAAAAAAAAAAA"
        digest = "A" * 43
        self.assertFalse(security.verify_password(PASSWORD, f"scrypt${2 ** 19}$8$1${salt}${digest}"))

    def test_ceiling_is_enforced(self):
        with self.assertRaises(ValueError):
            security.hash_password("x" * (security.MAX_PASSWORD + 1))
        self.assertFalse(security.verify_password("x" * (security.MAX_PASSWORD + 1),
                                                  security.hash_password(PASSWORD)))


class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-register")
        db.migrate()

    def test_duplicate_email_in_another_case_is_refused(self):
        username, email = unique("dup")
        auth.register({"name": "First Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        with self.assertRaises(auth.ApiError) as caught:
            auth.register({"name": "Second Learner", "username": username + "b",
                           "email": "  " + email.upper() + " ", "password": PASSWORD, "age": 30})
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.code, "account_exists")

    def test_duplicate_username_in_another_case_is_refused(self):
        username, email = unique("nick")
        auth.register({"name": "First Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        with self.assertRaises(auth.ApiError) as caught:
            auth.register({"name": "Second Learner", "username": username.upper(),
                           "email": unique("solo")[1], "password": PASSWORD, "age": 30})
        self.assertEqual(caught.exception.status, 409)

    def test_the_same_password_is_allowed_on_two_accounts(self):
        first = make_user("share")
        second = make_user("share")
        self.assertNotEqual(first["user"]["id"], second["user"]["id"])
        with db.db() as conn:
            hashes = [row["password_hash"] for row in conn.execute(
                "SELECT password_hash FROM users WHERE id IN (?,?)",
                (first["user"]["id"], second["user"]["id"]))]
        self.assertEqual(len(set(hashes)), 2)

    def test_race_in_registration_is_a_conflict_not_a_crash(self):
        """The pre-check passing is not the guarantee; the index is.

        Both requests see "no such account", the second INSERT loses at the
        unique index, and that has to arrive as a 409 with no partial rows.
        """
        username, email = unique("race")
        first = auth.register({"name": "First Learner", "username": username,
                               "email": email, "password": PASSWORD, "age": 30})
        with mock.patch.object(auth, "_existing_account", return_value=None):
            with self.assertRaises(auth.ApiError) as caught:
                auth.register({"name": "Second Learner", "username": username + "x",
                               "email": email, "password": PASSWORD, "age": 30})
        self.assertEqual(caught.exception.status, 409)
        with db.db() as conn:
            count = conn.execute("SELECT COUNT(*) AS n FROM users WHERE email=?",
                                 (email,)).fetchone()["n"]
            orphans = conn.execute(
                "SELECT COUNT(*) AS n FROM subscriptions WHERE user_id NOT IN "
                "(SELECT id FROM users)").fetchone()["n"]
        self.assertEqual(count, 1)
        self.assertEqual(orphans, 0)
        self.assertTrue(first["access_token"])

    def test_concurrent_registrations_create_exactly_one_account(self):
        username, email = unique("par")
        results: list[object] = []
        lock = threading.Lock()

        def attempt() -> None:
            try:
                outcome = auth.register({"name": "Racer Learner", "username": username,
                                         "email": email, "password": PASSWORD, "age": 30},
                                        ip="10.2.0.9")
            except Exception as exc:  # noqa: BLE001 - recorded for the assertion
                outcome = exc
            with lock:
                results.append(outcome)

        threads = [threading.Thread(target=attempt) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        wins = [r for r in results if isinstance(r, dict)]
        losses = [r for r in results if isinstance(r, auth.ApiError)]
        self.assertEqual(len(wins), 1, f"winners: {wins}")
        self.assertEqual(len(losses), 3, f"losers: {results}")
        self.assertTrue(all(loss.status == 409 for loss in losses))
        with db.db() as conn:
            count = conn.execute("SELECT COUNT(*) AS n FROM users WHERE email=?",
                                 (email,)).fetchone()["n"]
        self.assertEqual(count, 1)

    def test_weak_password_is_refused_by_the_backend(self):
        for weak in ("password", "Sh0r7!y", "alllowercase1!", "NoNumbers!", "NoSymbol1"):
            with self.assertRaises(auth.ApiError, msg=weak) as caught:
                username, email = unique("weak")
                auth.register({"name": "Weak Learner", "username": username, "email": email,
                               "password": weak, "age": 30})
            self.assertEqual(caught.exception.status, 400)

    def test_passwords_are_never_stored_or_audited(self):
        result = make_user("plain")
        with db.db() as conn:
            stored = conn.execute("SELECT password_hash FROM users WHERE id=?",
                                  (result["user"]["id"],)).fetchone()["password_hash"]
            audit_rows = conn.execute(
                "SELECT action, meta FROM audit_logs WHERE target=?",
                (result["user"]["id"],)).fetchall()
        self.assertNotIn(PASSWORD, stored)
        self.assertTrue(stored.startswith(("scrypt$", "$argon2id$")))
        for row in audit_rows:
            self.assertNotIn(PASSWORD, row["meta"] or "")
            self.assertNotIn(PASSWORD, row["action"])


class LoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-login")
        db.migrate()

    def test_failure_does_not_say_whether_the_account_exists(self):
        username, email = unique("enum")
        auth.register({"name": "Enum Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        with self.assertRaises(auth.ApiError) as wrong_password:
            auth.login({"identifier": username, "password": "Wrong-Pass1!"}, ip="10.3.0.1")
        with self.assertRaises(auth.ApiError) as no_account:
            auth.login({"identifier": "no-such-person-at-all", "password": "Wrong-Pass1!"},
                       ip="10.3.0.2")
        self.assertEqual(wrong_password.exception.status, no_account.exception.status)
        self.assertEqual(wrong_password.exception.code, no_account.exception.code)
        self.assertEqual(wrong_password.exception.message, no_account.exception.message)

    def test_repeated_failures_are_throttled(self):
        username, email = unique("brute")
        auth.register({"name": "Brute Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        statuses = []
        for _ in range(12):
            try:
                auth.login({"identifier": username, "password": "Wrong-Pass1!"}, ip="10.4.0.1")
                statuses.append(200)
            except auth.ApiError as exc:
                statuses.append(exc.status)
        self.assertIn(429, statuses)
        # and a correct password behind the throttle is also held back
        with self.assertRaises(auth.ApiError) as caught:
            auth.login({"identifier": username, "password": PASSWORD}, ip="10.4.0.1")
        self.assertEqual(caught.exception.status, 429)

    def test_an_older_hash_is_upgraded_after_a_successful_sign_in(self):
        username, email = unique("upgrade")
        user = auth.register({"name": "Upgrade Learner", "username": username, "email": email,
                              "password": PASSWORD, "age": 30})
        uid = user["user"]["id"]
        with db.db() as conn:
            conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                         (legacy_scrypt(PASSWORD), uid))
        auth.login({"identifier": username, "password": PASSWORD}, ip="10.5.0.1")
        with db.db() as conn:
            stored = conn.execute("SELECT password_hash FROM users WHERE id=?",
                                  (uid,)).fetchone()["password_hash"]
        self.assertFalse(stored.startswith("scrypt$16384$"), stored[:40])
        self.assertFalse(security.needs_rehash(stored))
        self.assertTrue(security.verify_password(PASSWORD, stored))

    def test_suspended_account_cannot_sign_in(self):
        user = make_user("susp")
        uid = user["user"]["id"]
        with db.db() as conn:
            conn.execute("UPDATE users SET status='suspended' WHERE id=?", (uid,))
        with self.assertRaises(auth.ApiError) as caught:
            auth.login({"identifier": user["user"]["username"], "password": PASSWORD},
                       ip="10.6.0.1")
        self.assertEqual(caught.exception.status, 403)


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-session")
        db.migrate()

    def test_refresh_rotates_and_retires_the_presented_token(self):
        user = make_user("rotate")
        first = user["refresh_token"]
        second = auth.refresh(first)["refresh_token"]
        self.assertNotEqual(first, second)
        with self.assertRaises(auth.ApiError):
            auth.refresh(first)
        self.assertTrue(auth.refresh(second)["access_token"])

    def test_logout_revokes_the_session(self):
        user = make_user("logout")
        auth.logout(user["refresh_token"])
        with self.assertRaises(auth.ApiError) as caught:
            auth.refresh(user["refresh_token"])
        self.assertEqual(caught.exception.status, 401)

    def test_password_change_keeps_this_device_and_signs_out_the_others(self):
        username, email = unique("change")
        user = auth.register({"name": "Change Learner", "username": username, "email": email,
                              "password": PASSWORD, "age": 30}, ip="10.7.0.1")
        uid = user["user"]["id"]
        here = sid_of(user)
        elsewhere = auth.login({"identifier": username, "password": PASSWORD}, ip="10.7.0.2")
        new_password = "Another-Pass2!"
        raw = auth.change_password(uid, {"current_password": PASSWORD,
                                         "new_password": new_password}, here, "10.7.0.1")
        self.assertTrue(raw, "the device that changed the password keeps its session")
        self.assertTrue(auth.refresh(raw)["access_token"])
        with self.assertRaises(auth.ApiError):
            auth.refresh(user["refresh_token"])  # rotated away with the change
        with self.assertRaises(auth.ApiError):
            auth.refresh(elsewhere["refresh_token"])
        self.assertTrue(auth.login({"identifier": username, "password": new_password},
                                   ip="10.7.0.3")["access_token"])
        with self.assertRaises(auth.ApiError):
            auth.login({"identifier": username, "password": PASSWORD}, ip="10.7.0.4")

    def test_password_change_needs_the_current_password(self):
        user = make_user("current")
        uid = user["user"]["id"]
        with self.assertRaises(auth.ApiError) as caught:
            auth.change_password(uid, {"current_password": "Wrong-Pass1!",
                                       "new_password": "Another-Pass2!"}, sid_of(user), "10.8.0.1")
        self.assertEqual(caught.exception.status, 403)
        # the account still accepts the old password and still refuses the new one
        self.assertTrue(auth.login({"identifier": user["user"]["username"], "password": PASSWORD},
                                   ip="10.8.0.2")["access_token"])
        with self.assertRaises(auth.ApiError):
            auth.login({"identifier": user["user"]["username"], "password": "Another-Pass2!"},
                       ip="10.8.0.3")

    def test_password_change_holds_the_policy_too(self):
        user = make_user("policy")
        with self.assertRaises(auth.ApiError) as caught:
            auth.change_password(user["user"]["id"], {"current_password": PASSWORD,
                                                      "new_password": "password"},
                                 sid_of(user), "10.9.0.1")
        self.assertEqual(caught.exception.status, 400)


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-reset")
        db.migrate()

    def test_reset_token_is_single_use_and_ends_sessions(self):
        username, email = unique("reset")
        user = auth.register({"name": "Reset Learner", "username": username, "email": email,
                              "password": PASSWORD, "age": 30})
        issued = auth.forgot({"email": email}, ip="10.10.0.1")
        token = issued["reset_token"]
        self.assertTrue(token)
        auth.reset({"token": token, "password": "Another-Pass2!"}, ip="10.10.0.2")
        with self.assertRaises(auth.ApiError):
            auth.reset({"token": token, "password": "Third-Pass3!"}, ip="10.10.0.3")
        with self.assertRaises(auth.ApiError):
            auth.refresh(user["refresh_token"])  # every old session is gone
        self.assertTrue(auth.login({"identifier": username, "password": "Another-Pass2!"},
                                   ip="10.10.0.4")["access_token"])

    def test_a_new_reset_link_retires_the_older_ones(self):
        username, email = unique("twice")
        auth.register({"name": "Twice Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        first = auth.forgot({"email": email}, ip="10.11.0.1")["reset_token"]
        second = auth.forgot({"email": email}, ip="10.11.0.2")["reset_token"]
        auth.reset({"token": second, "password": "Another-Pass2!"}, ip="10.11.0.3")
        with self.assertRaises(auth.ApiError):
            auth.reset({"token": first, "password": "Third-Pass3!"}, ip="10.11.0.4")

    def test_expired_token_is_refused(self):
        user = make_user("expire")
        raw = "expired-token-value-for-the-test"
        with db.db() as conn:
            conn.execute(
                "INSERT INTO one_time_tokens(id, user_id, purpose, token_hash, expires_at) "
                "VALUES (?,?,?,?,?)",
                (security.new_id("t"), user["user"]["id"], "reset", security.token_hash(raw),
                 auth.iso(auth.utc_now() - __import__("datetime").timedelta(minutes=1))))
        with self.assertRaises(auth.ApiError) as caught:
            auth.reset({"token": raw, "password": "Another-Pass2!"}, ip="10.12.0.1")
        self.assertEqual(caught.exception.code, "invalid_token")

    def test_recovery_requests_are_rate_limited(self):
        username, email = unique("flood")
        auth.register({"name": "Flood Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        statuses = []
        for _ in range(8):
            try:
                auth.forgot({"email": email}, ip="10.13.0.1")
                statuses.append(200)
            except auth.ApiError as exc:
                statuses.append(exc.status)
        self.assertIn(429, statuses)

    def test_recovery_answers_the_same_for_unknown_accounts(self):
        username, email = unique("shape")
        auth.register({"name": "Shape Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        known = auth.forgot({"email": email}, ip="10.14.0.1")
        unknown = auth.forgot({"email": "nobody-here@example.com"}, ip="10.14.0.2")
        # The token that comes back here is the development affordance for a
        # build with no mail provider; production answers both requests with
        # exactly {"ok": True} (the test below pins that), so the answer itself
        # never says whether the address has an account.
        self.assertEqual(unknown, {"ok": True})
        self.assertTrue(known["ok"])
        self.assertIn("reset_token", known)

    def test_production_never_returns_a_reset_token(self):
        username, email = unique("prod")
        auth.register({"name": "Prod Learner", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        previous = os.environ.get("FLUENTIFY_ENV")
        os.environ["FLUENTIFY_ENV"] = "production"
        try:
            self.assertTrue(config.is_production())
            result = auth.forgot({"email": email}, ip="10.15.0.1")
        finally:
            if previous is None:
                os.environ.pop("FLUENTIFY_ENV", None)
            else:
                os.environ["FLUENTIFY_ENV"] = previous
        self.assertNotIn("reset_token", result)
        self.assertEqual(result, {"ok": True})

    def test_a_weak_new_password_cannot_be_set_by_recovery(self):
        username, email = unique("weakreset")
        auth.register({"name": "Weak Reset", "username": username, "email": email,
                       "password": PASSWORD, "age": 30})
        token = auth.forgot({"email": email}, ip="10.16.0.1")["reset_token"]
        with self.assertRaises(auth.ApiError) as caught:
            auth.reset({"token": token, "password": "password"}, ip="10.16.0.2")
        self.assertEqual(caught.exception.status, 400)
        # and the link is still good, because nothing was changed
        auth.reset({"token": token, "password": "Another-Pass2!"}, ip="10.16.0.3")


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("authsec-audit")
        db.migrate()

    def test_success_and_failure_are_both_recorded(self):
        username, email = unique("audit")
        user = auth.register({"name": "Audit Learner", "username": username, "email": email,
                              "password": PASSWORD, "age": 30}, ip="10.17.0.1")
        auth.login({"identifier": username, "password": PASSWORD}, ip="10.17.0.1")
        with self.assertRaises(auth.ApiError):
            auth.login({"identifier": username, "password": "Wrong-Pass1!"}, ip="10.17.0.1")
        auth.logout(user["refresh_token"])
        with db.db() as conn:
            actions = {row["action"] for row in
                       conn.execute("SELECT action FROM audit_logs")}
            logins = [row["meta"] for row in conn.execute(
                "SELECT meta FROM audit_logs WHERE action LIKE 'auth.login%'")]
        for expected in ("auth.register", "auth.login", "auth.login_failed"):
            self.assertIn(expected, actions)
        for meta in logins:
            self.assertNotIn(PASSWORD, meta or "")
            self.assertNotIn("refresh", (meta or "").lower())


if __name__ == "__main__":
    unittest.main()
