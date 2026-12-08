"""Password hashing, signed access tokens, refresh-token hashing and TOTP.

Passwords are Argon2id when the `argon2-cffi` package is installed (the
preferred scheme: memory_cost 19 MiB, time_cost 2, parallelism 1 - the OWASP
baseline) and stdlib scrypt (N=2^16, r=8, p=1, 64 MiB per hash) otherwise.
Every stored hash carries its own scheme and parameters, so a hash made under
an older policy still verifies and is upgraded on the next successful sign-in.
Each password gets a fresh 16-byte salt; the same password for two accounts
therefore produces two different hashes.

Access tokens are short-lived HMAC-SHA256 signed statements; refresh and
one-time tokens are random, and only their SHA-256 reaches the database, so a
database leak cannot be replayed as a session. SHA-256 is correct for those
random values and is never used to store a password.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
import uuid
from typing import Any

from . import config

# --------------------------------------------------------------- schemes
# Argon2id is preferred. It is an optional dependency because the deployment
# image may be stdlib-only; when it is absent the scrypt parameters below are
# the strongest this interpreter will commit to (benchmarked at roughly 185 ms
# and 64 MiB per hash on the project's own machine, which keeps a burst of
# sign-ins from becoming a memory denial of service).
try:  # pragma: no cover - depends on the installed image
    from argon2 import PasswordHasher, Type
    from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

    _ARGON2: PasswordHasher | None = PasswordHasher(
        time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16,
        type=Type.ID)
    _ARGON2_ERRORS: tuple[type[BaseException], ...] = (
        InvalidHashError, VerificationError, VerifyMismatchError, ValueError, TypeError)
except Exception:  # noqa: BLE001 - any import failure means "use scrypt"
    _ARGON2 = None
    _ARGON2_ERRORS = (ValueError, TypeError)

ARGON2 = _ARGON2 is not None

# scrypt fallback and legacy parameters. N/R/P are what new hashes use; the
# bounds below are what a stored hash is allowed to ask for at verify time, so
# a crafted row cannot make the server allocate half a gigabyte.
N, R, P = 2 ** 16, 8, 1
_MIN_N, _MAX_N = 2 ** 12, 2 ** 17
MAX_PASSWORD = 128
MAXMEM = 128 * 1024 * 1024


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32,
                          maxmem=max(MAXMEM, 256 * n * r))


def hash_password(password: str) -> str:
    if len(password) > MAX_PASSWORD:
        raise ValueError("password too long")
    if _ARGON2 is not None:
        return _ARGON2.hash(password)
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, N, R, P)
    return f"scrypt${N}${R}${P}${_b64e(salt)}${_b64e(digest)}"


def verify_password(password: str, stored: str) -> bool:
    stored = str(stored or "")
    if len(password) > MAX_PASSWORD:
        return False
    if stored.startswith("$argon2"):
        if _ARGON2 is None:
            return False
        try:
            return bool(_ARGON2.verify(stored, password))
        except _ARGON2_ERRORS:
            return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        n, r, p = int(n), int(r), int(p)
        if not (_MIN_N <= n <= _MAX_N) or not (1 <= r <= 32) or not (1 <= p <= 16):
            return False
        got = _scrypt(password, _b64d(salt), n, r, p)
        return hmac.compare_digest(got, _b64d(digest))
    except (ValueError, TypeError):
        return False


def needs_rehash(stored: str) -> bool:
    """True when a hash the server can still verify is weaker than policy.

    Used after a successful sign-in: the only moment the plain password is in
    hand, and therefore the only safe moment to upgrade the stored hash.
    """
    stored = str(stored or "")
    if _ARGON2 is not None:
        if not stored.startswith("$argon2id$"):
            return True
        try:
            return bool(_ARGON2.check_needs_rehash(stored))
        except _ARGON2_ERRORS:
            return True
    if not stored.startswith("scrypt$"):
        return True
    try:
        _, n, r, p, _, _ = stored.split("$", 5)
        return (int(n), int(r), int(p)) != (N, R, P)
    except (ValueError, TypeError):
        return True


def new_id(prefix: str = "") -> str:
    value = str(uuid.uuid4())
    return f"{prefix}_{value}" if prefix else value


def access_token(*, subject: str, session_id: str, kind: str,
                 ttl: int | None = None) -> tuple[str, int]:
    now = int(time.time())
    ttl = config.ACCESS_TTL if ttl is None else ttl
    payload = {
        "sub": subject,
        "sid": session_id,
        "typ": kind,
        "iat": now,
        "exp": now + ttl,
        "jti": secrets.token_hex(8),
    }
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _b64e(hmac.new(config.SECRET, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}", ttl


def read_token(token: str, expected: str | None = None) -> dict[str, Any] | None:
    try:
        body, sig = token.split(".", 1)
        want = hmac.new(config.SECRET, body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64d(sig), want):
            return None
        payload = json.loads(_b64d(body))
        if not isinstance(payload, dict) or int(payload.get("exp", 0)) < time.time():
            return None
        if expected and payload.get("typ") != expected:
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    return raw, hashlib.sha256(raw.encode("utf-8")).hexdigest()


def hash_refresh(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- TOTP
def totp_now(secret: str, at: int | None = None, step: int = 30, digits: int = 6) -> str:
    key = _b64d(secret.replace(" ", ""))
    counter = int((at if at is not None else time.time()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def totp_verify(secret: str, code: str, window: int = 1) -> bool:
    code = "".join(c for c in str(code or "") if c.isdigit())
    if len(code) != 6:
        return False
    now = int(time.time())
    for drift in range(-window, window + 1):
        if hmac.compare_digest(totp_now(secret, now + drift * 30), code):
            return True
    return False


def new_totp_secret() -> str:
    return _b64e(secrets.token_bytes(20))


def new_recovery_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(16))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))
