"""Environment-driven settings and the secret the tokens are signed with.

Secrets never live in the repository. In development the signing key is
generated once into var/secret.key (git-ignored); production must supply
FLUENTIFY_SECRET or mount the same file. Nothing here is ever inlined into the
page or the APK.

The optional .env file at the project root is read with the standard library
only. Real environment variables always win, so systemd/Docker configuration
is never overridden by a checked-out file. .env is git-ignored; only
.env.example (with blank values) is committed.
"""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """Read KEY=VALUE lines without a dependency and without logging values."""
    try:
        if not path.is_file():
            return
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            key, sep, value = line.partition("=")
            key = key.strip()
            if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            # An explicitly exported variable is authoritative.
            os.environ.setdefault(key, value)
    except OSError:
        return


if os.environ.get("FLUENTIFY_NO_DOTENV") != "1":
    _load_env_file(Path(os.environ.get("FLUENTIFY_ENV_FILE", ROOT / ".env")))

VAR = Path(os.environ.get("FLUENTIFY_VAR", ROOT / "var"))
DB_PATH = Path(os.environ.get("FLUENTIFY_DB", VAR / "fluentify.sqlite3"))

def db_path() -> Path:
    """The database file this process is using right now.

    Read on every connection rather than cached at import, so a test suite or a
    worker can point the process at its own file without reloading the module.
    Production never changes FLUENTIFY_DB, so the value is unchanged there.
    """
    return Path(os.environ.get("FLUENTIFY_DB", DB_PATH))
SECRET_FILE = Path(os.environ.get("FLUENTIFY_SECRET_FILE", VAR / "secret.key"))
CONTENT_DIR = Path(os.environ.get("FLUENTIFY_CONTENT_DIR", VAR / "content"))


def environment() -> str:
    return os.environ.get("FLUENTIFY_ENV", "development").strip().lower()


def is_production() -> bool:
    return environment() == "production"


def _secret() -> bytes:
    configured = os.environ.get("FLUENTIFY_SECRET", "").strip()
    if configured:
        if len(configured) < 32:
            raise RuntimeError("FLUENTIFY_SECRET must be at least 32 characters")
        return configured.encode("utf-8")
    if SECRET_FILE.exists():
        raw = SECRET_FILE.read_text(encoding="utf-8").strip()
        if len(raw) >= 32:
            return raw.encode("utf-8")
    if is_production():
        raise RuntimeError("FLUENTIFY_SECRET is required in production")
    VAR.mkdir(parents=True, exist_ok=True)
    raw = secrets.token_urlsafe(48)
    SECRET_FILE.write_text(raw + "\n", encoding="utf-8")
    try:
        SECRET_FILE.chmod(0o600)
    except OSError:
        pass
    return raw.encode("utf-8")


SECRET = _secret()

ACCESS_TTL = int(os.environ.get("FLUENTIFY_ACCESS_TTL", "900"))          # 15 min
REFRESH_TTL = int(os.environ.get("FLUENTIFY_REFRESH_TTL", "2592000"))    # 30 days
ADMIN_ACCESS_TTL = int(os.environ.get("FLUENTIFY_ADMIN_ACCESS_TTL", "28800"))
ADMIN_REFRESH_TTL = int(os.environ.get("FLUENTIFY_ADMIN_REFRESH_TTL", "43200"))
OFFLINE_GRACE_DAYS = int(os.environ.get("FLUENTIFY_OFFLINE_GRACE_DAYS", "14"))
RESET_TTL = int(os.environ.get("FLUENTIFY_RESET_TTL", "1800"))
VERIFY_TTL = int(os.environ.get("FLUENTIFY_VERIFY_TTL", "86400"))

COOKIE_SECURE = os.environ.get(
    "FLUENTIFY_COOKIE_SECURE", "1" if is_production() else "0") == "1"
COOKIE_SAMESITE = os.environ.get("FLUENTIFY_COOKIE_SAMESITE", "Strict")
ADMIN_COOKIE = "fluentify_admin"
USER_COOKIE = "fluentify_session"


def allowed_origins() -> list[str]:
    raw = os.environ.get("FLUENTIFY_ALLOWED_ORIGINS", "").strip()
    # The WebView serves the app from its own HTTPS asset origin, so an online
    # APK calls the API cross-origin. That origin is exact and fixed, not a
    # wildcard; a deployment can replace the whole list in the environment.
    defaults = ["http://127.0.0.1:8765", "http://localhost:8765",
                "https://appassets.androidplatform.net"]
    if not raw:
        return defaults
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


ADMIN_MFA_REQUIRED = os.environ.get(
    "FLUENTIFY_ADMIN_MFA_REQUIRED", "1" if is_production() else "0") == "1"


# ---------------------------------------------------------------- AI layer
# ArvanCloud AIaaS contract (verified 2026-12-01 in docs.arvancloud.ir):
# the endpoint is an AIaaS endpoint base, chat lives at <endpoint>/chat/completions,
# authentication is `Authorization: apikey <machine-user key>`, and the body is
# OpenAI-shaped (model + messages). The key is backend-only.
AI_ENABLED = os.environ.get("FLUENTIFY_AI_ENABLED", "1") == "1"
ARVAN_AI_API_KEY = os.environ.get("ARVAN_AI_API_KEY", "").strip()
# Live-verified gateway base for a DeepSeek-V4-Flash key (2026-12-02).
# A direct AIaaS endpoint can still be supplied explicitly; the adapter adds
# /chat/completions once in either case.
ARVAN_AI_ENDPOINT = os.environ.get(
    "ARVAN_AI_ENDPOINT", "https://api.arvancloudai.ir/v1").strip().rstrip("/")
ARVAN_AI_MODEL = os.environ.get("ARVAN_AI_MODEL", "DeepSeek-V4-Flash").strip()
# بازارچه payment (Zibal). The merchant id stays on the server.
# PAYMENT_CALLBACK_BASE is the public base the gateway calls back to.
# Both unset means payment sessions stay closed; orders grant nothing.
PAYMENT_MERCHANT = os.environ.get("FLUENTIFY_PAYMENT_MERCHANT", "").strip()
PAYMENT_CALLBACK_BASE = os.environ.get("FLUENTIFY_PAYMENT_CALLBACK_BASE", "").strip().rstrip("/")
AI_TIMEOUT = int(os.environ.get("FLUENTIFY_AI_TIMEOUT", "45"))
AI_DAILY_TOKENS = int(os.environ.get("FLUENTIFY_AI_DAILY_TOKENS", "200000"))
AI_CONTEXT_CHARS = int(os.environ.get("FLUENTIFY_AI_CONTEXT_CHARS", "6000"))
AI_MAX_QUESTION = int(os.environ.get("FLUENTIFY_AI_MAX_QUESTION", "2000"))
# The ArvanCloud examples document chat completions, not native tool calling
# or response_format. Both stay off until a controlled call proves support.
AI_NATIVE_TOOLS = os.environ.get("FLUENTIFY_AI_NATIVE_TOOLS", "0") == "1"
AI_JSON_MODE = os.environ.get("FLUENTIFY_AI_JSON_MODE", "0") == "1"
# DeepSeek-V4-Flash answers with a chain of thought before its content, and
# AIaaS counts that in completion_tokens: a 120-token answer was 120 tokens of
# reasoning and an empty message. `thinking: {type: disabled}` was verified with
# a controlled call on 2026-12-04 (same prompt, 61 completion tokens, valid
# JSON, ~5s); it is sent only for callers that ask for it.
AI_NO_THINKING = os.environ.get("FLUENTIFY_AI_NO_THINKING", "1") == "1"


def ai_configured() -> bool:
    return bool(AI_ENABLED and ARVAN_AI_API_KEY and ARVAN_AI_ENDPOINT)


def ai_chat_url() -> str:
    if ARVAN_AI_ENDPOINT.endswith("/chat/completions"):
        return ARVAN_AI_ENDPOINT
    return ARVAN_AI_ENDPOINT + "/chat/completions"


def bootstrap_admin() -> tuple[str, str] | None:
    """Optional first-run administrator from the environment.

    Used by the CLI or a container start; an existing account is never
    modified by it.
    """
    email = os.environ.get("FLUENTIFY_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("FLUENTIFY_ADMIN_PASSWORD", "")
    if email and password:
        return email, password
    return None
