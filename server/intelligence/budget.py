"""Per-interaction hard token budget.

One user interaction owns one Budget. Every model call must go through
``complete()``, so a second internal call sees the first call's actual usage
and cannot reset the ceiling.

ArvanCloud's AIaaS contract exposes usage but no tokenizer endpoint. The
preflight estimate is deliberately conservative (UTF-8 bytes / 3.8 plus
non-ASCII allowance and chat-template overhead); provider-reported
``prompt_tokens``/``completion_tokens`` are authoritative after each call and
the discrepancy is recorded. The estimate is a guard, not a claim of exact
tokenization.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .. import security

MAX_INPUT_TOKENS = 300
MAX_OUTPUT_TOKENS = 300
# The estimator already carries a margin over observed English token density;
# provider usage is checked after the call and any overshoot is withheld.
PREFLIGHT_INPUT_CEILING = 300


class BudgetError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def estimate_text(text: str) -> int:
    if not text:
        return 0
    raw = str(text)
    encoded = len(raw.encode("utf-8"))
    non_ascii = sum(1 for ch in raw if ord(ch) > 127)
    # English natural language is typically ~4 bytes/token; 3.8 is a small
    # margin. Non-ASCII scripts often approach one token per character, hence
    # the explicit allowance rather than relying on a character count.
    return math.ceil(encoded / 3.8) + math.ceil(non_ascii / 2) + 2


def estimate_messages(messages: list[dict]) -> int:
    total = 20  # chat template / role separators
    for message in messages or []:
        total += estimate_text(str(message.get("content") or "")) + 4
    # JSON schema/punctuation confirms at slightly above the natural-language
    # density; this margin keeps the preflight conservative without wasting
    # the 300-token ceiling.
    return math.ceil(total * 1.08)


@dataclass
class InteractionBudget:
    interaction_id: str = field(default_factory=lambda: security.new_id("int"))
    max_input: int = MAX_INPUT_TOKENS
    max_output: int = MAX_OUTPUT_TOKENS
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    input_estimate: int = 0
    output_estimate: int = 0
    violations: list[str] = field(default_factory=list)
    fallback_reason: str = ""
    local_hits: int = 0
    provider_estimated_only: int = 0
    # A caller with a different contract (the study plan spends one 500-token
    # operation end to end) sets these; the defaults keep every existing
    # interaction exactly as it was.
    ceiling: int = 0          # 0 = the module's preflight input ceiling
    max_total: int = 0        # 0 = no combined input+output ceiling

    @property
    def preflight_ceiling(self) -> int:
        return self.ceiling or PREFLIGHT_INPUT_CEILING

    @property
    def input_remaining(self) -> int:
        return max(0, self.max_input - self.input_tokens)

    @property
    def output_remaining(self) -> int:
        return max(0, self.max_output - self.output_tokens)

    def preview(self, messages: list[dict]) -> int:
        return estimate_messages(messages)

    def can_call(self, messages: list[dict], max_tokens: int = 0) -> bool:
        estimate = self.preview(messages)
        return (self.calls < 1
                and estimate <= self.preflight_ceiling
                and estimate <= self.input_remaining
                and min(int(max_tokens or self.max_output), self.output_remaining) > 0)

    def complete(self, client, messages: list[dict], *, max_tokens: int,
                 temperature: float = 0.1, json_mode: bool = False,
                 no_thinking: bool = False):
        """Send one guarded call and accumulate actual provider usage."""
        if self.calls >= 1:
            self.fallback_reason = "call_limit"
            raise BudgetError(
                "call_limit",
                "One interaction is limited to one model call; no further call was made.")
        estimate = self.preview(messages)
        if estimate > self.preflight_ceiling or estimate > self.input_remaining:
            self.fallback_reason = "input_budget"
            raise BudgetError(
                "input_budget_exceeded",
                f"Input needs about {estimate} tokens; only {self.input_remaining} of "
                f"{self.max_input} remain for this interaction.")
        allowed = min(int(max_tokens), self.output_remaining)
        if allowed <= 0:
            self.fallback_reason = "output_budget"
            raise BudgetError("output_budget_exceeded",
                              "The output token budget for this interaction is exhausted.")
        before_in, before_out = self.input_tokens, self.output_tokens
        try:
            # Only passed on when it is asked for, so a client written against
            # the older signature keeps working untouched.
            call = {"max_tokens": allowed, "temperature": temperature,
                    "json_mode": json_mode, "retries": 0}
            if no_thinking:
                call["no_thinking"] = True
            completion = client.complete(messages, **call)
        except Exception as exc:
            # A failed completion may still have consumed provider tokens.
            self.calls += 1
            self.input_tokens += int(getattr(exc, "input_tokens", 0) or 0)
            self.output_tokens += int(getattr(exc, "output_tokens", 0) or 0)
            self.input_estimate += estimate
            if self.input_tokens > self.max_input or self.output_tokens > self.max_output:
                self.violations.append("provider_error_over_budget")
            raise
        actual_in = int(getattr(completion, "input_tokens", 0) or 0)
        actual_out = int(getattr(completion, "output_tokens", 0) or 0)
        if not actual_in:
            actual_in = estimate
            self.provider_estimated_only += 1
        if not actual_out:
            actual_out = estimate_text(getattr(completion, "text", ""))
            self.provider_estimated_only += 1
        self.calls += 1
        self.input_tokens += actual_in
        self.output_tokens += actual_out
        self.input_estimate += estimate
        self.output_estimate += estimate_text(getattr(completion, "text", ""))
        if self.input_tokens > self.max_input:
            self.violations.append(f"input:{before_in}+{actual_in}>{self.max_input}")
        if self.output_tokens > self.max_output:
            self.violations.append(f"output:{before_out}+{actual_out}>{self.max_output}")
        if self.max_total and self.input_tokens + self.output_tokens > self.max_total:
            self.violations.append(
                f"total:{self.input_tokens}+{self.output_tokens}>{self.max_total}")
        if self.violations:
            self.fallback_reason = "provider_over_budget"
            raise BudgetError("provider_over_budget",
                              "The provider reported usage above the interaction budget; "
                              "the response was withheld.")
        return completion

    def stop(self, reason: str) -> None:
        self.fallback_reason = reason

    def as_dict(self) -> dict:
        return {
            "interaction_id": self.interaction_id,
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "input_limit": self.max_input,
            "output_limit": self.max_output,
            "total_limit": self.max_total,
            "total_tokens": self.input_tokens + self.output_tokens,
            "input_remaining": self.input_remaining,
            "output_remaining": self.output_remaining,
            "input_estimate": self.input_estimate,
            "output_estimate": self.output_estimate,
            "input_discrepancy": self.input_tokens - self.input_estimate,
            "output_discrepancy": self.output_tokens - self.output_estimate,
            "local_hits": self.local_hits,
            "fallback_reason": self.fallback_reason,
            "violations": list(self.violations),
            "provider_estimated_only": self.provider_estimated_only,
        }


def compact_text(text: str, max_chars: int) -> str:
    """Trim at a sentence/newline boundary without silently cutting a word."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    boundary = max(cut.rfind(". "), cut.rfind("; "), cut.rfind("\n"))
    if boundary >= max_chars // 2:
        cut = cut[:boundary + 1]
    else:
        cut = cut[:max_chars].rsplit(" ", 1)[0]
    return cut.rstrip() + " …"
