"""Administrator identity, roles and the operations behind the admin panel.

Roles are a shortcut for a permission set, and every protected route asks for
the permission rather than the role name. A support agent cannot publish a
release no matter what the browser sends.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from typing import Any

from . import config, db, security
from .auth import (ApiError, _attempt, _clear_attempts, _session, _too_many,
                   iso, parse_iso, public_user, utc_now)

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "superadmin": {
        "dashboard.read", "users.read", "users.manage", "users.sessions",
        "users.subscription", "users.delete", "config.read", "config.write",
        "flags.read", "flags.write", "announcements.read", "announcements.write",
        "releases.read", "releases.write", "content.read", "content.write",
        "audit.read", "admins.read", "admins.write",
    },
    "operations": {
        "dashboard.read", "config.read", "config.write", "flags.read", "flags.write",
        "announcements.read", "announcements.write", "releases.read",
        "content.read", "audit.read",
    },
    "support": {
        "dashboard.read", "users.read", "users.manage", "users.sessions",
        "audit.read",
    },
    "content": {
        "dashboard.read", "content.read", "content.write", "audit.read",
    },
    "release": {
        "dashboard.read", "releases.read", "releases.write", "content.read",
        "audit.read",
    },
    "analyst": {
        "dashboard.read", "users.read", "audit.read",
    },
}


def permissions_for(role: str) -> set[str]:
    return ROLE_PERMISSIONS.get(role, set())


def admin_public(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"],
            "role": row["role"], "status": row["status"],
            "mfa_enabled": bool(row["totp_secret"]),
            "permissions": sorted(permissions_for(row["role"])),
            "created_at": row["created_at"]}


def create_admin(email: str, password: str, name: str = "Administrator",
                 role: str = "superadmin", actor: dict | None = None) -> dict:
    email = email.strip().lower()
    if role not in ROLE_PERMISSIONS:
        raise ApiError(400, "invalid_role", "Unknown administrator role.")
    if len(password) < 12:
        raise ApiError(400, "weak_password", "Administrator passwords need at least 12 characters.")
    with db.db() as conn:
        existing = conn.execute("SELECT id FROM admins WHERE email=?", (email,)).fetchone()
        if existing:
            raise ApiError(409, "admin_exists", "That administrator already exists.")
        aid = security.new_id("adm")
        conn.execute("INSERT INTO admins(id, email, name, password_hash, role) VALUES (?,?,?,?,?)",
                     (aid, email, name[:60], security.hash_password(password), role))
        db.audit(conn, (actor or {}).get("id", aid), (actor or {}).get("email", email),
                 "admin.create", aid, {"role": role})
        row = conn.execute("SELECT * FROM admins WHERE id=?", (aid,)).fetchone()
        return admin_public(row)


def login(payload: dict, ip: str = "") -> dict:
    email = str(payload.get("email") or "").strip().lower()[:254]
    password = str(payload.get("password") or "")
    code = str(payload.get("code") or "")
    if not email or not password:
        raise ApiError(400, "missing_credentials", "Enter your email and password.")
    with db.db() as conn:
        if _too_many(conn, email, ip, "admin_login", limit=8):
            raise ApiError(429, "rate_limited", "Too many attempts. Try again later.")
        row = conn.execute("SELECT * FROM admins WHERE lower(email)=?", (email,)).fetchone()
        if not row or not security.verify_password(password, row["password_hash"]):
            _attempt(conn, email, ip, "admin_login")
            db.audit(conn, None, email, "admin.login_failed", "", {}, ip)
            raise ApiError(401, "invalid_credentials", "Wrong email or password.")
        if row["status"] != "active":
            raise ApiError(403, "admin_disabled", "This administrator account is disabled.")
        if config.ADMIN_MFA_REQUIRED and not row["totp_secret"]:
            raise ApiError(403, "mfa_not_configured",
                           "This administrator must enrol MFA before signing in.")
        if row["totp_secret"]:
            if not code:
                raise ApiError(401, "mfa_required", "Enter the six-digit authenticator code.")
            if not security.totp_verify(row["totp_secret"], code):
                _attempt(conn, email, ip, "admin_login")
                raise ApiError(401, "invalid_mfa", "That authenticator code is not valid.")
        _clear_attempts(conn, email, "admin_login")
        raw, _ = security.refresh_token()
        sid = _session(conn, admin_id=row["id"], refresh_raw=raw,
                       ttl=config.ADMIN_REFRESH_TTL,
                       device={"label": "admin panel", "platform": "web",
                               "user_agent": payload.get("user_agent", "")}, ip=ip)
        token, expires = security.access_token(
            subject=row["id"], session_id=sid, kind="admin", ttl=config.ADMIN_ACCESS_TTL)
        db.audit(conn, row["id"], row["email"], "admin.login", row["id"], {}, ip)
        return {"access_token": token, "expires_in": expires,
                "refresh_token": raw, "admin": admin_public(row)}


def authenticate(token: str | None) -> dict:
    payload = security.read_token(token or "", expected="admin")
    if not payload:
        raise ApiError(401, "admin_auth_required", "Administrator sign-in required.")
    with db.db() as conn:
        row = conn.execute("SELECT * FROM admins WHERE id=?", (payload.get("sub"),)).fetchone()
        if not row or row["status"] != "active":
            raise ApiError(401, "admin_auth_required", "Administrator sign-in required.")
        session = conn.execute(
            "SELECT * FROM sessions WHERE id=? AND admin_id=? AND revoked_at IS NULL",
            (payload.get("sid"), row["id"])).fetchone()
        if not session:
            raise ApiError(401, "admin_session_ended", "Administrator session ended. Sign in again.")
        exp = parse_iso(session["expires_at"])
        if exp and exp < utc_now():
            raise ApiError(401, "admin_session_ended", "Administrator session expired. Sign in again.")
        return {**admin_public(row), "session_id": payload.get("sid")}


def require(admin: dict, permission: str) -> None:
    if permission not in permissions_for(admin.get("role", "")):
        raise ApiError(403, "forbidden", "Your role does not allow this operation.")


def logout(admin: dict) -> None:
    with db.db() as conn:
        conn.execute("UPDATE sessions SET revoked_at=? WHERE id=?",
                     (iso(), admin["session_id"]))


def enrol_mfa(admin: dict) -> dict:
    secret = security.new_totp_secret()
    with db.db() as conn:
        conn.execute("UPDATE admins SET totp_secret=?, updated_at=? WHERE id=?",
                     (secret, iso(), admin["id"]))
        db.audit(conn, admin["id"], admin["email"], "admin.mfa_enrol", admin["id"])
    uri = (f"otpauth://totp/Fluentify:{admin['email']}?secret={secret}"
           f"&issuer=Fluentify&period=30&digits=6")
    return {"secret": secret, "uri": uri}


def dashboard() -> dict:
    with db.db() as conn:
        users = conn.execute(
            "SELECT status, COUNT(*) AS n FROM users GROUP BY status").fetchall()
        counts = {row["status"]: row["n"] for row in users}
        total = sum(counts.values())
        since = iso(utc_now() - timedelta(days=7))
        recent = conn.execute("SELECT COUNT(*) AS n FROM users WHERE created_at>=?",
                              (since,)).fetchone()["n"]
        sessions = conn.execute(
            "SELECT COUNT(*) AS n FROM sessions WHERE revoked_at IS NULL AND expires_at>?",
            (iso(),)).fetchone()["n"]
        config_version = db.get_setting("active_config_version", "1")
        content = conn.execute(
            "SELECT * FROM content_packages WHERE status='published' ORDER BY published_at DESC LIMIT 1"
        ).fetchone()
        release = conn.execute(
            "SELECT * FROM releases WHERE status='published' ORDER BY version_code DESC LIMIT 1"
        ).fetchone()
        audits = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 8").fetchall()
        db_ok = conn.execute("SELECT 1").fetchone() is not None
    return {
        "users": {"total": total, "active": counts.get("active", 0),
                  "suspended": counts.get("suspended", 0),
                  "unverified": counts.get("unverified", 0),
                  "recent_7d": recent},
        "sessions_open": sessions,
        "config_version": int(config_version or 1),
        "content": ({"id": content["id"], "category": content["category"],
                     "version": content["version"]} if content else None),
        "release": ({"version": release["version_name"],
                     "platform": release["platform"],
                     "channel": release["channel"]} if release else None),
        "health": {"database": "ok" if db_ok else "error",
                   "environment": config.environment()},
        "recent_audit": [{"id": r["id"], "action": r["action"],
                          "actor_email": r["actor_email"], "target": r["target"],
                          "created_at": r["created_at"]} for r in audits],
    }


def _privacy(user: dict, role: str) -> dict:
    """Kids' contact details stay visible only to a superadmin.

    Support can still recognise the account and change its status, which is
    what a support case needs; the child's email is not part of that job.
    """
    if user.get("audience") == "kids" and role != "superadmin":
        user = dict(user)
        user["email"] = "hidden (kids account)"
    return user


def list_users(query: str = "", status: str = "", limit: int = 50, offset: int = 0,
               role: str = "analyst") -> dict:
    limit = max(1, min(200, int(limit or 50)))
    offset = max(0, int(offset or 0))
    clauses, params = [], []
    if query:
        clauses.append("(lower(username) LIKE ? OR lower(email) LIKE ? OR lower(name) LIKE ?)")
        like = f"%{query.lower()[:80]}%"
        params.extend([like, like, like])
    if status:
        clauses.append("status=?")
        params.append(status)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with db.db() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS n FROM users {where}", params).fetchone()["n"]
        rows = conn.execute(
            f"SELECT * FROM users {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (*params, limit, offset)).fetchall()
    return {"total": total, "users": [_privacy(public_user(r), role) for r in rows],
            "limit": limit, "offset": offset}


def get_user(user_id: str, role: str = "analyst") -> dict:
    with db.db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        sub = conn.execute("SELECT * FROM subscriptions WHERE user_id=?", (user_id,)).fetchone()
        devices = conn.execute(
            "SELECT id, device_label, platform, last_seen_at, created_at FROM sessions "
            "WHERE user_id=? AND revoked_at IS NULL ORDER BY last_seen_at DESC",
            (user_id,)).fetchall()
    data = _privacy(public_user(row), role)
    data["subscription"] = ({"plan": sub["plan"], "status": sub["status"],
                             "current_period_end": sub["current_period_end"]}
                            if sub else None)
    data["sessions"] = [dict(d) for d in devices]
    return data


def set_user_status(admin: dict, user_id: str, status: str, ip: str = "") -> dict:
    if status not in ("active", "suspended", "disabled", "unverified"):
        raise ApiError(400, "invalid_status", "Unknown account status.")
    with db.db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        if row["status"] == "deleted":
            raise ApiError(400, "deleted", "A deleted account cannot be reactivated.")
        conn.execute("UPDATE users SET status=?, updated_at=? WHERE id=?",
                     (status, iso(), user_id))
        if status in ("suspended", "disabled"):
            conn.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                         (iso(), user_id))
        db.audit(conn, admin["id"], admin["email"], "user.status", user_id,
                 {"before": row["status"], "after": status}, ip)
        return {"id": user_id, "status": status}


def revoke_sessions(admin: dict, user_id: str, ip: str = "") -> None:
    with db.db() as conn:
        row = conn.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        conn.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                     (iso(), user_id))
        db.audit(conn, admin["id"], admin["email"], "user.sessions_revoke", user_id, {}, ip)


def set_subscription(admin: dict, user_id: str, payload: dict, ip: str = "") -> dict:
    plan = str(payload.get("plan") or "free")[:40]
    status = str(payload.get("status") or "active")
    if status not in ("active", "trialing", "past_due", "canceled", "none"):
        raise ApiError(400, "invalid_subscription", "Unknown subscription status.")
    with db.db() as conn:
        row = conn.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        conn.execute(
            "INSERT INTO subscriptions(user_id, plan, status, current_period_end, updated_at)"
            " VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET plan=excluded.plan,"
            " status=excluded.status, current_period_end=excluded.current_period_end,"
            " updated_at=excluded.updated_at",
            (user_id, plan, status, payload.get("current_period_end"), iso()))
        db.audit(conn, admin["id"], admin["email"], "user.subscription", user_id,
                 {"plan": plan, "status": status}, ip)
        return {"plan": plan, "status": status}


def soft_delete(admin: dict, user_id: str, ip: str = "") -> None:
    if admin["id"] == user_id:
        raise ApiError(400, "self_delete", "You cannot delete your own account here.")
    with db.db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        conn.execute("UPDATE users SET status='deleted', deleted_at=?, updated_at=? WHERE id=?",
                     (iso(), iso(), user_id))
        conn.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                     (iso(), user_id))
        db.audit(conn, admin["id"], admin["email"], "user.delete", user_id,
                 {"email": row["email"]}, ip)


def audit_logs(limit: int = 100, offset: int = 0, action: str = "") -> dict:
    limit = max(1, min(200, int(limit or 100)))
    offset = max(0, int(offset or 0))
    with db.db() as conn:
        if action:
            rows = conn.execute(
                "SELECT * FROM audit_logs WHERE action LIKE ? ORDER BY id DESC LIMIT ? OFFSET ?",
                (f"%{action[:60]}%", limit, offset)).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset)).fetchall()
    return {"logs": [{"id": r["id"], "action": r["action"], "actor_email": r["actor_email"],
                      "actor_id": r["actor_id"], "target": r["target"],
                      "meta": json.loads(r["meta"] or "{}"), "ip": r["ip"],
                      "created_at": r["created_at"]} for r in rows]}


def list_admins() -> list[dict]:
    with db.db() as conn:
        return [admin_public(r) for r in conn.execute("SELECT * FROM admins ORDER BY created_at")]
