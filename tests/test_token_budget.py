"""Hard 300-input/300-output interaction budget tests (no API credit)."""

from __future__ import annotations

import unittest

from server.intelligence import budget, provider


class FakeClient:
    configured = True

    def __init__(self, input_tokens=100, output_tokens=20, text="ok"):
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.text = text
        self.calls = []

    def complete(self, messages, max_tokens=300, temperature=0.1, json_mode=False,
                 retries=1):
        self.calls.append({"messages": messages, "max_tokens": max_tokens})
        return provider.Completion(text=self.text, model="DeepSeek-V4-Flash",
                                   input_tokens=self.input_tokens,
                                   output_tokens=self.output_tokens,
                                   latency_ms=1)


class BudgetTests(unittest.TestCase):
    def test_rejects_input_above_the_interaction_limit(self):
        client = FakeClient()
        b = budget.InteractionBudget()
        messages = [{"role": "user", "content": "word " * 400}]
        self.assertFalse(b.can_call(messages, 300))
        with self.assertRaises(budget.BudgetError) as caught:
            b.complete(client, messages, max_tokens=300)
        self.assertEqual(caught.exception.code, "input_budget_exceeded")
        self.assertEqual(client.calls, [])

    def test_clamps_output_and_accumulates_provider_usage(self):
        client = FakeClient(input_tokens=120, output_tokens=20)
        b = budget.InteractionBudget()
        completion = b.complete(client, [{"role": "user", "content": "hi"}],
                                max_tokens=1000)
        self.assertEqual(client.calls[0]["max_tokens"], 300)
        self.assertEqual((b.calls, b.input_tokens, b.output_tokens), (1, 120, 20))
        self.assertEqual(b.output_remaining, 280)
        self.assertEqual(completion.text, "ok")
        self.assertTrue(b.as_dict()["interaction_id"])

    def test_a_second_internal_call_cannot_reset_or_bypass_the_budget(self):
        client = FakeClient()
        b = budget.InteractionBudget()
        b.complete(client, [{"role": "user", "content": "hi"}], max_tokens=100)
        with self.assertRaises(budget.BudgetError) as caught:
            b.complete(client, [{"role": "user", "content": "again"}], max_tokens=100)
        self.assertEqual(caught.exception.code, "call_limit")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(b.calls, 1)

    def test_provider_reported_overspend_is_withheld(self):
        client = FakeClient(input_tokens=301, output_tokens=10)
        b = budget.InteractionBudget()
        with self.assertRaises(budget.BudgetError) as caught:
            b.complete(client, [{"role": "user", "content": "hi"}], max_tokens=10)
        self.assertEqual(caught.exception.code, "provider_over_budget")
        self.assertTrue(b.violations)
        self.assertEqual(b.fallback_reason, "provider_over_budget")

    def test_estimator_has_margin_over_observed_english_system_prompt(self):
        # A live B1 evaluator call reported 596 input tokens for a 6,899-byte
        # serialized prompt (0.29 tokens/word and 0.086 tokens/byte here).
        text = ("The present perfect links a past action to now. I have lived "
                "here for five years and have never visited Rome.")
        self.assertGreater(budget.estimate_text(text), 0)
        self.assertGreater(budget.estimate_messages(
            [{"role": "system", "content": "x" * 580},
             {"role": "user", "content": "y" * 620}]), 300)
