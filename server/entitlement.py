"""One authoritative answer to "what may this account open?".

The tier is derived on every call from the stored subscription (or the
developer grant), never from a client flag. The app may cache the answer for
display, but every protected backend route asks this module again.

Sections are named, not inferred from routes:

    free     - open to everyone, with no preview and no lock
    limited  - free accounts see a fixed preview share of the real content
    locked   - premium-only destinations

Only Vocabulary is limited for now; every other section is open.

The policy lives in the `settings` table (`access.policy`) so the preview share
and the locked set can be changed without a deployment, and the defaults here
are the published policy.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone

from . import db
from .auth import ApiError, iso, parse_iso, utc_now

FREE_SECTIONS = ("home", "review", "today", "account", "analyze", "chat",
                 "grammar", "listening", "say", "reading", "stories", "path",
                 "level", "books")
# Only Vocabulary is gated for now. A free account keeps every domain card in
# the list; about one domain in five opens, the rest show a lock and the server
# sends no words for them.
LIMITED_SECTIONS = ("vocabulary",)
LOCKED_SECTIONS = ()

PREVIEW_FRACTION = 0.2
FREE_CHAT_TOKENS = 5
PREMIUM_CHAT_TOKENS = 25
# The page's own seed clock resets at midnight Tehran time (GMT+3:30) and has
# always done so; the server keeps the same reset moment.
RESET_OFFSET_MINUTES = 210

DEFAULT_POLICY = {
    "preview_fraction": PREVIEW_FRACTION,
    "locked_sections": list(LOCKED_SECTIONS),
    "enforce_locked_sections": True,
    "free_chat_tokens": FREE_CHAT_TOKENS,
    "premium_chat_tokens": PREMIUM_CHAT_TOKENS,
    "reset_utc_offset_minutes": RESET_OFFSET_MINUTES,
}

POLICY_SETTING = "access.policy"


def policy() -> dict:
    """The published policy, merged over the defaults and bounded."""
    merged = dict(DEFAULT_POLICY)
    raw = db.get_setting(POLICY_SETTING)
    if raw:
        try:
            stored = json.loads(raw)
        except (ValueError, TypeError):
            stored = {}
        if isinstance(stored, dict):
            merged.update({k: v for k, v in stored.items() if k in DEFAULT_POLICY})
    fraction = merged.get("preview_fraction")
    try:
        fraction = float(fraction)
    except (TypeError, ValueError):
        fraction = PREVIEW_FRACTION
    merged["preview_fraction"] = max(0.0, min(1.0, fraction))
    for key, default in (("free_chat_tokens", FREE_CHAT_TOKENS),
                         ("premium_chat_tokens", PREMIUM_CHAT_TOKENS)):
        try:
            merged[key] = max(0, int(merged.get(key)))
        except (TypeError, ValueError):
            merged[key] = default
    try:
        merged["reset_utc_offset_minutes"] = int(merged.get("reset_utc_offset_minutes"))
    except (TypeError, ValueError):
        merged["reset_utc_offset_minutes"] = RESET_OFFSET_MINUTES
    locked = merged.get("locked_sections")
    merged["locked_sections"] = [s for s in locked if s in LOCKED_SECTIONS] \
        if isinstance(locked, list) else list(LOCKED_SECTIONS)
    merged["enforce_locked_sections"] = bool(merged.get("enforce_locked_sections", True))
    return merged


def save_policy(patch: dict) -> dict:
    current = policy()
    for key in DEFAULT_POLICY:
        if key in patch:
            current[key] = patch[key]
    db.set_setting(POLICY_SETTING, json.dumps(current, ensure_ascii=False))
    return policy()


# ------------------------------------------------------------------ tier
def subscription_row(conn, user_id: str):
    return conn.execute("SELECT * FROM subscriptions WHERE user_id=?",
                        (user_id,)).fetchone()


def has_developer_grant(conn, user_id: str) -> bool:
    row = conn.execute(
        "SELECT * FROM user_access_grants WHERE user_id=? AND grant='developer'",
        (user_id,)).fetchone()
    if not row:
        return False
    expires = parse_iso(row["expires_at"]) if row["expires_at"] else None
    return not (expires and expires < utc_now())


def subscription_active(sub) -> bool:
    """Paid means a plan that is not free, active or trialing, and in period."""
    if not sub:
        return False
    plan = str(sub["plan"] or "free").strip().lower()
    if plan in ("", "free", "none"):
        return False
    if str(sub["status"] or "").lower() not in ("active", "trialing"):
        return False
    end = sub["current_period_end"]
    if end:
        when = parse_iso(end)
        if when and when < utc_now():
            return False
    return True


def tier_for(conn, user) -> str:
    """'developer', 'premium' or 'free'. An absent account is free."""
    if not user:
        return "free"
    if has_developer_grant(conn, user["id"]):
        return "developer"
    if subscription_active(subscription_row(conn, user["id"])):
        return "premium"
    return "free"


def is_paid(tier: str) -> bool:
    return tier in ("premium", "developer")


def section_access(tier: str, section: str) -> str:
    """'open', 'limited' or 'locked' for this tier and section."""
    rules = policy()
    if is_paid(tier):
        return "open"
    if section in rules["locked_sections"] and rules["enforce_locked_sections"]:
        return "locked"
    if section in LIMITED_SECTIONS:
        return "limited"
    if section in FREE_SECTIONS:
        return "open"
    return "locked"


def require_section(conn, user, section: str) -> None:
    """Raise a 403 for a route the account may not use."""
    tier = tier_for(conn, user)
    if section_access(tier, section) == "locked":
        raise ApiError(403, "premium_required",
                       "This section is part of Fluentify Premium.")


def chat_allowance(tier: str) -> int:
    rules = policy()
    return rules["premium_chat_tokens"] if is_paid(tier) else rules["free_chat_tokens"]


# -------------------------------------------------------------- preview
def preview_count(total: int, fraction: float | None = None) -> int:
    """How many items of `total` a free account may read.

    At least one item so a small section is never empty, and never all of them
    unless the section is tiny enough that the share is everything.
    """
    if total <= 0:
        return 0
    share = policy()["preview_fraction"] if fraction is None else fraction
    return max(1, min(total, int(math.ceil(total * share))))


def preview_indices(total: int, fraction: float | None = None) -> list[int]:
    """A stable, evenly spread preview: first item plus the rest across the set.

    Spreading the picks is what makes the preview representative: a free reader
    of the grammar list sees an early, a middle and a late lesson rather than
    only the first fifth. The same input always gives the same indices, so the
    preview never changes between page loads.
    """
    count = preview_count(total, fraction)
    if count >= total:
        return list(range(total))
    if count <= 1:
        return [0]
    step = (total - 1) / (count - 1)
    picked = sorted({int(round(i * step)) for i in range(count)})
    return picked


def preview_keys(keys, fraction: float | None = None) -> list:
    keys = list(keys)
    return [keys[i] for i in preview_indices(len(keys), fraction)]


def vocabulary_open_ids(domain_ids, tier: str) -> set:
    """The domain ids a free account may open: about one in five, spread out.

    Premium, developer and kids accounts (the caller checks kids) open every
    domain. The list itself is never shortened: every domain stays visible,
    and the words of a locked domain are simply not sent.
    """
    ids = list(domain_ids)
    if is_paid(tier):
        return set(ids)
    return {ids[i] for i in preview_indices(len(ids)) if 0 <= i < len(ids)}


# ----------------------------------------------------------- chat tokens
def reset_day() -> str:
    """The current reset day key, in the policy's fixed UTC offset."""
    offset = timedelta(minutes=policy()["reset_utc_offset_minutes"])
    local = datetime.now(timezone.utc) + offset
    return local.date().isoformat()


def reset_at() -> str:
    offset = timedelta(minutes=policy()["reset_utc_offset_minutes"])
    local = datetime.now(timezone.utc) + offset
    nxt = datetime(local.year, local.month, local.day, tzinfo=timezone.utc) + timedelta(days=1)
    return (nxt - offset).isoformat().replace("+00:00", "Z")


def chat_quota(owner: str, allowance: int) -> dict:
    day = reset_day()
    with db.db() as conn:
        row = conn.execute("SELECT used FROM chat_usage WHERE owner=? AND day=?",
                           (owner, day)).fetchone()
    used = int(row["used"]) if row else 0
    return {"allowance": allowance, "used": min(used, allowance),
            "remaining": max(0, allowance - used),
            "exhausted": used >= allowance, "reset_at": reset_at(), "day": day}


def reserve_chat(owner: str, allowance: int) -> dict | None:
    """Take one token atomically. None when the allowance is spent.

    The single conditional UPSERT is what makes two concurrent requests unable
    to spend the last token twice: SQLite serialises the write and the second
    statement's WHERE sees the first one's row.
    """
    if allowance <= 0:
        return None
    day = reset_day()
    with db.db() as conn:
        cur = conn.execute(
            "INSERT INTO chat_usage(owner, day, used, updated_at) VALUES (?,?,1,?) "
            "ON CONFLICT(owner, day) DO UPDATE SET used=chat_usage.used+1, "
            "updated_at=excluded.updated_at WHERE chat_usage.used < ?",
            (owner, day, iso(), allowance))
        if cur.rowcount == 0:
            return None
        row = conn.execute("SELECT used FROM chat_usage WHERE owner=? AND day=?",
                           (owner, day)).fetchone()
    used = int(row["used"]) if row else 1
    return {"allowance": allowance, "used": used,
            "remaining": max(0, allowance - used),
            "reset_at": reset_at(), "day": day}


def refund_chat(owner: str) -> None:
    """Give a token back when the answer never arrived."""
    with db.db() as conn:
        conn.execute(
            "UPDATE chat_usage SET used=MAX(0, used-1), updated_at=? "
            "WHERE owner=? AND day=?", (iso(), owner, reset_day()))


# ------------------------------------------------------------- snapshot
def snapshot(user, device: str = "", tier: str | None = None) -> dict:
    """The whole entitlement, for the app to draw and for audits to read."""
    rules = policy()
    if tier is None:
        if user:
            with db.db() as conn:
                tier = tier_for(conn, user)
                sub = subscription_row(conn, user["id"])
                dev = has_developer_grant(conn, user["id"])
        else:
            tier, sub, dev = "free", None, False
    else:
        sub = None
        dev = tier == "developer"
        if user:
            with db.db() as conn:
                sub = subscription_row(conn, user["id"])
    sections = {}
    for name in FREE_SECTIONS + LIMITED_SECTIONS + LOCKED_SECTIONS:
        sections[name] = section_access(tier, name)
    allowance = chat_allowance(tier)
    owner = ("user:" + user["id"]) if user else ("device:" + device if device else "")
    quota = (chat_quota(owner, allowance) if owner else
             {"allowance": allowance, "used": 0, "remaining": allowance,
              "exhausted": False, "reset_at": reset_at(), "day": reset_day()})
    return {
        "tier": tier,
        "premium": is_paid(tier),
        "developer": dev,
        "plan": (sub["plan"] if sub else "free"),
        "status": (sub["status"] if sub else "none"),
        "expires_at": (sub["current_period_end"] if sub else None),
        "sections": sections,
        "preview_fraction": rules["preview_fraction"],
        "locked_sections": rules["locked_sections"],
        "chat": quota,
        "policy_version": 1,
    }


# ------------------------------------------------------ developer grant
def set_developer_grant(admin: dict, user_id: str, enabled: bool,
                        ip: str = "") -> dict:
    """Grant or revoke the developer bypass. Administrator permission only."""
    with db.db() as conn:
        row = conn.execute("SELECT id, username FROM users WHERE id=?",
                           (user_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such account.")
        if enabled:
            conn.execute(
                "INSERT INTO user_access_grants(user_id, grant, granted_by, granted_at) "
                "VALUES (?, 'developer', ?, ?) ON CONFLICT(user_id, grant) DO UPDATE "
                "SET granted_by=excluded.granted_by, granted_at=excluded.granted_at",
                (user_id, admin.get("id", ""), iso()))
        else:
            conn.execute("DELETE FROM user_access_grants WHERE user_id=? AND grant='developer'",
                         (user_id,))
        db.audit(conn, admin.get("id"), admin.get("email"), "user.developer_access",
                 user_id, {"enabled": bool(enabled)}, ip)
    return {"user_id": user_id, "developer": bool(enabled)}


def request_upgrade(conn, user, note: str = "") -> dict:
    """Queue a Premium request. It never changes the subscription by itself."""
    from . import security
    now = iso()
    rid = security.new_id("upg")
    conn.execute(
        "INSERT INTO upgrade_requests(id, user_id, note, status, created_at, updated_at) "
        "VALUES (?,?,?, 'open', ?, ?)",
        (rid, user["id"], str(note)[:500], now, now))
    existing = conn.execute(
        "SELECT COUNT(*) AS n FROM upgrade_requests WHERE user_id=? AND status='open'",
        (user["id"],)).fetchone()["n"]
    return {"id": rid, "status": "open", "open_requests": int(existing)}
