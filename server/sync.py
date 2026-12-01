"""Idempotent progress synchronisation.

Two shapes are supported:

* append-only events (a finished mission, a review answer) keyed by their own
  id, so replaying a request can never count twice;
* mutable records (a settings document, a profile preference) with a client
  timestamp and a server revision, resolved per record and never by wiping
  unrelated records.

A pull returns everything newer than the caller's cursor, tombstones included,
so a deletion reaches other devices without erasing anything on the server.
"""

from __future__ import annotations

import json
import re
from typing import Any

from . import db
from .auth import ApiError, iso, parse_iso, utc_now

COLLECTIONS = {
    "progress", "quest", "review", "settings", "assessment", "preferences",
}
MAX_EVENTS = 500
MAX_RECORDS = 300
MAX_PAYLOAD = 32_000


def _event(conn, user_id: str, raw: dict) -> bool:
    if not isinstance(raw, dict):
        return False
    event_id = str(raw.get("id") or "")[:64]
    kind = str(raw.get("kind") or "progress")[:40]
    if not re.fullmatch(r"[A-Za-z0-9:_-]{8,64}", event_id):
        return False
    payload = raw.get("payload")
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) > MAX_PAYLOAD:
        raise ApiError(413, "event_too_large", "One progress event is too large.")
    client_ts = str(raw.get("client_ts") or "")[:40]
    cur = conn.execute(
        "INSERT OR IGNORE INTO sync_events(user_id, event_id, kind, payload, client_ts)"
        " VALUES (?,?,?,?,?)", (user_id, event_id, kind, text, client_ts))
    return cur.rowcount == 1


def _record(conn, user_id: str, raw: dict) -> bool:
    if not isinstance(raw, dict):
        return False
    collection = str(raw.get("collection") or "")
    if collection not in COLLECTIONS:
        raise ApiError(400, "bad_collection", "Unknown sync collection.")
    record_id = str(raw.get("id") or "")[:120]
    if not record_id:
        return False
    data = raw.get("data")
    text = json.dumps(data, ensure_ascii=False) if data is not None else None
    if text and len(text) > MAX_PAYLOAD:
        raise ApiError(413, "record_too_large", "One synced record is too large.")
    client_at = str(raw.get("updated_at") or "")[:40] or "1970-01-01T00:00:00Z"
    deleted = 1 if raw.get("deleted") else 0
    existing = conn.execute(
        "SELECT * FROM sync_records WHERE user_id=? AND collection=? AND record_id=?",
        (user_id, collection, record_id)).fetchone()
    if existing:
        old_at = parse_iso(existing["client_updated_at"]) or parse_iso("1970-01-01T00:00:00Z")
        new_at = parse_iso(client_at) or utc_now()
        # Per-record last-write-wins, but only for that record: unrelated
        # records from the same push are untouched, and a stale replay is a
        # no-op rather than a rollback.
        if new_at <= old_at:
            return False
        conn.execute(
            "UPDATE sync_records SET data=?, client_updated_at=?, updated_at=?,"
            " revision=revision+1, deleted=? WHERE user_id=? AND collection=? AND record_id=?",
            (text, client_at, iso(), deleted, user_id, collection, record_id))
    else:
        conn.execute(
            "INSERT INTO sync_records(user_id, collection, record_id, data,"
            " client_updated_at, updated_at, revision, deleted) VALUES (?,?,?,?,?,?,1,?)",
            (user_id, collection, record_id, text, client_at, iso(), deleted))
    return True


def push(user_id: str, payload: dict) -> dict:
    events = payload.get("events") or []
    records = payload.get("records") or []
    if not isinstance(events, list) or not isinstance(records, list):
        raise ApiError(400, "bad_sync", "events and records must be arrays.")
    applied_events = applied_records = 0
    with db.db() as conn:
        for raw in events[:MAX_EVENTS]:
            if _event(conn, user_id, raw):
                applied_events += 1
        for raw in records[:MAX_RECORDS]:
            if _record(conn, user_id, raw):
                applied_records += 1
        cursor = conn.execute(
            "SELECT COALESCE(MAX(revision),0) AS r FROM sync_records WHERE user_id=?",
            (user_id,)).fetchone()["r"]
    return {"accepted_events": applied_events,
            "accepted_records": applied_records,
            "server_time": iso(), "cursor": int(cursor)}


def pull(user_id: str, since: int = 0, limit: int = 500) -> dict:
    limit = max(1, min(1000, int(limit or 500)))
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM sync_records WHERE user_id=? AND revision>? "
            "ORDER BY revision LIMIT ?", (user_id, since, limit)).fetchall()
        events = conn.execute(
            "SELECT event_id, kind, payload, client_ts, received_at FROM sync_events "
            "WHERE user_id=? ORDER BY received_at DESC LIMIT 200", (user_id,)).fetchall()
        max_rev = conn.execute(
            "SELECT COALESCE(MAX(revision),0) AS r FROM sync_records WHERE user_id=?",
            (user_id,)).fetchone()["r"]
    records = [{
        "collection": r["collection"], "id": r["record_id"],
        "data": json.loads(r["data"]) if r["data"] else None,
        "updated_at": r["client_updated_at"], "revision": r["revision"],
        "deleted": bool(r["deleted"]),
    } for r in rows]
    return {"records": records, "events": [dict(e) for e in events],
            "cursor": int(max_rev), "server_time": iso(),
            "has_more": len(rows) == limit}


def status(user_id: str) -> dict:
    with db.db() as conn:
        events = conn.execute("SELECT COUNT(*) AS n FROM sync_events WHERE user_id=?",
                              (user_id,)).fetchone()["n"]
        records = conn.execute("SELECT COUNT(*) AS n FROM sync_records WHERE user_id=?",
                               (user_id,)).fetchone()["n"]
        latest = conn.execute(
            "SELECT MAX(updated_at) AS at FROM sync_records WHERE user_id=?",
            (user_id,)).fetchone()["at"]
        cursor = conn.execute(
            "SELECT COALESCE(MAX(revision),0) AS r FROM sync_records WHERE user_id=?",
            (user_id,)).fetchone()["r"]
    return {"events": events, "records": records, "last_synced_at": latest,
            "cursor": int(cursor)}
