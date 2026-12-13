"""One authoritative answer to "what may this account open?".

The tier is derived on every call from the stored subscription (or the
developer grant), never from a client flag. The app may cache the answer for
display, but every protected backend route asks this module again.

Sections are named, not inferred from routes:

    free     - open to everyone, with no preview and no lock
    limited  - free accounts see a fixed preview share of the real content
    locked   - premium-only destinations

    Vocabulary, Grammar and Listen are limited. Free users open only the
first two blocks in each group. For Vocabulary the group is a Collection,

so a domain in several Collections opens only when it is in the first two
of all of them. For Listen the group is the whole list: the first two
talks in app order open, the rest stay locked, and the whole BBC catalog
is premium. Every other section is open.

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
                 "listening", "say", "reading", "stories", "path",
                 "level", "books")
# Vocabulary and Grammar use the same first-two rule. A free account keeps
# every card in the list. Only the first two blocks open. Group means a
# Vocabulary Collection (server/appdata.py reads the list from
# vocab_use.json) and a Grammar level. A domain that sits in more than
# one Collection opens only when it is in the first two of every
# Collection it belongs to, so no Collection ever shows more than two
# open domains.
LIMITED_SECTIONS = ("vocabulary", "grammar", "listening")
LOCKED_SECTIONS = ()

PREVIEW_FRACTION = 0.2
FREE_CHAT_TOKENS = 5
PREMIUM_CHAT_TOKENS = 25
# Free users get the first two blocks in each group. Group means a
# Vocabulary Collection or a Grammar level. The count is fixed by rule.
# A Vocabulary domain in several Collections must be in the first two
# of all of them to open (see vocabulary_open_ids below).
FREE_OPEN_PER_GROUP = 2
# Market token packs. Price is in Toman. The server is the only source
# for these numbers. A pack adds tokens to the bought balance.
# Subscription plans. Price is in Toman. The server is the only source.
# A verified order adds the plan days to the current period. The order
# stores the days so the payment record stays exact.
SUBSCRIPTION_PLAN = "premium"
SUBSCRIPTION_PLANS = (
    {"days": 30, "months": 1, "price_toman": 250000},
    {"days": 90, "months": 3, "price_toman": 730000},
    {"days": 180, "months": 6, "price_toman": 1400000},
    {"days": 365, "months": 12, "price_toman": 2400000},
)
# Kept for old code and old tests: the shortest plan.
SUBSCRIPTION_PRICE_TOMAN = SUBSCRIPTION_PLANS[0]["price_toman"]
SUBSCRIPTION_DAYS = SUBSCRIPTION_PLANS[0]["days"]
TOKEN_PACKS = (
    {"tokens": 25, "price_toman": 20000},
    {"tokens": 50, "price_toman": 38000},
    {"tokens": 100, "price_toman": 75000},
    {"tokens": 500, "price_toman": 350000},
    {"tokens": 1000, "price_toman": 670000},
)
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
    if expires and expires.tzinfo is None:
        from datetime import timezone as _tz
        expires = expires.replace(tzinfo=_tz.utc)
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
        if when and when.tzinfo is None:
            from datetime import timezone as _tz
            when = when.replace(tzinfo=_tz.utc)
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


def first_two_open_ids(grouped_ids, tier: str) -> set:
    """Open only the first two items in each group for a free user.

    grouped_ids is a list of lists. Premium and developer open all items.
    The order is the order the server sends. No item moves.
    """
    groups = [list(g) for g in grouped_ids]
    if is_paid(tier):
        return {item for g in groups for item in g}
    out = set()
    for g in groups:
        for item in g[:FREE_OPEN_PER_GROUP]:
            out.add(item)
    return out


def vocabulary_open_ids(domain_ids, tier: str) -> set:
    """Kept for old calls. domain_ids is one flat list; first two open."""
    return first_two_open_ids([list(domain_ids)], tier)


def vocabulary_open_with_overlap(collections, tier: str) -> set:
    """Open ids under the Collections rule, overlap included.

    collections is the Vocabulary Collections list as the app shows it
    (each entry carries a `domains` list of ids). Premium and developer
    open everything. A free account opens a domain only when that domain
    is in the first two of every Collection that contains it. A domain
    in no Collection never opens for free.
    """
    grouped = []
    for col in collections or []:
        if isinstance(col, dict):
            grouped.append([d for d in (col.get("domains") or []) if d])
        elif col:
            grouped.append([d for d in col if d])
    if is_paid(tier):
        return {item for g in grouped for item in g}
    hits: dict = {}
    for g in grouped:
        first_two = set(g[:FREE_OPEN_PER_GROUP])
        for item in g:
            hits[item] = hits.get(item, True) and item in first_two
    return {item for item, ok in hits.items() if ok}


def vocabulary_open_by_group(groups, tier: str) -> set:
    """groups is the Vocabulary groups as served /api/vocabulary.

    Each group may be a dict with items, or a plain list of ids/dicts.
    """
    grouped = []
    for group in groups or []:
        if isinstance(group, dict):
            items = group.get("items") or []
        else:
            items = list(group or [])
        row = []
        for it in items:
            if isinstance(it, dict):
                if it.get("id"):
                    row.append(it["id"])
            elif it:
                row.append(it)
        grouped.append(row)
    return first_two_open_ids(grouped, tier)


def grammar_open_ids(topics, tier: str) -> set:
    """topics are Grammar lessons in served order. First two per level open."""
    by_level = {}
    order = []
    for topic in topics or []:
        if not isinstance(topic, dict):
            continue
        tid = topic.get("id")
        if not tid:
            continue
        level = str(topic.get("level") or "")
        if level not in by_level:
            by_level[level] = []
            order.append(level)
        by_level[level].append(tid)
    return first_two_open_ids([by_level[lv] for lv in order], tier)


def listening_open_ids(ordered_talk_ids, tier: str) -> set:
    """First two Listen talks in app order open for free; premium opens all.

    ordered_talk_ids is the Listen order the app shows: topics in phrases
    order, talks in listen_map order within each topic. The server counts
    the same way, so the count here and the cards on screen cannot drift.
    """
    return first_two_open_ids([list(ordered_talk_ids or [])], tier)


def is_first_two_locked(topic, topics, tier: str) -> bool:
    if is_paid(tier):
        return False
    tid = topic.get("id") if isinstance(topic, dict) else None
    return tid not in grammar_open_ids(topics, tier)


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


def bought_balance(conn, owner: str) -> int:
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(tokens),0) AS n FROM token_grants WHERE owner=?",
            (owner,)).fetchone()
        return int(row["n"]) if row else 0
    except Exception:
        return 0


def chat_quota(owner: str, allowance: int, bought: int | None = None) -> dict:
    day = reset_day()
    if bought is None:
        with db.db() as conn:
            bought = bought_balance(conn, owner) if owner else 0
            row = conn.execute("SELECT used FROM chat_usage WHERE owner=? AND day=?",
                               (owner, day)).fetchone()
    else:
        with db.db() as conn:
            row = conn.execute("SELECT used FROM chat_usage WHERE owner=? AND day=?",
                               (owner, day)).fetchone()
    used = int(row["used"]) if row else 0
    # bought tokens are extra messages today and after. They do not change
    # the daily free allowance. Total left = daily left + bought left.
    daily_left = max(0, allowance - used)
    total_allowance = allowance + int(bought or 0)
    total_used = used  # bought spend is tracked in token_spend, not daily used
    return {"allowance": total_allowance, "daily_allowance": allowance,
            "bought": int(bought or 0), "used": min(used, total_allowance),
            "remaining": daily_left + int(bought or 0),
            "daily_remaining": daily_left,
            "exhausted": (daily_left + int(bought or 0)) <= 0,
            "reset_at": reset_at(), "day": day}


def reserve_chat(owner: str, allowance: int) -> dict | None:
    """Take one token. Daily tokens are used first. Bought tokens are next.

    Daily use updates chat_usage. Bought use writes one token_spend row and
    removes one token_grants row in the same step. None means no token is left.
    """
    if allowance < 0:
        return None
    day = reset_day()
    with db.db() as conn:
        bought = bought_balance(conn, owner) if owner else 0
        row = conn.execute("SELECT used FROM chat_usage WHERE owner=? AND day=?",
                           (owner, day)).fetchone()
        used = int(row["used"]) if row else 0
        if used < allowance:
            cur = conn.execute(
                "INSERT INTO chat_usage(owner, day, used, updated_at) VALUES (?,?,1,?) "
                "ON CONFLICT(owner, day) DO UPDATE SET used=chat_usage.used+1, "
                "updated_at=excluded.updated_at WHERE chat_usage.used < ?",
                (owner, day, iso(), allowance))
            if cur.rowcount == 0:
                return None
            used_now = used + 1
            return {"allowance": allowance + bought, "daily_allowance": allowance,
                    "bought": bought, "used": used_now,
                    "remaining": max(0, allowance - used_now) + bought,
                    "daily_remaining": max(0, allowance - used_now),
                    "exhausted": False, "reset_at": reset_at(), "day": day,
                    "_bought_used": False}
        if bought <= 0:
            return None
        # Spend one bought token. Grant rows hold pack size; reduce the newest.
        g = conn.execute(
            "SELECT id, tokens FROM token_grants WHERE owner=? ORDER BY granted_at DESC LIMIT 1",
            (owner,)).fetchone()
        if not g or int(g["tokens"]) <= 0:
            return None
        if int(g["tokens"]) == 1:
            conn.execute("DELETE FROM token_grants WHERE id=?", (g["id"],))
        else:
            conn.execute("UPDATE token_grants SET tokens=tokens-1 WHERE id=?", (g["id"],))
        try:
            conn.execute("INSERT INTO token_spend(owner, day, spent_at) VALUES (?,?,?)",
                         (owner, day, iso()))
        except Exception:
            pass
        bought_now = bought - 1
        return {"allowance": allowance + bought_now, "daily_allowance": allowance,
                "bought": bought_now, "used": allowance,
                "remaining": bought_now, "daily_remaining": 0,
                "exhausted": bought_now <= 0, "reset_at": reset_at(), "day": day,
                "_bought_used": True, "_bought_grant": dict(g)}


def refund_chat(owner: str, bought_used: bool = False, grant=None) -> None:
    """Give a token back when the answer never arrived."""
    with db.db() as conn:
        if bought_used:
            if grant and grant.get("id"):
                row = conn.execute("SELECT tokens FROM token_grants WHERE id=?",
                                   (grant["id"],)).fetchone()
                if row:
                    conn.execute("UPDATE token_grants SET tokens=tokens+1 WHERE id=?",
                                 (grant["id"],))
                else:
                    conn.execute(
                        "INSERT INTO token_grants(id, owner, tokens, granted_at) VALUES (?,?,1,?)",
                        (grant["id"], owner, iso()))
            try:
                conn.execute(
                    "DELETE FROM token_spend WHERE id=(SELECT MAX(id) FROM token_spend WHERE owner=?)",
                    (owner,))
            except Exception:
                pass
            return
        conn.execute(
            "UPDATE chat_usage SET used=MAX(0, used-1), updated_at=? "
            "WHERE owner=? AND day=?", (iso(), owner, reset_day()))


def subscription_plan(days: int = 0) -> dict:
    """The plan for a day count, or the shortest plan for 0/unknown."""
    wanted = int(days or 0)
    for plan in SUBSCRIPTION_PLANS:
        if plan["days"] == wanted:
            return dict(plan)
    return dict(SUBSCRIPTION_PLANS[0])


def create_purchase_order(conn, user, kind: str, pack_tokens: int = 0,
                          subscription_days: int = 0) -> dict:
    """Create a pending order at the server price. Never trusts client price."""
    from . import security
    if kind == "token_pack":
        pack = next((x for x in TOKEN_PACKS if x["tokens"] == int(pack_tokens or 0)), None)
        if not pack:
            raise ApiError(400, "bad_pack", "Choose a token pack from the market list.")
        price = pack["price_toman"]; tokens = pack["tokens"]; days = 0
    elif kind == "subscription":
        plan = subscription_plan(subscription_days)
        price = plan["price_toman"]; tokens = 0; days = plan["days"]
    else:
        raise ApiError(400, "bad_kind", "Choose subscription or a token pack.")
    now = iso(); oid = security.new_id("ord")
    conn.execute(
        "INSERT INTO purchase_orders(id,user_id,kind,pack_tokens,subscription_days,price_toman,currency,status,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,'TOMAN','pending_payment',?,?)",
        (oid, user["id"], kind, tokens, days, price, now, now))
    return {"id": oid, "kind": kind, "pack_tokens": tokens,
            "subscription_days": days, "price_toman": price,
            "currency": "TOMAN", "status": "pending_payment"}


def grant_tokens(owner: str, tokens: int, source: str = "pack") -> int:
    """Add bought tokens. Returns the new bought balance. Server only."""
    tokens = int(tokens or 0)
    if tokens <= 0 or not owner:
        return 0
    from . import security
    with db.db() as conn:
        conn.execute(
            "INSERT INTO token_grants(id, owner, tokens, granted_at) VALUES (?,?,?,?)",
            (security.new_id("tok"), owner, tokens, iso()))
        return bought_balance(conn, owner)


def market_catalog() -> dict:
    from . import payments
    return {"token_packs": [dict(p) for p in TOKEN_PACKS],
            "subscriptions": [dict(p) for p in SUBSCRIPTION_PLANS],
            "subscription": {"price_toman": SUBSCRIPTION_PRICE_TOMAN,
                             "days": SUBSCRIPTION_DAYS, "plan": SUBSCRIPTION_PLAN},
            "currency": "TOMAN",
            "free_daily_tokens": FREE_CHAT_TOKENS,
            "premium_daily_tokens": PREMIUM_CHAT_TOKENS,
            "payment_open": False,
            "payment_provider": "zibal", "payment_open": payments.configured()}


def set_order_provider(conn, order_id: str, provider_ref: str) -> dict:
    """Store the gateway session reference on a pending order. Grants nothing."""
    row = conn.execute("SELECT * FROM purchase_orders WHERE id=?",
                       (str(order_id),)).fetchone()
    if not row:
        raise ApiError(404, "order_not_found", "No such order.")
    if row["status"] != "pending_payment":
        return dict(row)
    conn.execute(
        "UPDATE purchase_orders SET provider='zibal', provider_ref=?, updated_at=? WHERE id=?",
        (str(provider_ref)[:256], iso(), str(order_id)))
    row = conn.execute("SELECT * FROM purchase_orders WHERE id=?",
                       (str(order_id),)).fetchone()
    return dict(row)


def complete_paid_order(conn, order_id: str, provider_ref: str,
                        paid_amount_rial: int) -> dict:
    """The only door that grants. Runs after a verified gateway answer."""
    from . import security
    row = conn.execute("SELECT * FROM purchase_orders WHERE id=?",
                       (str(order_id),)).fetchone()
    if not row:
        raise ApiError(404, "order_not_found", "No such order.")
    order = dict(row)
    if order["status"] == "paid":
        return order
    if order["status"] != "pending_payment":
        raise ApiError(409, "order_not_pending", "This order is not waiting for payment.")
    if str(provider_ref or "") != str(order.get("provider_ref") or ""):
        raise ApiError(400, "bad_callback", "The payment reference does not match this order.")
    if int(paid_amount_rial or 0) != int(order["price_toman"]) * 10:
        raise ApiError(400, "amount_mismatch", "The paid amount does not match this order.")
    user_id = order["user_id"]
    if order["kind"] == "token_pack":
        conn.execute(
            "INSERT INTO token_grants(id, owner, tokens, granted_at) VALUES (?,?,?,?)",
            (security.new_id("tok"), "user:" + user_id,
             int(order["pack_tokens"]), iso()))
    elif order["kind"] == "subscription":
        now = utc_now()
        sub = subscription_row(conn, user_id)
        end = None
        if sub and sub["current_period_end"]:
            end = parse_iso(sub["current_period_end"])
            if end and end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
        base = end if (end and end > now) else now
        try:
            days = int(order.get("subscription_days") or 0)
        except Exception:
            days = 0
        if days <= 0:
            # Orders made before plans had days keep the old 30-day rule.
            # The paid amount is already checked against the order price.
            days = SUBSCRIPTION_DAYS
        new_end = (base + timedelta(days=days)).isoformat().replace("+00:00", "Z")
        conn.execute(
            "INSERT INTO subscriptions(user_id, plan, status, current_period_end, updated_at) "
            "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
            "plan=excluded.plan, status='active', "
            "current_period_end=excluded.current_period_end, updated_at=excluded.updated_at",
            (user_id, SUBSCRIPTION_PLAN, "active", new_end, iso()))
    else:
        raise ApiError(400, "bad_kind", "This order has no known kind.")
    conn.execute(
        "UPDATE purchase_orders SET status='paid', updated_at=? WHERE id=? AND status='pending_payment'",
        (iso(), str(order_id)))
    if conn.execute("SELECT changes()").fetchone()[0] != 1:
        raise ApiError(409, "order_not_pending", "This order was already settled.")
    row = conn.execute("SELECT * FROM purchase_orders WHERE id=?",
                       (str(order_id),)).fetchone()
    return dict(row)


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
             {"allowance": allowance, "daily_allowance": allowance, "bought": 0,
              "used": 0, "remaining": allowance, "daily_remaining": allowance,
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
        "market": market_catalog(),
        "free_open_per_group": FREE_OPEN_PER_GROUP,
        "policy_version": 2,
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
