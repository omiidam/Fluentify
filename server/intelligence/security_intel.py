"""Deterministic security detection. Python decides what is suspicious; the
model may only explain evidence that this module produced."""

from __future__ import annotations

from datetime import timedelta

from .. import db, security
from ..auth import iso, utc_now


def _alert(*, dedupe: str, category: str, severity: str, risk: int,
           account_id: str | None, evidence: dict) -> bool:
    now = iso()
    with db.db() as conn:
        exists = conn.execute("SELECT id FROM ai_alerts WHERE dedupe=?", (dedupe,)).fetchone()
        if exists:
            return False
        conn.execute(
            "INSERT INTO ai_alerts(id, dedupe, account_id, category, severity, risk,"
            " evidence, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?, 'open', ?,?)",
            (security.new_id("al"), dedupe, account_id, category, severity, risk,
             __import__("json").dumps(evidence, ensure_ascii=False), now, now))
        db.audit(conn, None, "system", "ai.alert", account_id or "",
                 {"category": category, "severity": severity, "risk": risk})
    return True


def detect() -> dict:
    now = utc_now()
    hour = now.strftime("%Y-%m-%dT%H")
    created = 0

    # 1. Repeated failed sign-ins: brute force / credential stuffing.
    with db.db() as conn:
        groups = conn.execute(
            "SELECT ip, identifier, action, COUNT(*) AS n FROM auth_attempts"
            " WHERE created_at>=? GROUP BY ip, identifier, action HAVING n>=5",
            (iso(now - timedelta(minutes=15)),)).fetchall()
        for row in groups:
            is_admin = row["action"].startswith("admin")
            created += _alert(
                dedupe=f"failed:{row['action']}:{row['ip']}:{row['identifier']}:{hour}",
                category="repeated_failed_login",
                severity="high" if is_admin else "medium",
                risk=85 if is_admin else 60,
                account_id=None,
                evidence={"ip": row["ip"], "identifier": row["identifier"],
                          "action": row["action"], "attempts_15m": row["n"],
                          "window": "15 minutes"})

        # 2. One identifier attempted from several addresses.
        spread = conn.execute(
            "SELECT identifier, COUNT(DISTINCT ip) AS ips, COUNT(*) AS n,"
            " GROUP_CONCAT(DISTINCT ip) AS ip_list FROM auth_attempts"
            " WHERE created_at>=? GROUP BY identifier HAVING ips>=3",
            (iso(now - timedelta(hours=1)),)).fetchall()
        for row in spread:
            created += _alert(
                dedupe=f"spread:{row['identifier']}:{hour}", category="credential_spray",
                severity="high", risk=80, account_id=None,
                evidence={"identifier": row["identifier"], "distinct_ips": row["ips"],
                          "attempts": row["n"], "ips": row["ip_list"][:300]})

        # 3. Many identifiers from one address (enumeration).
        enum = conn.execute(
            "SELECT ip, COUNT(DISTINCT identifier) AS identifiers, COUNT(*) AS n"
            " FROM auth_attempts WHERE created_at>=? GROUP BY ip HAVING identifiers>=10",
            (iso(now - timedelta(hours=1)),)).fetchall()
        for row in enum:
            created += _alert(
                dedupe=f"enum:{row['ip']}:{hour}", category="account_enumeration",
                severity="medium", risk=65, account_id=None,
                evidence={"ip": row["ip"], "distinct_identifiers": row["identifiers"],
                          "attempts": row["n"]})

        # 4. Session burst for one account.
        bursts = conn.execute(
            "SELECT user_id, COUNT(*) AS n FROM sessions WHERE user_id IS NOT NULL"
            " AND created_at>=? GROUP BY user_id HAVING n>=8",
            (iso(now - timedelta(hours=24)),)).fetchall()
        for row in bursts:
            created += _alert(
                dedupe=f"sessions:{row['user_id']}:{hour}", category="session_burst",
                severity="low", risk=35, account_id=row["user_id"],
                evidence={"active_sessions_24h": row["n"]})

        # 5. Payment failures and stale unverified payments.
        failures = conn.execute(
            "SELECT user_id, COUNT(*) AS n FROM payments WHERE status='failed'"
            " AND created_at>=? AND user_id IS NOT NULL GROUP BY user_id HAVING n>=3",
            (iso(now - timedelta(hours=24)),)).fetchall()
        for row in failures:
            created += _alert(
                dedupe=f"payment_fail:{row['user_id']}:{hour}",
                category="repeated_payment_failure", severity="medium", risk=55,
                account_id=row["user_id"], evidence={"failed_24h": row["n"]})
        stale = conn.execute(
            "SELECT COUNT(*) AS n FROM payments WHERE status='pending' AND created_at<?",
            (iso(now - timedelta(hours=24)),)).fetchone()["n"]
        if stale >= 3:
            created += _alert(dedupe=f"payment_stale:{hour}", category="unverified_payments",
                              severity="medium", risk=50, account_id=None,
                              evidence={"pending_over_24h": stale})

        # 6. Entitlement mismatch: paid plan but expired.
        mismatches = conn.execute(
            "SELECT COUNT(*) AS n FROM subscriptions WHERE plan!='free'"
            " AND status IN ('active','trialing') AND current_period_end IS NOT NULL"
            " AND current_period_end<?", (iso(now),)).fetchone()["n"]
        if mismatches:
            created += _alert(dedupe=f"entitlement_expired:{hour}",
                              category="entitlement_mismatch", severity="medium", risk=60,
                              account_id=None,
                              evidence={"paid_but_expired": mismatches})
    return {"generated_at": iso(), "new_alerts": created}


def list_alerts(status: str = "open", limit: int = 50) -> list[dict]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM ai_alerts WHERE status=? ORDER BY risk DESC, created_at DESC LIMIT ?",
            (status[:20], max(1, min(limit, 100)))).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["evidence"] = __import__("json").loads(item["evidence"])
        except ValueError:
            pass
        out.append(item)
    return out


def set_status(alert_id: str, status: str, principal: dict) -> dict:
    from .. import admin as admin_service
    from ..auth import ApiError
    admin_service.require(principal, "audit.read")
    if status not in ("open", "investigating", "resolved", "dismissed"):
        raise ApiError(400, "invalid_status", "Unknown alert status.")
    with db.db() as conn:
        row = conn.execute("SELECT * FROM ai_alerts WHERE id=?", (alert_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such alert.")
        conn.execute("UPDATE ai_alerts SET status=?, updated_at=? WHERE id=?",
                     (status, iso(), alert_id))
        db.audit(conn, principal["id"], principal["email"], "ai.alert_status", alert_id,
                 {"before": row["status"], "after": status})
    return {"id": alert_id, "status": status}
