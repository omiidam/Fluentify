#!/usr/bin/env python3
"""Operator commands for the Fluentify service.

    python3 -m server.cli init
    python3 -m server.cli create-admin --email you@example.com --role superadmin
    python3 -m server.cli mfa --email you@example.com
    python3 -m server.cli status

Passwords are read from FLUENTIFY_ADMIN_PASSWORD or prompted for, never from
the command line (a password in argv is a password in the shell history).
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys

from . import admin, config, db, security


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="server.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    create = sub.add_parser("create-admin")
    create.add_argument("--email", required=True)
    create.add_argument("--name", default="Administrator")
    create.add_argument("--role", default="superadmin", choices=sorted(admin.ROLE_PERMISSIONS))
    mfa = sub.add_parser("mfa")
    mfa.add_argument("--email", required=True)
    reset = sub.add_parser("reset-admin-password")
    reset.add_argument("--email", required=True)
    grant = sub.add_parser("grant-access")
    grant.add_argument("--user-id", default="")
    grant.add_argument("--username", default="")
    grant.add_argument("--revoke", action="store_true")
    sub.add_parser("status")
    sub.add_parser("ai-index")
    sub.add_parser("ai-check")
    args = parser.parse_args(argv)

    db.migrate()
    if args.command == "init":
        print(f"database ready at {config.DB_PATH}")
        return 0
    if args.command == "create-admin":
        password = __import__("os").environ.get("FLUENTIFY_ADMIN_PASSWORD") or getpass.getpass(
            "Administrator password: ")
        result = admin.create_admin(args.email, password, args.name, args.role)
        print(json.dumps(result, indent=2))
        if not result["mfa_enabled"]:
            print("MFA is not enrolled yet: run `python3 -m server.cli mfa --email "
                  + args.email + "` before production.")
        return 0
    if args.command == "mfa":
        with db.db() as conn:
            row = conn.execute("SELECT * FROM admins WHERE lower(email)=?",
                               (args.email.lower(),)).fetchone()
            if not row:
                print("no such administrator", file=sys.stderr)
                return 1
            secret = security.new_totp_secret()
            from .auth import iso
            conn.execute("UPDATE admins SET totp_secret=?, updated_at=? WHERE id=?",
                         (secret, iso(), row["id"]))
            db.audit(conn, row["id"], row["email"], "admin.mfa_enrol", row["id"])
        print("secret:", secret)
        print("uri: otpauth://totp/Fluentify:" + row["email"] + "?secret=" + secret +
              "&issuer=Fluentify&period=30&digits=6")
        return 0
    if args.command == "reset-admin-password":
        password = __import__("os").environ.get("FLUENTIFY_ADMIN_PASSWORD") or getpass.getpass(
            "New password: ")
        if len(password) < 12:
            print("administrator passwords need at least 12 characters", file=sys.stderr)
            return 1
        with db.db() as conn:
            row = conn.execute("SELECT * FROM admins WHERE lower(email)=?",
                               (args.email.lower(),)).fetchone()
            if not row:
                print("no such administrator", file=sys.stderr)
                return 1
            from .auth import iso
            conn.execute("UPDATE admins SET password_hash=?, updated_at=? WHERE id=?",
                         (security.hash_password(password), iso(), row["id"]))
            conn.execute("UPDATE sessions SET revoked_at=? WHERE admin_id=? AND revoked_at IS NULL",
                         (iso(), row["id"]))
        print("password updated; administrator sessions revoked")
        return 0
    if args.command == "ai-index":
        from .intelligence import knowledge
        print(json.dumps(knowledge.build_index(force=True), indent=2))
        print(json.dumps(knowledge.stats(), indent=2))
        return 0
    if args.command == "ai-check":
        from .intelligence import provider
        health = provider.health()
        print(json.dumps(health, indent=2))
        if not provider.provider.configured:
            print("ARVAN_AI_API_KEY / ARVAN_AI_ENDPOINT are not configured", file=sys.stderr)
            return 1
        try:
            completion = provider.provider.complete(
                [{"role": "user", "content": "Reply with the single word: ready"}],
                max_tokens=64, temperature=0.0)
        except provider.LlmError as exc:
            # The adapter already redacts the key; only the code and hint print.
            print(f"provider check failed: {exc.code} (HTTP {exc.status})", file=sys.stderr)
            return 1
        print(json.dumps({"ok": True, "model": completion.model,
                          "latency_ms": completion.latency_ms,
                          "input_tokens": completion.input_tokens,
                          "output_tokens": completion.output_tokens}, indent=2))
        return 0
    if args.command == "grant-access":
        from .auth import iso
        from . import entitlement
        with db.db() as conn:
            if args.user_id:
                row = conn.execute("SELECT * FROM users WHERE id=?", (args.user_id,)).fetchone()
            else:
                row = conn.execute("SELECT * FROM users WHERE lower(username)=?",
                                   ((args.username or "").strip().lower(),)).fetchone()
            if not row:
                print("no such account", file=sys.stderr)
                return 1
            uid = row["id"]
            if args.revoke:
                conn.execute("DELETE FROM user_access_grants "
                             "WHERE user_id=? AND grant='developer'", (uid,))
                db.audit(conn, "cli", "cli", "user.developer_access", uid,
                         {"enabled": False})
                print(json.dumps({"user_id": uid, "username": row["username"],
                                  "developer": False}, indent=2))
                return 0
            conn.execute(
                "INSERT INTO user_access_grants(user_id, grant, granted_by, granted_at) "
                "VALUES (?, 'developer', 'cli', ?) ON CONFLICT(user_id, grant) DO UPDATE "
                "SET granted_by='cli', granted_at=excluded.granted_at", (uid, iso()))
            db.audit(conn, "cli", "cli", "user.developer_access", uid,
                     {"enabled": True})
            username = row["username"]
        print(json.dumps({"user_id": uid, "username": username,
                          "developer": True,
                          "entitlement": entitlement.snapshot(
                              {"id": uid, "username": username})}, indent=2))
        return 0
    if args.command == "status":
        with db.db() as conn:
            users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
            admins = conn.execute("SELECT COUNT(*) AS n FROM admins").fetchone()["n"]
            version = db.get_setting("active_config_version", "1")
        print(json.dumps({"database": str(config.DB_PATH), "environment": config.environment(),
                          "users": users, "admins": admins, "config_version": version}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
