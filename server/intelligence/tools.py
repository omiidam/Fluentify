"""Allowlisted tools. The model never touches SQL, the filesystem or a shell.

Every handler is a fixed Python function with typed, bounded arguments and its
own server-side permission check. Results are returned as data with a source
and timestamp so the UI can separate verified facts from model interpretation.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .. import admin as admin_service
from .. import appdata, auth, config, db
from ..auth import ApiError, iso, utc_now
from . import knowledge


def _now() -> str:
    return iso()


def _is_admin(principal) -> bool:
    return isinstance(principal, dict) and "permissions" in principal


def _require_admin(principal, permission: str) -> dict:
    if not _is_admin(principal):
        raise ApiError(403, "tool_denied", "This tool is only available to administrators.")
    admin_service.require(principal, permission)
    return principal


def _user_row(user_id: str):
    with db.db() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def _own_user(principal, user_id: str | None) -> str:
    """A learner may only read themselves; staff may name an account."""
    if _is_admin(principal):
        _require_admin(principal, "users.read")
        if not user_id:
            raise ApiError(400, "missing_user", "user_id is required for staff.")
        return user_id[:80]
    if user_id and str(user_id) != principal["id"]:
        raise ApiError(403, "tool_denied", "You can only read your own records.")
    return principal["id"]


# --------------------------------------------------------------- learning
def search_knowledge(principal, args: dict) -> dict:
    domain = str(args.get("domain") or "").strip()[:20] or None
    if domain not in (None, "application", "educational", "business", "code"):
        raise ApiError(400, "invalid_domain", "Unknown knowledge domain.")
    rows = knowledge.search(str(args.get("query") or ""), domain=domain,
                            audience=str(args.get("audience") or "adult"),
                            limit=int(args.get("limit") or 5))
    return {"source": "knowledge_index", "at": _now(), "results": rows}


def get_word_details(principal, args: dict) -> dict:
    entry = knowledge.lookup_word(str(args.get("word") or ""))
    if not entry:
        raise ApiError(404, "not_found", "That word or expression is not in the dictionary.")
    entry["at"] = _now()
    return entry


def get_cefr_descriptor(principal, args: dict) -> dict:
    rows = knowledge.search("CEFR descriptor " + str(args.get("level") or ""),
                            domain="educational", limit=3)
    return {"source": "level_test.json", "at": _now(), "results": rows}


def get_assessment_rubric(principal, args: dict) -> dict:
    rows = knowledge.search("assessment scoring rubric", domain="educational", limit=3)
    return {"source": "level_test.json", "at": _now(), "results": rows}


def get_learner_profile(principal, args: dict) -> dict:
    user_id = _own_user(principal, args.get("user_id"))
    row = _user_row(user_id)
    if not row:
        raise ApiError(404, "not_found", "No such account.")
    profile = auth.public_user(row)
    if _is_admin(principal) and row["audience"] == "kids":
        # Kids privacy: staff see operational fields, not personal detail.
        profile = {k: profile[k] for k in ("id", "audience", "status", "created_at")}
    return {"source": "users", "at": _now(), "learner": profile}


def get_learning_progress(principal, args: dict) -> dict:
    user_id = _own_user(principal, args.get("user_id"))
    with db.db() as conn:
        rows = conn.execute(
            "SELECT record_id, revision, updated_at FROM sync_records"
            " WHERE user_id=? AND deleted=0 ORDER BY updated_at DESC LIMIT 60",
            (user_id,)).fetchall()
    return {"source": "sync_records", "at": _now(), "records": [
        {"record": r["record_id"], "revision": r["revision"], "updated_at": r["updated_at"]}
        for r in rows]}


def get_assessment_history(principal, args: dict) -> dict:
    user_id = _own_user(principal, args.get("user_id"))
    with db.db() as conn:
        rows = conn.execute(
            "SELECT id, target_level, engine_level, human_review, created_at"
            " FROM ai_assessments WHERE user_id=? ORDER BY created_at DESC LIMIT 20",
            (user_id,)).fetchall()
    return {"source": "ai_assessments", "at": _now(),
            "evaluations": [dict(r) for r in rows]}


# ------------------------------------------------------------- admin reads
def get_admin_dashboard_summary(principal, args: dict) -> dict:
    _require_admin(principal, "dashboard.read")
    data = admin_service.dashboard()
    return {"source": "admin.dashboard", "at": _now(), **data}


def search_user_accounts(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    query = str(args.get("query") or "")[:120]
    data = admin_service.list_users(query, str(args.get("status") or ""), 10, 0,
                                    principal.get("role", "analyst"))
    return {"source": "users", "at": _now(), "total": data["total"], "users": data["users"]}


def get_user_account_summary(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    user_id = str(args.get("user_id") or "")
    if not user_id:
        raise ApiError(400, "missing_user", "user_id is required.")
    data = admin_service.get_user(user_id, principal.get("role", "analyst"))
    return {"source": "users", "at": _now(), "user": data}


def get_subscription_status(principal, args: dict) -> dict:
    if _is_admin(principal):
        _require_admin(principal, "users.read")
        user_id = str(args.get("user_id") or "")
        if not user_id:
            raise ApiError(400, "missing_user", "user_id is required.")
    else:
        user_id = principal["id"]
    with db.db() as conn:
        sub = conn.execute("SELECT * FROM subscriptions WHERE user_id=?",
                           (user_id,)).fetchone()
    if not sub:
        raise ApiError(404, "not_found", "No subscription record.")
    return {"source": "subscriptions", "at": _now(),
            "subscription": dict(sub),
            "entitled": bool(sub["plan"] != "free" and sub["status"] in ("active", "trialing"))}


def get_expiring_subscriptions(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    try:
        days = max(0, min(int(args.get("days") or 7), 90))
    except (TypeError, ValueError):
        days = 7
    now = utc_now()
    cutoff = iso(now + timedelta(days=days))
    with db.db() as conn:
        rows = conn.execute(
            "SELECT s.*, u.username, u.status AS account_status FROM subscriptions s"
            " JOIN users u ON u.id=s.user_id WHERE s.current_period_end IS NOT NULL"
            " AND s.current_period_end>=? AND s.current_period_end<=?"
            " AND s.status IN ('active','trialing','past_due') ORDER BY s.current_period_end",
            (iso(now), cutoff)).fetchall()
    items = []
    for row in rows:
        expires = auth.parse_iso(row["current_period_end"])
        remaining = max(0, int((expires - now).total_seconds())) if expires else 0
        items.append({"user_id": row["user_id"], "username": row["username"],
                      "plan": row["plan"], "status": row["status"],
                      "expires_at": row["current_period_end"],
                      "remaining_seconds": remaining,
                      "remaining_days": round(remaining / 86400, 2)})
    return {"source": "subscriptions", "at": _now(), "window_days": days,
            "count": len(items), "subscriptions": items}


def get_subscription_summary(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    now = utc_now()
    with db.db() as conn:
        rows = conn.execute(
            "SELECT plan, status, COUNT(*) AS n FROM subscriptions GROUP BY plan, status"
        ).fetchall()
        expiring = conn.execute(
            "SELECT COUNT(*) AS n FROM subscriptions WHERE plan!='free'"
            " AND status IN ('active','trialing','past_due') AND current_period_end IS NOT NULL"
            " AND current_period_end>=? AND current_period_end<=?",
            (iso(now), iso(now + timedelta(days=7)))).fetchone()["n"]
    return {"source": "subscriptions", "at": _now(),
            "by_plan_status": [dict(r) for r in rows],
            "expiring_7_days": expiring,
            "entitled": sum(r["n"] for r in rows
                            if r["plan"] != "free" and r["status"] in ("active", "trialing"))}


def get_remaining_subscription(principal, args: dict) -> dict:
    data = get_subscription_status(principal, args)
    expires = auth.parse_iso(data["subscription"].get("current_period_end"))
    remaining = max(0, int((expires - utc_now()).total_seconds())) if expires else None
    data["remaining_seconds"] = remaining
    data["expired"] = bool(expires and expires < utc_now())
    return data


def get_payment_history(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    user_id = str(args.get("user_id") or "")
    with db.db() as conn:
        if user_id:
            rows = conn.execute("SELECT * FROM payments WHERE user_id=? ORDER BY created_at DESC LIMIT 50",
                                (user_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM payments ORDER BY created_at DESC LIMIT 50").fetchall()
    return {"source": "payments", "at": _now(), "payments": [dict(r) for r in rows],
            "note": "Payment rows are written by the verified provider webhook; empty means none recorded."}


def get_payment_verification_status(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    with db.db() as conn:
        counts = conn.execute("SELECT status, COUNT(*) AS n FROM payments GROUP BY status").fetchall()
    return {"source": "payments", "at": _now(),
            "by_status": {row["status"]: row["n"] for row in counts},
            "note": "Only provider-verified rows are authoritative."}


def get_security_alerts(principal, args: dict) -> dict:
    _require_admin(principal, "audit.read")
    status = str(args.get("status") or "open")
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM ai_alerts WHERE status=? ORDER BY risk DESC, created_at DESC LIMIT 50",
            (status,)).fetchall()
    return {"source": "ai_alerts", "at": _now(), "alerts": [dict(r) for r in rows]}


def get_failed_login_summary(principal, args: dict) -> dict:
    _require_admin(principal, "audit.read")
    since = iso(utc_now() - timedelta(hours=24))
    with db.db() as conn:
        rows = conn.execute(
            "SELECT ip, identifier, action, COUNT(*) AS n, MIN(created_at) AS first_at,"
            " MAX(created_at) AS last_at FROM auth_attempts WHERE created_at>=?"
            " GROUP BY ip, identifier, action ORDER BY n DESC LIMIT 30", (since,)).fetchall()
    return {"source": "auth_attempts", "at": _now(), "window_hours": 24,
            "groups": [dict(r) for r in rows]}


def get_user_session_summary(principal, args: dict) -> dict:
    _require_admin(principal, "users.read")
    user_id = str(args.get("user_id") or "")
    with db.db() as conn:
        rows = conn.execute(
            "SELECT id, platform, device_label, ip, created_at, last_seen_at, expires_at,"
            " revoked_at FROM sessions WHERE user_id=? ORDER BY last_seen_at DESC LIMIT 20",
            (user_id,)).fetchall()
    return {"source": "sessions", "at": _now(), "sessions": [dict(r) for r in rows]}


def get_application_health(principal, args: dict) -> dict:
    _require_admin(principal, "dashboard.read")
    with db.db() as conn:
        conn.execute("SELECT 1").fetchone()
        recent = conn.execute(
            "SELECT COUNT(*) AS n FROM ai_usage WHERE success=0 AND created_at>=?",
            (iso(utc_now() - timedelta(hours=24)),)).fetchone()["n"]
    return {"source": "health", "at": _now(), "database": "ok",
            "ai_failures_24h": recent,
            "ai_configured": config.ai_configured()}


def get_release_information(principal, args: dict) -> dict:
    _require_admin(principal, "releases.read")
    with db.db() as conn:
        rows = conn.execute("SELECT platform, channel, version_name, minimum_version,"
                            " update_policy, status, released_at FROM releases"
                            " ORDER BY created_at DESC LIMIT 20").fetchall()
    return {"source": "releases", "at": _now(), "releases": [dict(r) for r in rows]}


def get_content_update_status(principal, args: dict) -> dict:
    _require_admin(principal, "content.read")
    with db.db() as conn:
        rows = conn.execute("SELECT id, version, category, status, size, published_at"
                            " FROM content_packages ORDER BY created_at DESC LIMIT 20").fetchall()
    return {"source": "content_packages", "at": _now(), "packages": [dict(r) for r in rows]}


def get_feature_flag_status(principal, args: dict) -> dict:
    _require_admin(principal, "flags.read")
    return {"source": "feature_flags", "at": _now(), "features": appdata.all_flags()}


def get_audit_logs(principal, args: dict) -> dict:
    _require_admin(principal, "audit.read")
    try:
        limit = max(1, min(int(args.get("limit") or 20), 100))
    except (TypeError, ValueError):
        limit = 20
    return {"source": "audit_logs", "at": _now(),
            **admin_service.audit_logs(limit, 0, str(args.get("action") or ""))}


# ------------------------------------------------------------ registry
TOOLS: dict[str, dict] = {
    "search_knowledge": {"fn": search_knowledge, "modes": ("learning", "admin"), "description": "Search approved Fluentify knowledge."},
    "get_word_details": {"fn": get_word_details, "modes": ("learning",), "description": "Dictionary senses for a word or expression."},
    "get_cefr_descriptor": {"fn": get_cefr_descriptor, "modes": ("learning", "assessment"), "description": "CEFR can-do descriptor."},
    "get_assessment_rubric": {"fn": get_assessment_rubric, "modes": ("learning", "assessment"), "description": "Approved scoring rubric."},
    "get_learner_profile": {"fn": get_learner_profile, "modes": ("learning", "assessment"), "description": "Own account profile."},
    "get_learning_progress": {"fn": get_learning_progress, "modes": ("learning",), "description": "Synchronised learning records."},
    "get_assessment_history": {"fn": get_assessment_history, "modes": ("learning", "assessment"), "description": "Previous AI-assisted evaluations."},
    "get_admin_dashboard_summary": {"fn": get_admin_dashboard_summary, "modes": ("admin",), "description": "Live account and session counts."},
    "search_user_accounts": {"fn": search_user_accounts, "modes": ("admin",), "description": "Search accounts."},
    "get_user_account_summary": {"fn": get_user_account_summary, "modes": ("admin",), "description": "One account summary."},
    "get_subscription_status": {"fn": get_subscription_status, "modes": ("admin", "learning"), "description": "Authoritative subscription row."},
    "get_expiring_subscriptions": {"fn": get_expiring_subscriptions, "modes": ("admin",), "description": "Subscriptions ending in a window."},
    "get_subscription_summary": {"fn": get_subscription_summary, "modes": ("admin",), "description": "Subscription counts by plan and status."},
    "get_remaining_subscription": {"fn": get_remaining_subscription, "modes": ("admin", "learning"), "description": "Exact remaining time."},
    "get_payment_history": {"fn": get_payment_history, "modes": ("admin",), "description": "Recorded payment events."},
    "get_payment_verification_status": {"fn": get_payment_verification_status, "modes": ("admin",), "description": "Payment ledger status counts."},
    "get_security_alerts": {"fn": get_security_alerts, "modes": ("admin",), "description": "Deterministic security alerts."},
    "get_failed_login_summary": {"fn": get_failed_login_summary, "modes": ("admin",), "description": "Failed sign-in groups."},
    "get_user_session_summary": {"fn": get_user_session_summary, "modes": ("admin",), "description": "An account's sessions."},
    "get_application_health": {"fn": get_application_health, "modes": ("admin",), "description": "Database and AI health."},
    "get_release_information": {"fn": get_release_information, "modes": ("admin",), "description": "Published releases."},
    "get_content_update_status": {"fn": get_content_update_status, "modes": ("admin",), "description": "Content package status."},
    "get_feature_flag_status": {"fn": get_feature_flag_status, "modes": ("admin",), "description": "Feature flag state."},
    "get_audit_logs": {"fn": get_audit_logs, "modes": ("admin",), "description": "Recent audit events."},
}


def catalogue(mode: str) -> list[dict]:
    return [{"name": name, "description": spec["description"]}
            for name, spec in TOOLS.items() if mode in spec["modes"]]


def run(name: str, principal, args: dict, mode: str) -> dict:
    spec = TOOLS.get(name)
    if not spec:
        raise ApiError(403, "tool_denied", "That tool is not allowlisted.")
    if mode not in spec["modes"]:
        raise ApiError(403, "tool_denied", "That tool is not available in this mode.")
    if not isinstance(args, dict):
        raise ApiError(400, "bad_tool_args", "Tool arguments must be an object.")
    return spec["fn"](principal, args)
