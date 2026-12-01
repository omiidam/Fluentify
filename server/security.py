"""Password hashing, signed access tokens, refresh-token hashing and TOTP.

Passwords use stdlib scrypt (N=2^14, r=8, p=1) with a per-user salt. Access
tokens are short-lived HMAC-SHA256 signed statements; refresh tokens are
random and only their SHA-256 reaches the database, so a database leak cannot
be replayed as a session.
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

N, R, P = 2 ** 14, 8, 1
MAX_PASSWORD = 128


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    if len(password) > MAX_PASSWORD:
        raise ValueError("password too long")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=32)
    return f"scrypt${N}${R}${P}${_b64e(salt)}${_b64e(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        if len(password) > MAX_PASSWORD:
            return False
        got = hashlib.scrypt(password.encode("utf-8"), salt=_b64d(salt),
                             n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got, _b64d(digest))
    except (ValueError, TypeError):
        return False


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
