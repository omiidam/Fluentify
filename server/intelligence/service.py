"""Routing, compact-context assembly and the three intelligence modes.

Deterministic first: exact counts, subscription windows, failed-login summaries
and vocabulary lookups are answered by Python. The model is called only when
explanation or interpretation is needed, and receives a small evidence bundle.
When the provider is unavailable, admin questions still receive the verified
facts and the app keeps working.
"""

from __future__ import annotations

import json
import re

from .. import appdata, config, db, security
from ..auth import ApiError, iso
from . import budget as token_budget
from . import knowledge, prompts, provider, security_intel, tools, usage

WORD_Q = re.compile(
    r"(?:what does|meaning of|define|معنی|تعریف)\s+[\"'«]?([^?\"'»]{2,80}?)[\"'»]?(?:\s+mean)?[?؟]?$",
    re.I)


def _question(payload: dict) -> str:
    raw = " ".join(str(payload.get("question") or "").split())
    if len(raw) < 2:
        raise ApiError(400, "empty_question", "Ask a question.")
    # Do not silently truncate the learner's words. A question that cannot fit
    # the 300-token interaction is rejected with a shorter-input message.
    if len(raw) > min(config.AI_MAX_QUESTION, 600):
        raise ApiError(413, "question_too_long",
                       "Please ask a shorter question (about 600 characters maximum).")
    flags = prompts.injection_flags(raw)
    return raw, flags


def _context(rows: list[dict], max_chars: int = 650) -> str:
    """Only the top matching records, clipped at a sentence boundary."""
    blocks = []
    per_row = max(160, max_chars // max(1, min(len(rows), 2)))
    for row in rows[:2]:
        content = token_budget.compact_text(row["content"], per_row)
        blocks.append(f"[{row['source']}] {row['title']}\n{content}")
    return token_budget.compact_text("\n\n".join(blocks), max_chars)


def _citations(rows: list[dict]) -> list[dict]:
    return [{"source": r["source"], "title": r["title"], "id": r["id"],
             "score": r.get("score", 0), "version": r.get("version", "")} for r in rows]


def _conversation(mode: str, subject_id: str) -> str:
    conv_id = security.new_id("conv")
    now = iso()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_conversations(id, mode, subject_id, summary, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?)", (conv_id, mode, subject_id, "", now, now))
    return conv_id


def _save_turn(conversation_id: str, question: str, answer: str, citations: list) -> None:
    now = iso()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_messages(id, conversation_id, role, content, citations, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (security.new_id("msg"), conversation_id, "user", question[:2000], "[]", now))
        conn.execute(
            "INSERT INTO ai_messages(id, conversation_id, role, content, citations, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (security.new_id("msg"), conversation_id, "assistant", answer[:8000],
             json.dumps(citations, ensure_ascii=False), now))
        # Short summary, never the whole transcript.
        conn.execute(
            "UPDATE ai_conversations SET summary=?, updated_at=? WHERE id=?",
            (("Q: " + question[:300])[:400], now, conversation_id))


def _model(mode: str, question: str, context: str, facts: dict | None,
           budget: token_budget.InteractionBudget,
           *, max_tokens: int | None = None) -> tuple[str, object]:
    facts_text = json.dumps(facts, ensure_ascii=False, default=str)[:4000] if facts else ""
    messages = prompts.messages(mode, question, context, facts=facts_text)
    completion = budget.complete(
        provider.provider, messages,
        max_tokens=max_tokens or prompts.MAX_OUTPUT.get(mode, 300),
        temperature=0.1)
    return completion.text, completion


def _deterministic_learning(entry: dict) -> str:
    lines = [f"{entry['word']}:"]
    for sense in entry["senses"]:
        lines.append(f"- {sense['definition']} — {sense['persian']}")
    return "\n".join(lines)


def _deterministic_grammar(topic: dict) -> str:
    title = str((topic.get("title") or {}).get("en") or "Grammar")
    lines = [f"{title} ({topic.get('level', '')}):"]
    for row in (topic.get("structure") or [])[:3]:
        text = str((row or {}).get("en") or "").strip()
        if text:
            lines.append("- " + text)
    tip = str((topic.get("tip") or {}).get("en") or "").strip()
    if tip:
        lines.append("Tip: " + tip)
    for row in (topic.get("examples") or [])[:2]:
        text = str((row or {}).get("en") or "").strip()
        if text:
            lines.append("Example: " + text)
    return "\n".join(lines)


def learning_chat(user, payload: dict) -> dict:
    if user["audience"] != "adult":
        raise ApiError(403, "audience_restricted",
                       "The AI learning tutor is available on adult accounts only.")
    if not config.AI_ENABLED:
        raise ApiError(503, "ai_disabled", "Learning intelligence is turned off.")
    question, flags = _question(payload)
    budget = token_budget.InteractionBudget()
    usage.check_budget(user["id"])
    with db.db() as conn:
        sub = conn.execute("SELECT plan, status FROM subscriptions WHERE user_id=?",
                           (user["id"],)).fetchone()
    paid = bool(sub and sub["plan"] != "free" and sub["status"] in ("active", "trialing"))
    flags_map = appdata.effective_flags("web", "1.0.0", user["audience"], user["id"],
                                        subscription_active=paid)
    if flags_map.get("ai_learning") is False:
        raise ApiError(403, "feature_disabled", "Learning intelligence is not enabled for this account.")

    # Deterministic dictionary route: no model call for an exact lookup.
    match = WORD_Q.search(question)
    if match:
        entry = knowledge.lookup_word(match.group(1).strip())
        if entry:
            answer = _deterministic_learning(entry)
            conv = _conversation("learning", user["id"])
            _save_turn(conv, question, answer, [{"source": "senses.json", "title": entry["word"]}])
            budget.local_hits = 1
            return {"mode": "learning", "answer": answer, "ai": False,
                    "route": "dictionary", "citations": [{"source": "senses.json",
                    "title": entry["word"]}], "conversation_id": conv,
                    "injection_flags": flags, "budget": budget.as_dict()}

    # A rule lookup is deterministic and should not spend a model call. If the
    # question contains an injection attempt, keep the guarded model path so
    # the attempt is handled explicitly rather than silently reinterpreted.
    grammar = knowledge.lookup_grammar(question) if not flags else None
    if grammar:
        answer = _deterministic_grammar(grammar)
        conv = _conversation("learning", user["id"])
        _save_turn(conv, question, answer,
                   [{"source": "grammar.json", "title": str((grammar.get("title") or {}).get("en") or "Grammar")}])
        budget.local_hits = 1
        return {"mode": "learning", "answer": answer, "ai": False,
                "route": "grammar", "citations": [{"source": "grammar.json",
                "title": str((grammar.get("title") or {}).get("en") or "Grammar")}],
                "conversation_id": conv, "injection_flags": flags,
                "budget": budget.as_dict()}

    rows = knowledge.search(question, domain=None, audience="adult", limit=3)
    context = _context(rows, max_chars=300)
    citations = _citations(rows)
    budget.local_hits = len(rows)
    conv = _conversation("learning", user["id"])
    if not provider.provider.configured:
        budget.stop("provider_unavailable")
        if rows:
            answer = ("The AI tutor is offline. From the approved knowledge base:\n\n"
                      + rows[0]["content"][:1200])
        else:
            answer = ("The AI tutor is offline and the knowledge base has no matching entry. "
                      "Your offline Fluentify lessons and chatbot still work.")
        _save_turn(conv, question, answer, citations)
        return {"mode": "learning", "answer": answer, "ai": False,
                "route": "knowledge-fallback", "citations": citations,
                "conversation_id": conv, "injection_flags": flags,
                "budget": budget.as_dict()}
    try:
        answer, completion = _model("learning", question, context, None, budget,
                                    max_tokens=prompts.MAX_OUTPUT["learning"])
        usage.record(subject_type="user", subject_id=user["id"], mode="learning",
                     operation="chat", completion=completion, budget=budget)
    except token_budget.BudgetError as exc:
        usage.record(subject_type="user", subject_id=user["id"], mode="learning",
                     operation="chat", success=False, error_code=exc.code, budget=budget)
        if rows:
            answer = ("The token budget cannot fit a model answer. Approved note:\n\n"
                      + rows[0]["content"][:1200])
            _save_turn(conv, question, answer, citations)
            return {"mode": "learning", "answer": answer, "ai": False,
                    "route": "budget-fallback", "citations": citations,
                    "conversation_id": conv, "injection_flags": flags,
                    "budget": budget.as_dict(), "limitation": exc.message}
        raise ApiError(413, "input_budget", exc.message)
    except provider.LlmError as exc:
        budget.stop("provider_" + exc.code)
        usage.record(subject_type="user", subject_id=user["id"], mode="learning",
                     operation="chat", success=False, error_code=exc.code, budget=budget)
        if rows:
            answer = ("The provider is unavailable. Verified knowledge:\n\n"
                      + rows[0]["content"][:1200])
            _save_turn(conv, question, answer, citations)
            return {"mode": "learning", "answer": answer, "ai": False,
                    "route": "knowledge-fallback", "citations": citations,
                    "conversation_id": conv, "injection_flags": flags,
                    "provider_error": exc.code, "budget": budget.as_dict()}
        raise ApiError(503, "ai_unavailable", "The AI provider is unavailable. Try again later.")
    _save_turn(conv, question, answer, citations)
    return {"mode": "learning", "answer": answer, "ai": True, "route": "llm",
            "citations": citations, "conversation_id": conv,
            "prompt_version": prompts.VERSIONS["learning"], "injection_flags": flags,
            "budget": budget.as_dict()}


def _fact(principal, name: str, args: dict | None = None) -> dict | None:
    try:
        return {"tool": name, "data": tools.run(name, principal, args or {}, "admin")}
    except ApiError as exc:
        if exc.code in ("tool_denied", "forbidden"):
            return None
        return {"tool": name, "error": exc.message}


def _admin_facts(principal, question: str) -> tuple[dict, str]:
    low = question.lower()
    facts = {}
    mode = "admin"
    if any(word in low for word in ("expire", "expiring", "renew", "seven days", "7 days")):
        days = 7
        number = re.search(r"(\d+)\s*(day|روز)", low)
        if number:
            days = max(1, min(int(number.group(1)), 90))
        facts["expiring"] = _fact(principal, "get_expiring_subscriptions", {"days": days})
    if any(word in low for word in ("suspicious", "security", "alert", "fraud", "attack",
                                    "failed login", "failed sign")):
        mode = "security"
        security_intel.detect()
        facts["alerts"] = _fact(principal, "get_security_alerts", {"status": "open"})
        facts["failed_logins"] = _fact(principal, "get_failed_login_summary", {})
    if any(word in low for word in ("subscription", "plan", "entitlement", "renewal")):
        facts["subscriptions"] = _fact(principal, "get_subscription_summary", {})
    if any(word in low for word in ("payment", "transaction", "refund", "charge")):
        facts["payments"] = _fact(principal, "get_payment_history", {"limit": 20})
        facts["payment_status"] = _fact(principal, "get_payment_verification_status", {})
    if any(word in low for word in ("release", "version", "update", "apk")):
        facts["releases"] = _fact(principal, "get_release_information", {})
    if any(word in low for word in ("content", "package", "lesson update")):
        facts["content"] = _fact(principal, "get_content_update_status", {})
    if any(word in low for word in ("flag", "feature", "rollout")):
        facts["flags"] = _fact(principal, "get_feature_flag_status", {})
    if any(word in low for word in ("audit", "admin action", "who changed")):
        facts["audit"] = _fact(principal, "get_audit_logs", {"limit": 20})
    # A named or quoted account is looked up explicitly.
    handle = re.search(r"(?:@|\buser\s+|\baccount\s+)[\"'«]?([A-Za-z0-9._-]{3,32})",
                       question, re.I)
    stop = {"the", "for", "this", "that", "and", "with", "from", "current",
            "state", "status", "summary", "subscription", "subscriptions", "active",
            "suspended", "all", "any", "please", "show", "give"}
    if handle and handle.group(1).lower() not in stop:
        facts["accounts"] = _fact(principal, "search_user_accounts",
                                  {"query": handle.group(1)})
    if not any(key in facts for key in ("expiring", "alerts", "payments", "releases",
                                        "content", "flags", "accounts", "audit",
                                        "subscriptions")):
        facts["dashboard"] = _fact(principal, "get_admin_dashboard_summary", {})
        facts["health"] = _fact(principal, "get_application_health", {})
    return {k: v for k, v in facts.items() if v}, mode


def _deterministic_admin(facts: dict, question: str) -> str:
    lines = []
    if "expiring" in facts and isinstance(facts["expiring"].get("data"), dict):
        data = facts["expiring"]["data"]
        lines.append(f"Verified: {data['count']} subscription(s) expire in the next "
                     f"{data['window_days']} day(s).")
        for item in data["subscriptions"][:8]:
            lines.append(f"- @{item['username']} ({item['plan']}/{item['status']}) "
                         f"ends {item['expires_at']} — {item['remaining_days']} days remaining.")
    if "alerts" in facts and isinstance(facts["alerts"].get("data"), dict):
        alerts = facts["alerts"]["data"]["alerts"]
        lines.append(f"Verified: {len(alerts)} open security alert(s).")
        for alert in alerts[:6]:
            lines.append(f"- {alert['severity'].upper()} risk {alert['risk']}: {alert['category']}"
                         f" ({alert['created_at']})")
    if "subscriptions" in facts and isinstance(facts["subscriptions"].get("data"), dict):
        data = facts["subscriptions"]["data"]
        lines.append(f"Verified: {data.get('entitled', 0)} entitled subscription(s); "
                     f"{data.get('expiring_7_days', 0)} expire within 7 days.")
        for row in data.get("by_plan_status", [])[:8]:
            lines.append(f"- {row['plan']}/{row['status']}: {row['n']}")
    if "dashboard" in facts and isinstance(facts["dashboard"].get("data"), dict):
        data = facts["dashboard"]["data"]
        users = data.get("users", {})
        lines.append(f"Verified: {users.get('total', 0)} account(s), "
                     f"{users.get('active', 0)} active, {users.get('suspended', 0)} suspended; "
                     f"{data.get('sessions_open', 0)} open session(s).")
    if not lines:
        lines.append("Verified backend facts are below; the AI explanation is unavailable.")
    lines.append("The language model is unavailable, so this is the backend report only.")
    return "\n".join(lines)


def admin_chat(principal: dict, payload: dict) -> dict:
    from .. import admin as admin_service
    admin_service.require(principal, "dashboard.read")
    question, flags = _question(payload)
    budget = token_budget.InteractionBudget()
    usage.check_budget(principal["id"], limit_per_hour=120)
    facts, mode = _admin_facts(principal, question)
    budget.local_hits = len(facts)
    conv = _conversation(mode, principal["id"])
    if not provider.provider.configured:
        budget.stop("provider_unavailable")
        answer = _deterministic_admin(facts, question)
        _save_turn(conv, question, answer, [])
        return {"mode": mode, "answer": answer, "ai": False, "facts": facts,
                "route": "deterministic-fallback", "conversation_id": conv,
                "injection_flags": flags, "budget": budget.as_dict(),
                "note": "Read-only. No action was taken."}
    context = _context(knowledge.search(question, domain="application", limit=2),
                       max_chars=180)
    try:
        answer, completion = _model(mode, question, context, facts, budget,
                                    max_tokens=prompts.MAX_OUTPUT.get(mode, 300))
        usage.record(subject_type="admin", subject_id=principal["id"], mode=mode,
                     operation="chat", completion=completion, budget=budget,
                     tool_calls=len(facts))
    except (provider.LlmError, token_budget.BudgetError) as exc:
        budget.stop("provider_" + exc.code if isinstance(exc, provider.LlmError) else exc.code)
        usage.record(subject_type="admin", subject_id=principal["id"], mode=mode,
                     operation="chat", success=False, error_code=exc.code,
                     tool_calls=len(facts), budget=budget)
        answer = _deterministic_admin(facts, question)
        _save_turn(conv, question, answer, [])
        return {"mode": mode, "answer": answer, "ai": False, "facts": facts,
                "route": "deterministic-fallback", "conversation_id": conv,
                "injection_flags": flags, "provider_error": exc.code,
                "budget": budget.as_dict(),
                "note": "Read-only. No action was taken."}
    citations = [{"source": item["data"].get("source", item["tool"]),
                  "tool": item["tool"], "at": item["data"].get("at", "")}
                 for item in facts.values()
                 if isinstance(item, dict) and isinstance(item.get("data"), dict)]
    _save_turn(conv, question, answer, citations)
    return {"mode": mode, "answer": answer, "ai": True, "facts": facts,
            "route": "llm", "citations": citations, "conversation_id": conv,
            "prompt_version": prompts.VERSIONS.get(mode),
            "injection_flags": flags, "budget": budget.as_dict(),
            "note": "Read-only. Prepare any change as an action and confirm it separately."}


def developer_chat(principal: dict, payload: dict) -> dict:
    from .. import admin as admin_service
    admin_service.require(principal, "admins.write")
    if config.is_production():
        raise ApiError(403, "mode_restricted",
                       "Developer Intelligence is disabled in production.")
    question, flags = _question(payload)
    budget = token_budget.InteractionBudget()
    usage.check_budget(principal["id"], limit_per_hour=120)
    rows = knowledge.search(question, domain="code", limit=2)
    context = _context(rows, max_chars=300)
    budget.local_hits = len(rows)
    if not provider.provider.configured:
        budget.stop("provider_unavailable")
        return {"mode": "developer", "ai": False, "answer": context or
                "No indexed code documentation matches.", "citations": _citations(rows),
                "injection_flags": flags, "budget": budget.as_dict()}
    try:
        answer, completion = _model("developer", question, context, None, budget,
                                    max_tokens=prompts.MAX_OUTPUT["developer"])
    except (provider.LlmError, token_budget.BudgetError) as exc:
        budget.stop("provider_" + exc.code if isinstance(exc, provider.LlmError) else exc.code)
        usage.record(subject_type="admin", subject_id=principal["id"], mode="developer",
                     operation="chat", success=False, error_code=exc.code, budget=budget)
        return {"mode": "developer", "ai": False,
                "answer": context or "No indexed code documentation matches.",
                "citations": _citations(rows), "injection_flags": flags,
                "budget": budget.as_dict(), "provider_error": exc.code}
    usage.record(subject_type="admin", subject_id=principal["id"], mode="developer",
                 operation="chat", completion=completion, budget=budget)
    conv = _conversation("developer", principal["id"])
    _save_turn(conv, question, answer, _citations(rows))
    return {"mode": "developer", "ai": True, "answer": answer,
            "citations": _citations(rows), "conversation_id": conv,
            "injection_flags": flags, "budget": budget.as_dict()}


def reports(principal: dict) -> dict:
    from .. import admin as admin_service
    admin_service.require(principal, "dashboard.read")
    detected = security_intel.detect()
    alerts = security_intel.list_alerts("open", 10)
    facts = {
        "dashboard": _fact(principal, "get_admin_dashboard_summary"),
        "expiring": _fact(principal, "get_expiring_subscriptions", {"days": 7}),
        "payments": _fact(principal, "get_payment_verification_status"),
        "content": _fact(principal, "get_content_update_status"),
        "releases": _fact(principal, "get_release_information"),
        "health": _fact(principal, "get_application_health"),
    }
    return {"generated_at": iso(), "alerts": alerts, "detection": detected,
            "facts": {k: v for k, v in facts.items() if v},
            "usage": usage.summary(7), "knowledge": knowledge.stats()}
