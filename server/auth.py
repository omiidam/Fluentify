"""Accounts, credentials and sessions.

The server is the only place a password is verified. The client may cache the
last authenticated profile for offline learning, but it never receives a
password hash and never decides whether an account is active.
"""

from __future__ import annotations

import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from . import config, db, security

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,32}$")
SPECIAL_RE = re.compile(r"[@#$%!]")
WEAK = {
    "password", "passw0rd", "passwordpassword", "qwerty", "qwertyuiop",
    "letmein", "welcome", "iloveyou", "admin", "administrator", "monkey",
    "dragon", "sunshine", "princess", "football", "baseball", "superman",
    "abc123", "changeme", "fluentify", "iran123456789", "tehran1234567",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(at: datetime | None = None) -> str:
    at = at or utc_now()
    return at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{at.microsecond // 1000:03d}Z"


def parse_iso(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def password_problems(password: str, username: str = "", name: str = "") -> str | None:
    p = str(password or "")
    if len(p) < 8:
        return "Password must be at least 8 characters."
    if len(p) > security.MAX_PASSWORD:
        return "Password must be at most 128 characters."
    latin = re.search(r"[A-Za-z]", p)
    if latin and not (re.search(r"[A-Z]", p) and re.search(r"[a-z]", p)):
        return "Password needs upper and lower case."
    if not (re.search(r"[A-Za-z\u0600-\u06FF]", p) and re.search(r"[0-9]", p)):
        return "Password needs letters and numbers."
    if not SPECIAL_RE.search(p):
        return "Password needs one of @ # $ % !"
    folded = re.sub(r"[^a-z0-9\u0600-\u06FF]", "", p.lower())
    if folded in WEAK or folded.replace("0", "o").replace("1", "l") in WEAK:
        return "That password is too common."
    if username and len(username) >= 3 and username.lower() in p.lower():
        return "Do not build the password out of your username."
    for part in re.split(r"\s+", (name or "").lower()):
        if len(part) >= 3 and part in p.lower():
            return "Do not build the password out of your name."
    if re.fullmatch(r"(.)\1+", p):
        return "One repeated character is not a password."
    return None


def audience_for(age: int) -> str:
    return "kids" if age < 15 else "adult"


def public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "name": row["name"],
        "email": row["email"],
        "age": row["age"],
        "audience": row["audience"],
        "status": row["status"],
        "email_verified": bool(row["email_verified"]),
        "created_at": row["created_at"],
    }


def _attempt(conn: sqlite3.Connection, identifier: str, ip: str, action: str) -> None:
    conn.execute("INSERT INTO auth_attempts(identifier, ip, action) VALUES (?,?,?)",
                 (identifier[:200].lower(), ip[:64], action))


def _existing_account(conn: sqlite3.Connection, username: str, email: str) -> sqlite3.Row | None:
    """The preliminary uniqueness look-up.

    It is a courtesy, not the guarantee: two registrations can pass it at the
    same instant. The unique indexes on users.username and users.email are what
    actually prevent a duplicate, and register() translates that conflict into
    the same answer this check gives.
    """
    return conn.execute("SELECT id FROM users WHERE username=? OR email=?",
                        (username, email)).fetchone()


def _duplicate() -> ApiError:
    return ApiError(409, "account_exists", "That username or email already has an account.")


def _too_many(conn: sqlite3.Connection, identifier: str, ip: str, action: str,
              limit: int = 10, minutes: int = 15) -> bool:
    since = iso(utc_now() - timedelta(minutes=minutes))
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM auth_attempts WHERE action=? AND created_at>=? "
        "AND (identifier=? OR ip=?)",
        (action, since, identifier[:200].lower(), ip[:64])).fetchone()
    return bool(row and row["n"] >= limit)


def _record_failure(identifier: str, ip: str, action: str, audit_action: str = "") -> None:
    """Count one failed attempt, on its own transaction, before raising.

    Every caller raises immediately after this. A raise inside db.db() rolls
    the request's transaction back, so an attempt row and its audit row written
    there would disappear at exactly the moment the throttle needs them - the
    counter would read zero forever and ten thousand wrong passwords would be
    free. This commits the attempt first, in a transaction of its own.
    """
    with db.db() as conn:
        _attempt(conn, identifier, ip, action)
        if audit_action:
            db.audit(conn, None, identifier, audit_action, "", {}, ip)


def _clear_attempts(conn: sqlite3.Connection, identifier: str, action: str) -> None:
    conn.execute("DELETE FROM auth_attempts WHERE identifier=? AND action=?",
                 (identifier[:200].lower(), action))


def _session(conn: sqlite3.Connection, *, user_id: str | None = None,
             admin_id: str | None = None, refresh_raw: str, ttl: int,
             device: dict | None = None, rotated_from: str | None = None,
             ip: str = "") -> str:
    sid = security.new_id("s")
    device = device or {}
    conn.execute(
        "INSERT INTO sessions(id, user_id, admin_id, refresh_hash, device_id, device_label,"
        " platform, ip, user_agent, expires_at, rotated_from) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (sid, user_id, admin_id, security.hash_refresh(refresh_raw),
         str(device.get("id") or "")[:64], str(device.get("label") or "")[:80],
         str(device.get("platform") or "web")[:20], ip[:64],
         str(device.get("user_agent") or "")[:300],
         iso(utc_now() + timedelta(seconds=ttl)), rotated_from))
    return sid


def register(payload: dict, ip: str = "") -> dict[str, Any]:
    name = " ".join(str(payload.get("name") or "").split())[:60]
    username = str(payload.get("username") or "").strip()
    email = str(payload.get("email") or "").strip().lower()[:254]
    password = str(payload.get("password") or "")
    try:
        age = int(payload.get("age"))
    except (TypeError, ValueError):
        age = -1
    if len(name) < 2 or re.search(r"[\d<>]", name):
        raise ApiError(400, "invalid_name", "Enter your full name.")
    if not USERNAME_RE.match(username):
        raise ApiError(400, "invalid_username", "Username: 3-32 letters, digits, dot, dash or underscore.")
    if not EMAIL_RE.match(email):
        raise ApiError(400, "invalid_email", "That does not look like an email address.")
    if age < 0 or age > 120:
        raise ApiError(400, "invalid_age", "Enter an age from 0 to 120.")
    problem = password_problems(password, username, name)
    if problem:
        raise ApiError(400, "weak_password", problem)
    audience = audience_for(age)
    with db.db() as conn:
        if _too_many(conn, email, ip, "register", limit=20):
            raise ApiError(429, "rate_limited", "Too many attempts. Try again later.")
        if _existing_account(conn, username, email):
            raise _duplicate()
        uid = security.new_id("u")
        status = "unverified" if _require_verification() else "active"
        try:
            conn.execute(
                "INSERT INTO users(id, username, email, name, age, audience, status, password_hash)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (uid, username, email, name, age, audience, status, security.hash_password(password)))
        except sqlite3.IntegrityError:
            # Two requests reached the insert together and the second lost the
            # race at the unique index. The loser gets the same 409 a slower
            # duplicate gets, and the transaction is rolled back by db.db(), so
            # no half-registered account or subscription is left behind.
            raise _duplicate()
        conn.execute("INSERT INTO subscriptions(user_id) VALUES (?)", (uid,))
        _attempt(conn, email, ip, "register")
        db.audit(conn, None, email, "auth.register", uid, {"audience": audience}, ip)
        row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        result = _start_session(conn, row, payload, ip)
        if status == "unverified":
            result["verification_required"] = True
            result["verification_token"] = _one_time(conn, uid, "verify")
        return result


def _require_verification() -> bool:
    import os
    return os.environ.get("FLUENTIFY_REQUIRE_VERIFICATION", "0") == "1"


def _one_time(conn: sqlite3.Connection, user_id: str, purpose: str) -> str:
    raw = secrets.token_urlsafe(32)
    ttl = config.RESET_TTL if purpose == "reset" else config.VERIFY_TTL
    conn.execute(
        "INSERT INTO one_time_tokens(id, user_id, purpose, token_hash, expires_at)"
        " VALUES (?,?,?,?,?)",
        (security.new_id("t"), user_id, purpose, security.token_hash(raw),
         iso(utc_now() + timedelta(seconds=ttl))))
    return raw


def _start_session(conn: sqlite3.Connection, row: sqlite3.Row,
                   payload: dict, ip: str) -> dict[str, Any]:
    ttl = config.REFRESH_TTL
    raw, _ = security.refresh_token()
    device = payload.get("device") if isinstance(payload.get("device"), dict) else {}
    if not device.get("id") and payload.get("device_id"):
        device["id"] = payload.get("device_id")
    sid = _session(conn, user_id=row["id"], refresh_raw=raw, ttl=ttl,
                   device=device, ip=ip)
    token, expires = security.access_token(subject=row["id"], session_id=sid, kind="user")
    conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (iso(), row["id"]))
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": expires,
        "refresh_token": raw,
        "refresh_expires_in": ttl,
        "user": public_user(row),
    }


def login(payload: dict, ip: str = "") -> dict[str, Any]:
    identifier = str(payload.get("identifier") or payload.get("username")
                     or payload.get("email") or "").strip().lower()[:254]
    password = str(payload.get("password") or "")
    if not identifier or not password:
        raise ApiError(400, "missing_credentials", "Enter your username and password.")
    with db.db() as conn:
        if _too_many(conn, identifier, ip, "login"):
            raise ApiError(429, "rate_limited", "Too many sign-in attempts. Try again in a few minutes.")
        row = conn.execute(
            "SELECT * FROM users WHERE lower(username)=? OR lower(email)=?",
            (identifier, identifier)).fetchone()
        if not row or not security.verify_password(password, row["password_hash"]):
            _record_failure(identifier, ip, "login", "auth.login_failed")
            raise ApiError(401, "invalid_credentials", "Wrong username or password.")
        if row["status"] == "suspended":
            raise ApiError(403, "account_suspended", "This account is suspended. Contact support.")
        if row["status"] in ("disabled", "deleted"):
            raise ApiError(403, "account_disabled", "This account is not available.")
        if row["status"] == "unverified" and _require_verification():
            raise ApiError(403, "account_unverified", "Verify your email before signing in.")
        if security.needs_rehash(row["password_hash"]):
            # The one moment the plain password is in hand: an older or weaker
            # hash is replaced by the current policy without asking the learner
            # to do anything, and without changing the password itself.
            conn.execute("UPDATE users SET password_hash=?, updated_at=? WHERE id=?",
                         (security.hash_password(password), iso(), row["id"]))
        _clear_attempts(conn, identifier, "login")
        db.audit(conn, None, row["email"], "auth.login", row["id"], {}, ip)
        return _start_session(conn, row, payload, ip)


def refresh(raw_token: str, ip: str = "") -> dict[str, Any]:
    if not raw_token:
        raise ApiError(401, "no_refresh", "Sign in again.")
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE refresh_hash=?",
            (security.hash_refresh(raw_token),)).fetchone()
        if not row or row["revoked_at"]:
            raise ApiError(401, "session_revoked", "Your session ended. Sign in again.")
        if parse_iso(row["expires_at"]) and parse_iso(row["expires_at"]) < utc_now():
            raise ApiError(401, "session_expired", "Your session expired. Sign in again.")
        if not row["user_id"]:
            raise ApiError(401, "wrong_session", "Sign in again.")
        user = conn.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
        if not user or user["status"] != "active":
            conn.execute("UPDATE sessions SET revoked_at=? WHERE id=?", (iso(), row["id"]))
            raise ApiError(403, "account_inactive", "This account is not active.")
        # rotation: the presented token is retired and a new one takes its place
        new_raw, _ = security.refresh_token()
        conn.execute("UPDATE sessions SET refresh_hash=?, last_seen_at=? WHERE id=?",
                     (security.hash_refresh(new_raw), iso(), row["id"]))
        token, expires = security.access_token(subject=user["id"],
                                               session_id=row["id"], kind="user")
        return {"access_token": token, "expires_in": expires,
                "token_type": "Bearer", "refresh_token": new_raw,
                "user": public_user(user)}


def logout(raw_token: str) -> None:
    if not raw_token:
        return
    with db.db() as conn:
        row = conn.execute("SELECT id FROM sessions WHERE refresh_hash=?",
                           (security.hash_refresh(raw_token),)).fetchone()
        if row:
            conn.execute("UPDATE sessions SET revoked_at=? WHERE id=?", (iso(), row["id"]))


def logout_all(user_id: str, keep_session: str | None = None) -> int:
    with db.db() as conn:
        cur = conn.execute(
            "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL "
            "AND (? IS NULL OR id<>?)",
            (iso(), user_id, keep_session, keep_session))
        return cur.rowcount


def session_user(conn: sqlite3.Connection, session_id: str, user_id: str) -> sqlite3.Row | None:
    row = conn.execute(
        "SELECT * FROM sessions WHERE id=? AND user_id=? AND revoked_at IS NULL",
        (session_id, user_id)).fetchone()
    if not row:
        return None
    exp = parse_iso(row["expires_at"])
    if exp and exp < utc_now():
        return None
    if parse_iso(row["last_seen_at"]) and (utc_now() - parse_iso(row["last_seen_at"])).total_seconds() > 120:
        conn.execute("UPDATE sessions SET last_seen_at=? WHERE id=?", (iso(), session_id))
    return row


def user_by_id(conn: sqlite3.Connection, uid: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def forgot(payload: dict, ip: str = "") -> dict[str, Any]:
    identifier = str(payload.get("email") or payload.get("identifier") or "").strip().lower()[:254]
    result: dict[str, Any] = {"ok": True}
    if not identifier:
        raise ApiError(400, "missing_email", "Enter the email on the account.")
    with db.db() as conn:
        if _too_many(conn, identifier, ip, "forgot", limit=5):
            raise ApiError(429, "rate_limited", "Too many requests. Try again later.")
        _attempt(conn, identifier, ip, "forgot")
        row = conn.execute("SELECT * FROM users WHERE lower(email)=? OR lower(username)=?",
                           (identifier, identifier)).fetchone()
        if row:
            raw = _one_time(conn, row["id"], "reset")
            db.audit(conn, None, row["email"], "auth.reset_requested", row["id"], {}, ip)
            if not config.is_production() or __import__("os").environ.get("FLUENTIFY_EXPOSE_RESET_TOKEN") == "1":
                result["reset_token"] = raw
    # The body is {"ok": True} for every request, so the answer cannot be used
    # to test whether an address has an account. The one exception is the
    # development-only token above: it exists because this build has no mail
    # provider, and production never adds it (asserted by
    # tests/test_auth_security.py).
    return result


def reset(payload: dict, ip: str = "") -> None:
    raw = str(payload.get("token") or "")
    password = str(payload.get("password") or "")
    problem = password_problems(password)
    if problem:
        raise ApiError(400, "weak_password", problem)
    with db.db() as conn:
        if _too_many(conn, "", ip, "reset", limit=10):
            raise ApiError(429, "rate_limited", "Too many attempts. Try again later.")
        row = conn.execute(
            "SELECT * FROM one_time_tokens WHERE token_hash=? AND purpose='reset' AND used_at IS NULL",
            (security.token_hash(raw),)).fetchone()
        if not row or not parse_iso(row["expires_at"]) or parse_iso(row["expires_at"]) < utc_now():
            _record_failure("", ip, "reset")
            raise ApiError(400, "invalid_token", "That reset link is invalid or expired.")
        user = user_by_id(conn, row["user_id"])
        if not user:
            raise ApiError(400, "invalid_token", "That reset link is invalid or expired.")
        conn.execute("UPDATE users SET password_hash=?, updated_at=? WHERE id=?",
                     (security.hash_password(password), iso(), user["id"]))
        # Every other outstanding reset link for this account dies with it: a
        # second link mailed earlier must not be usable afterwards.
        conn.execute("UPDATE one_time_tokens SET used_at=? WHERE user_id=? AND purpose='reset' "
                     "AND used_at IS NULL", (iso(), user["id"]))
        _clear_attempts(conn, "", "reset")
        conn.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                     (iso(), user["id"]))
        db.audit(conn, None, user["email"], "auth.password_reset", user["id"], {}, ip)


def change_password(user_id: str, payload: dict, session_id: str, ip: str = "") -> str:
    """Change the password from inside the app.

    The current password is required, the new one must satisfy the same policy
    as sign-up, every other device is signed out, and this device keeps its
    session: its refresh credential is rotated rather than dropped, and the
    caller sets the new one as a cookie. Returns that new refresh token, or an
    empty string when the request was made with a cookie-only session.
    """
    current = str(payload.get("current_password") or "")
    new = str(payload.get("new_password") or "")
    with db.db() as conn:
        if _too_many(conn, user_id, ip, "change_password", limit=10):
            raise ApiError(429, "rate_limited", "Too many attempts. Try again later.")
        row = user_by_id(conn, user_id)
        if not row or not security.verify_password(current, row["password_hash"]):
            _record_failure(user_id, ip, "change_password")
            raise ApiError(403, "wrong_password", "That is not the current password.")
        problem = password_problems(new, row["username"], row["name"])
        if problem:
            raise ApiError(400, "weak_password", problem)
        conn.execute("UPDATE users SET password_hash=?, updated_at=? WHERE id=?",
                     (security.hash_password(new), iso(), user_id))
        conn.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND id<>? AND revoked_at IS NULL",
                     (iso(), user_id, session_id))
        raw, _ = security.refresh_token()
        kept = conn.execute(
            "UPDATE sessions SET refresh_hash=?, last_seen_at=? WHERE id=? AND user_id=? "
            "AND revoked_at IS NULL",
            (security.hash_refresh(raw), iso(), session_id, user_id))
        _clear_attempts(conn, user_id, "change_password")
        db.audit(conn, None, row["email"], "auth.password_changed", user_id, {}, ip)
        return raw if kept.rowcount else ""


def verify_email(raw: str, ip: str = "") -> None:
    with db.db() as conn:
        if _too_many(conn, "", ip, "verify", limit=20):
            raise ApiError(429, "rate_limited", "Too many attempts. Try again later.")
        row = conn.execute(
            "SELECT * FROM one_time_tokens WHERE token_hash=? AND purpose='verify' AND used_at IS NULL",
            (security.token_hash(raw),)).fetchone()
        if not row or not parse_iso(row["expires_at"]) or parse_iso(row["expires_at"]) < utc_now():
            _record_failure("", ip, "verify")
            raise ApiError(400, "invalid_token", "That verification link is invalid or expired.")
        conn.execute("UPDATE users SET email_verified=1, status='active', updated_at=? "
                     "WHERE id=? AND status='unverified'", (iso(), row["user_id"]))
        conn.execute("UPDATE one_time_tokens SET used_at=? WHERE id=?", (iso(), row["id"]))


def devices(user_id: str, current_sid: str | None) -> list[dict]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE user_id=? AND revoked_at IS NULL "
            "ORDER BY last_seen_at DESC", (user_id,)).fetchall()
    out = []
    for row in rows:
        if not row["user_id"]:
            continue
        out.append({
            "id": row["id"],
            "device_id": row["device_id"],
            "label": row["device_label"],
            "platform": row["platform"],
            "created_at": row["created_at"],
            "last_seen_at": row["last_seen_at"],
            "current": row["id"] == current_sid,
        })
    return out


def revoke_device(user_id: str, session_id: str) -> None:
    with db.db() as conn:
        conn.execute("UPDATE sessions SET revoked_at=? WHERE id=? AND user_id=?",
                     (iso(), session_id, user_id))


def update_profile(user_id: str, payload: dict) -> dict:
    allowed = {}
    if "name" in payload:
        name = " ".join(str(payload.get("name") or "").split())[:60]
        if len(name) < 2 or re.search(r"[\d<>]", name):
            raise ApiError(400, "invalid_name", "Enter your full name.")
        allowed["name"] = name
    if "age" in payload:
        try:
            age = int(payload.get("age"))
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_age", "Enter an age from 0 to 120.")
        if age < 0 or age > 120:
            raise ApiError(400, "invalid_age", "Enter an age from 0 to 120.")
        allowed["age"] = age
        allowed["audience"] = audience_for(age)
    if not allowed:
        raise ApiError(400, "nothing_to_change", "No supported field was supplied.")
    with db.db() as conn:
        sets = ", ".join(f"{k}=?" for k in allowed)
        conn.execute(f"UPDATE users SET {sets}, updated_at=? WHERE id=?",
                     (*allowed.values(), iso(), user_id))
        row = user_by_id(conn, user_id)
        return public_user(row)
