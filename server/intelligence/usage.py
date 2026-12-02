"""Token, latency and cost accounting with a daily budget and per-hour rate."""

from __future__ import annotations

from datetime import timedelta

from .. import config, db, security
from ..auth import ApiError, iso, utc_now


def _today_start() -> str:
    now = utc_now()
    return iso(now.replace(hour=0, minute=0, second=0, microsecond=0))


def tokens_today() -> int:
    with db.db() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(input_tokens + output_tokens), 0) AS n FROM ai_usage"
            " WHERE created_at>=?", (_today_start(),)).fetchone()
    return int(row["n"] or 0)


def check_budget(subject_id: str, limit_per_hour: int = 60) -> None:
    if tokens_today() >= config.AI_DAILY_TOKENS:
        raise ApiError(429, "ai_budget_exhausted",
                       "The daily intelligence budget is exhausted. Try again tomorrow.")
    since = iso(utc_now() - timedelta(hours=1))
    with db.db() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM ai_usage WHERE subject_id=? AND created_at>=?",
                           (subject_id, since)).fetchone()
    if int(row["n"] or 0) >= limit_per_hour:
        raise ApiError(429, "ai_rate_limited",
                       "Too many intelligence requests. Try again in a few minutes.")


def record(*, subject_type: str, subject_id: str, mode: str, operation: str,
           completion=None, success: bool = True, error_code: str = "",
           tool_calls: int = 0, latency_ms: int = 0,
           input_estimate: int = 0, output_estimate: int = 0,
           assessment_id: str = "", validity: str = "",
           schema_valid: bool = False, budget=None) -> str:
    input_tokens = getattr(completion, "input_tokens", 0) or input_estimate
    output_tokens = getattr(completion, "output_tokens", 0) or output_estimate
    if completion is None and budget is not None:
        # Failed/empty completions still carry provider usage in the budget.
        input_tokens = budget.input_tokens or input_tokens
        output_tokens = budget.output_tokens or output_tokens
    cached = getattr(completion, "cached_tokens", 0) or 0
    latency = getattr(completion, "latency_ms", 0) or latency_ms
    model = getattr(completion, "model", "") or config.ARVAN_AI_MODEL
    # No published per-token price is assumed; the field stays a measured
    # extension point rather than an invented cost.
    cost = 0.0
    usage_id = security.new_id("usg")
    diag = budget.as_dict() if budget is not None else {}
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_usage(id, subject_type, subject_id, mode, operation, model,"
            " input_tokens, cached_tokens, output_tokens, tool_calls, latency_ms,"
            " estimated_cost, success, error_code, created_at, assessment_id,"
            " validity, schema_valid, interaction_id, input_estimate, output_estimate,"
            " input_remaining, output_remaining, local_hits, fallback_reason,"
            " budget_violation, calls)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (usage_id, subject_type, subject_id, mode, operation, model,
             int(input_tokens), int(cached), int(output_tokens), int(tool_calls),
             int(latency), cost, 1 if success else 0, error_code[:60], iso(),
             assessment_id[:80], validity[:20], 1 if schema_valid else 0,
             str(diag.get("interaction_id") or "")[:80],
             int(diag.get("input_estimate") or 0), int(diag.get("output_estimate") or 0),
             int(diag.get("input_remaining") or 0), int(diag.get("output_remaining") or 0),
             int(diag.get("local_hits") or 0),
             str(diag.get("fallback_reason") or "")[:60],
             1 if diag.get("violations") else 0,
             int(diag.get("calls") or 0)))
    return usage_id


def summary(days: int = 7) -> dict:
    since = iso(utc_now() - timedelta(days=max(1, min(days, 90))))
    with db.db() as conn:
        totals = conn.execute(
            "SELECT COUNT(*) AS requests, COALESCE(SUM(input_tokens),0) AS input_tokens,"
            " COALESCE(SUM(output_tokens),0) AS output_tokens,"
            " COALESCE(SUM(cached_tokens),0) AS cached_tokens,"
            " COALESCE(SUM(tool_calls),0) AS tool_calls,"
            " COALESCE(AVG(latency_ms),0) AS avg_latency_ms,"
            " COALESCE(SUM(success=0),0) AS failures FROM ai_usage WHERE created_at>=?",
            (since,)).fetchone()
        by_mode = conn.execute(
            "SELECT mode, COUNT(*) AS n, COALESCE(SUM(input_tokens+output_tokens),0) AS tokens"
            " FROM ai_usage WHERE created_at>=? GROUP BY mode", (since,)).fetchall()
        recent = conn.execute(
            "SELECT mode, operation, model, input_tokens, output_tokens, tool_calls,"
            " latency_ms, success, error_code, created_at, interaction_id,"
            " input_estimate, output_estimate, input_remaining, output_remaining,"
            " local_hits, fallback_reason, budget_violation, calls FROM ai_usage"
            " ORDER BY created_at DESC LIMIT 30").fetchall()
    return {
        "window_days": days,
        "budget_tokens_per_day": config.AI_DAILY_TOKENS,
        "tokens_today": tokens_today(),
        "totals": dict(totals),
        "by_mode": [dict(r) for r in by_mode],
        "recent": [dict(r) for r in recent],
        "cost_note": "Cost is not estimated: no ArvanCloud price is configured.",
    }
