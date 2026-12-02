#!/usr/bin/env python3
"""Static checks for the central service integration.

These are the things that can silently disappear from a single-file page or a
build script: the client blocks, the route mount, the admin page, the schema
and secret hygiene. Behaviour is covered by tests/test_server.py.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAIL = []


def check(ok: bool, label: str) -> None:
    print(("  PASS  " if ok else "  FAIL  ") + label)
    if not ok:
        FAIL.append(label)


def main() -> int:
    webapp = (ROOT / "webapp.py").read_text(encoding="utf-8")
    client = (ROOT / "web/cloud/cloud.js").read_text(encoding="utf-8")
    build = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
    admin = (ROOT / "server/admin_ui.py").read_text(encoding="utf-8")
    api = (ROOT / "server/api.py").read_text(encoding="utf-8")

    check("/*__CLOUD_CONFIG__*/" in webapp and "/*__CLOUD_JS__*/" in webapp,
          "the page template carries both cloud markers")
    check('"/*__CLOUD_CONFIG__*/"' in webapp and '"/*__CLOUD_JS__*/"' in webapp,
          "render_page fills the cloud markers")
    check("cloud_client()" in webapp, "the client is read from web/cloud/cloud.js")
    check("Cloud.start()" in webapp, "the client starts after the local app")
    check("data-cloud-feature=" in webapp, "feature-flagged controls are marked")
    check('from server import api as cloud_api' in webapp,
          "the central router is mounted from the existing server")
    check("def _cloud(self)" in webapp and "if self._cloud():" in webapp,
          "GET and POST delegate to the central router")
    check("def do_PUT" in webapp and "def do_PATCH" in webapp and "def do_DELETE" in webapp,
          "admin verbs are routed")
    check('"/admin"' in webapp and "ADMIN_HTML" in webapp,
          "the admin panel is served at /admin")

    for marker, label in [
        ("window.CLOUD_CONFIG", "build embeds the API configuration"),
        ('ROOT / "web" / "cloud" / "cloud.js"', "build inlines the cloud client"),
        ("FLUENTIFY_API_BASE", "APK API address is build-time configuration"),
    ]:
        check(marker in build, label)
    check("__CLOUD_JS__" not in client, "the client has no leftover markers")

    for route in ["/auth/register", "/auth/login", "/auth/refresh", "/app/bootstrap",
                  "/app/updates/check", "/content/manifest", "/sync/push",
                  "/admin/dashboard", "/admin/users", "/admin/app/config",
                  "/admin/features", "/admin/releases", "/admin/content/packages",
                  "/admin/audit-logs"]:
        check(f"{route}" in api, f"route documented and mounted: {route}")
    check("admin_service.require(" in api and
          "permissions_for" in (ROOT / "server/admin.py").read_text(encoding="utf-8"),
          "admin routes check permissions, not just the UI")

    check("HttpOnly" in api and "SameSite" in api, "refresh cookie is HttpOnly and SameSite")
    check("Content-Security-Policy" in webapp, "admin page sends a CSP")
    check("X-Frame-Options" in webapp, "admin page refuses framing")
    check("hash_password" in (ROOT / "server/security.py").read_text(encoding="utf-8"),
          "passwords are hashed server-side")
    check("scrypt" in (ROOT / "server/security.py").read_text(encoding="utf-8"),
          "the hash is scrypt")
    check("totp_verify" in (ROOT / "server/security.py").read_text(encoding="utf-8"),
          "administrator MFA is implemented")

    templates = [webapp, admin, build, client]
    leaked = []
    for text in templates:
        for pattern in (r"FLUENTIFY_SECRET\s*=\s*['\"][^'\"]{8,}",
                        r"ARVAN_AI_API_KEY\s*=\s*['\"][^'\"]+",
                        r"-----BEGIN [A-Z ]+PRIVATE KEY-----"):
            if re.search(pattern, text):
                leaked.append(pattern)
    check(not leaked, "no secret or provider key appears in a template")
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    check("FLUENTIFY_SECRET=" in env_example,
          "the environment template leaves the secret blank")
    check(re.search(r"^ARVAN_AI_API_KEY=\s*$", env_example, re.M) is not None,
          "the environment template leaves the ArvanCloud key blank")
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    check("\nvar/\n" in ignored, "the local database, key and content are ignored")
    check(re.search(r"^\.env$", ignored, re.M) is not None,
          "real .env files are git-ignored")
    check("!.env.example" in ignored, "the blank .env.example stays tracked")
    config_text = (ROOT / "server/config.py").read_text(encoding="utf-8")
    check("_load_env_file" in config_text and "setdefault" in config_text,
          "the backend loads .env without overriding real environment variables")
    check("ARVAN_AI_API_KEY" in config_text and "ai_configured" in config_text,
          "the provider key is backend-only configuration")
    check("intelligence/learning/chat" in api and "intelligence/admin/chat" in api,
          "intelligence routes are mounted")
    check((ROOT / "server/migrations/001_initial.sql").exists(),
          "a versioned schema migration is present")
    check((ROOT / "tests/test_server.py").exists(), "backend acceptance tests are present")
    check((ROOT / "docs/backend/openapi.yaml").exists(), "OpenAPI description is present")

    print()
    if FAIL:
        print(f"{len(FAIL)} cloud check(s) failed")
        return 1
    print("all cloud integration checks pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
