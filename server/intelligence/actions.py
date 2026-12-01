"""Two-step administrative actions proposed by the copilot.

prepare -> preview -> explicit human confirmation token -> execute -> verify ->
audit. The model never receives the token and cannot execute anything. The
backend rechecks the permission and the stored payload at execution time.
"""

from __future__ import annotations

import json
import secrets
from datetime import timedelta

from .. import admin as admin_service
from .. import appdata, db
from ..auth import ApiError, iso, parse_iso, utc_now

TTL_SECONDS = 600
ACTIONS = {
    "account_suspension": {"permission": "users.manage", "label": "Suspend account"},
    "session_revocation": {"permission": "users.sessions", "label": "Revoke sessions"},
    "subscription_change": {"permission": "users.subscription", "label": "Change subscription"},
    "feature_flag_change": {"permission": "flags.write", "label": "Change feature flag"},
    "configuration_update": {"permission": "config.write", "label": "Publish configuration"},
    "maintenance_operation": {"permission": "config.write", "label": "Maintenance mode"},
}


def _validate(action: str, payload: dict) -> tuple[dict, str]:
    if action == "account_suspension":
        user_id = str(payload.get("user_id") or "")
        status = str(payload.get("status") or "suspended")
        if not user_id or status not in ("suspended", "active"):
            raise ApiError(400, "invalid_action", "user_id and status (suspended/active) are required.")
        with db.db() as conn:
            row = conn.execute("SELECT id, username, status FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        return {"user_id": user_id, "status": status}, (
            f"Set account @{row['username']} ({user_id}) from {row['status']} to {status}.")
    if action == "session_revocation":
        user_id = str(payload.get("user_id") or "")
        if not user_id:
            raise ApiError(400, "invalid_action", "user_id is required.")
        return {"user_id": user_id}, f"Revoke every active session for {user_id}."
    if action == "subscription_change":
        user_id = str(payload.get("user_id") or "")
        sub = payload.get("subscription")
        if not user_id or not isinstance(sub, dict):
            raise ApiError(400, "invalid_action", "user_id and subscription are required.")
        plan = str(sub.get("plan") or "")[:40]
        status = str(sub.get("status") or "")
        if not plan or status not in ("active", "trialing", "past_due", "canceled", "none"):
            raise ApiError(400, "invalid_action", "A valid plan and status are required.")
        clean = {"plan": plan, "status": status,
                 "current_period_end": sub.get("current_period_end")}
        return {"user_id": user_id, "subscription": clean}, (
            f"Set {user_id} subscription to {plan}/{status}"
            + (f" until {clean['current_period_end']}" if clean["current_period_end"] else "") + ".")
    if action == "feature_flag_change":
        key = str(payload.get("key") or "")[:60]
        change = payload.get("change")
        if not key or not isinstance(change, dict):
            raise ApiError(400, "invalid_action", "key and change are required.")
        return {"key": key, "change": change}, f"Update feature flag '{key}' with {json.dumps(change)}."
    if action == "configuration_update":
        document = payload.get("document")
        if not isinstance(document, dict):
            raise ApiError(400, "invalid_action", "document must be an object.")
        return {"document": document, "notes": str(payload.get("notes") or "")[:300]}, (
            "Publish a new validated configuration version.")
    if action == "maintenance_operation":
        enabled = bool(payload.get("enabled"))
        message_en = str(payload.get("message_en") or "")[:300]
        message_fa = str(payload.get("message_fa") or "")[:300]
        return {"enabled": enabled, "message_en": message_en,
                "message_fa": message_fa}, (
            f"{'Enable' if enabled else 'Disable'} maintenance mode.")
    raise ApiError(400, "unknown_action", "That action is not allowlisted.")


def prepare(principal: dict, payload: dict, ip: str = "") -> dict:
    action = str(payload.get("action") or "")
    spec = ACTIONS.get(action)
    if not spec:
        raise ApiError(400, "unknown_action", "That action is not allowlisted.")
    admin_service.require(principal, spec["permission"])
    clean, preview = _validate(action, payload.get("payload") or {})
    raw = secrets.token_urlsafe(32)
    action_id = secrets.token_hex(12)
    now = utc_now()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_actions(id, admin_id, action, payload, preview, token_hash,"
            " status, created_at, expires_at) VALUES (?,?,?,?,?,?, 'prepared', ?,?)",
            (action_id, principal["id"], action, json.dumps(clean, ensure_ascii=False),
             preview, __import__("hashlib").sha256(raw.encode()).hexdigest(),
             iso(now), iso(now + timedelta(seconds=TTL_SECONDS))))
        db.audit(conn, principal["id"], principal["email"], "ai.action_prepare", action_id,
                 {"action": action}, ip)
    return {"id": action_id, "action": action, "label": spec["label"],
            "preview": preview, "confirmation_token": raw,
            "expires_at": iso(now + timedelta(seconds=TTL_SECONDS)),
            "note": "Nothing has happened yet. Send the token back with confirm."}


def execute(principal: dict, action_id: str, token: str, ip: str = "") -> dict:
    import hashlib
    with db.db() as conn:
        row = conn.execute("SELECT * FROM ai_actions WHERE id=?", (action_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such prepared action.")
        if row["admin_id"] != principal["id"]:
            raise ApiError(403, "action_denied", "This action was prepared by another administrator.")
        if row["status"] != "prepared":
            raise ApiError(409, "action_used", "This action is no longer pending.")
        expires = parse_iso(row["expires_at"])
        if not expires or expires < utc_now():
            conn.execute("UPDATE ai_actions SET status='expired' WHERE id=?", (action_id,))
            raise ApiError(410, "action_expired", "The confirmation window expired; prepare it again.")
        if not secrets.compare_digest(row["token_hash"],
                                      hashlib.sha256(str(token or "").encode()).hexdigest()):
            raise ApiError(403, "bad_confirmation", "The confirmation token is not valid.")
    action = row["action"]
    spec = ACTIONS.get(action)
    if not spec:
        raise ApiError(400, "unknown_action", "That action is no longer supported.")
    # Recheck permission now, not only when it was prepared.
    admin_service.require(principal, spec["permission"])
    payload = json.loads(row["payload"])
    try:
        if action == "account_suspension":
            result = {"user": admin_service.set_user_status(
                principal, payload["user_id"], payload["status"], ip)}
        elif action == "session_revocation":
            admin_service.revoke_sessions(principal, payload["user_id"], ip)
            result = {"revoked": True}
        elif action == "subscription_change":
            result = admin_service.set_subscription(
                principal, payload["user_id"], payload["subscription"], ip)
        elif action == "feature_flag_change":
            result = {"feature": appdata.update_flag(
                principal, payload["key"], payload["change"], ip)}
        elif action == "configuration_update":
            result = appdata.publish_config(principal, payload["document"],
                                            payload.get("notes") or "Prepared by Admin Copilot", ip)
        elif action == "maintenance_operation":
            with db.db() as conn:
                _, document = appdata.active_config(conn)
            updated = json.loads(json.dumps(document))
            updated["maintenance"].update({
                "enabled": payload["enabled"],
                "message_en": payload["message_en"],
                "message_fa": payload["message_fa"]})
            result = appdata.publish_config(
                principal, updated,
                ("Enable" if payload["enabled"] else "Disable") + " maintenance (copilot)", ip)
        else:  # pragma: no cover - ACTIONS is closed
            raise ApiError(400, "unknown_action", "That action is not allowlisted.")
    except Exception:
        with db.db() as conn:
            conn.execute("UPDATE ai_actions SET status='failed' WHERE id=?", (action_id,))
        raise
    with db.db() as conn:
        conn.execute("UPDATE ai_actions SET status='executed', executed_at=?, result=? WHERE id=?",
                     (iso(), json.dumps(result, ensure_ascii=False), action_id))
        db.audit(conn, principal["id"], principal["email"], "ai.action_execute", action_id,
                 {"action": action, "result": result}, ip)
    return {"id": action_id, "action": action, "status": "executed", "result": result}


def list_actions(principal: dict, limit: int = 30) -> list[dict]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT id, action, preview, status, created_at, expires_at, executed_at, result"
            " FROM ai_actions WHERE admin_id=? ORDER BY created_at DESC LIMIT ?",
            (principal["id"], max(1, min(limit, 100)))).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["result"] = json.loads(item["result"] or "{}")
        except ValueError:
            pass
        out.append(item)
    return out
