"""Adaptive assessment sessions backed by the existing level-test bank.

The session stores only compact state (answers, writing text, timestamps), so a
learner can resume on another device without resending the whole test. Objective
scoring, route changes and placement are Python-only; no model is called.
"""

from __future__ import annotations

import json

from .. import db, security
from ..auth import ApiError, iso
from . import assessment_engine as engine


def _row(user_id: str, session_id: str):
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM assessment_sessions WHERE id=? AND user_id=?",
            (session_id, user_id)).fetchone()
    if not row:
        raise ApiError(404, "session_not_found", "No such assessment session.")
    return row


def _state(row) -> dict:
    try:
        state = json.loads(row["state"] or "{}")
    except ValueError:
        state = engine.new_state()
    state.setdefault("answers", {})
    state.setdefault("writing", {})
    return state


def _public(row, state: dict) -> dict:
    return {
        "id": row["id"], "purpose": row["purpose"], "audience": row["audience"],
        "status": row["status"], "started_at": row["started_at"],
        "updated_at": row["updated_at"],
        "progress": engine.progress(state),
        "next_item": engine.next_item(state) if row["status"] == "active" else None,
        "result": json.loads(row["result"] or "{}") if row["result"] else None,
    }


def create(user, payload: dict | None = None) -> dict:
    payload = payload or {}
    purpose = str(payload.get("purpose") or "placement")[:40]
    if purpose not in ("placement", "progress", "practice"):
        raise ApiError(400, "invalid_purpose", "Unknown assessment purpose.")
    state = engine.new_state()
    state["started_at"] = iso()
    session_id = security.new_id("as")
    now = iso()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO assessment_sessions(id, user_id, purpose, audience, status,"
            " state, result, started_at, updated_at) VALUES (?,?,?,?, 'active', ?, '{}', ?, ?)",
            (session_id, user["id"], purpose, user["audience"],
             json.dumps(state, ensure_ascii=False), now, now))
        db.audit(conn, None, user["email"], "assessment.session_start", session_id,
                 {"purpose": purpose, "audience": user["audience"]})
        row = conn.execute("SELECT * FROM assessment_sessions WHERE id=?",
                           (session_id,)).fetchone()
    return _public(row, state)


def get(user, session_id: str) -> dict:
    row = _row(user["id"], session_id)
    return _public(row, _state(row))


def answer(user, session_id: str, payload: dict) -> dict:
    row = _row(user["id"], session_id)
    if row["status"] != "active":
        raise ApiError(409, "session_closed", "This assessment is already finished.")
    state = _state(row)
    item_id = str(payload.get("item_id") or "")
    expected = engine.next_item(state)
    if not expected or expected["id"] != item_id:
        raise ApiError(409, "item_not_open", "That is not the next item in this assessment.")
    result = engine.submit(state, item_id, payload.get("answer"))
    now = iso()
    with db.db() as conn:
        # _row() already refused the write unless this user owns the session;
        # repeating the owner in the statement means the guarantee lives in the
        # SQL too, and a future caller cannot reuse this UPDATE without it.
        conn.execute("UPDATE assessment_sessions SET state=?, updated_at=? "
                     "WHERE id=? AND user_id=?",
                     (json.dumps(state, ensure_ascii=False), now, session_id, user["id"]))
    return {
        "session_id": session_id,
        "item_id": item_id,
        "correct": result["correct"],
        "mark": result.get("mark"),
        "explanation": result["item"].get("why") if result["correct"] is not None
        else "A writing task is marked against the visible four-point rubric.",
        "progress": engine.progress(state),
        "next_item": engine.next_item(state),
        "state": "active",
    }


def finish(user, session_id: str) -> dict:
    row = _row(user["id"], session_id)
    state = _state(row)
    if row["status"] == "active":
        result = engine.summary(state)
        now = iso()
        with db.db() as conn:
            conn.execute(
                "UPDATE assessment_sessions SET status='finished', result=?, state=?,"
                " finished_at=?, updated_at=? WHERE id=? AND user_id=?",
                (json.dumps(result, ensure_ascii=False), json.dumps(state, ensure_ascii=False),
                 now, now, session_id, user["id"]))
            db.audit(conn, None, user["email"], "assessment.session_finish", session_id,
                     {"overall": result["overall"], "status": result["status"]})
        return result
    try:
        return json.loads(row["result"] or "{}")
    except ValueError:
        return engine.summary(state)
