"""The subscription access model: tiers, previews and the chat token bucket.

Everything runs against an isolated database, so the project's own data is
never touched and no model credit is spent (chat tokens here are counted, not
generated).

    python3 -m unittest tests.test_entitlement
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

PRELOADED = "server" in sys.modules
TMP = Path(tempfile.mkdtemp(prefix="fluentify-entitlement-test-"))
os.environ.setdefault("FLUENTIFY_VAR", str(TMP))
os.environ.setdefault("FLUENTIFY_DB", str(TMP / "test.sqlite3"))
os.environ.setdefault("FLUENTIFY_SECRET", "test-secret-that-is-long-enough-for-hmac-111")
os.environ.setdefault("FLUENTIFY_ENV", "development")
os.environ.setdefault("FLUENTIFY_CONTENT_DIR", str(TMP / "content"))
os.environ["FLUENTIFY_NO_DOTENV"] = "1"

from server import auth, db, entitlement  # noqa: E402
from tests import dbutil  # noqa: E402


def tearDownModule():
    dbutil.cleanup()
    if not PRELOADED:
        shutil.rmtree(TMP, ignore_errors=True)


PASSWORD = "Strong-Pass1!"


def make_user(username: str) -> dict:
    with db.db() as conn:
        row = auth.register({"name": "Access Tester", "username": username,
                             "email": username + "@test.local",
                             "password": PASSWORD, "age": 30})
    return {"id": row["user"]["id"], "username": username}


def set_plan(user_id: str, plan: str, status: str = "active", end=None) -> None:
    with db.db() as conn:
        conn.execute(
            "INSERT INTO subscriptions(user_id, plan, status, current_period_end, updated_at) "
            "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET plan=excluded.plan,"
            " status=excluded.status, current_period_end=excluded.current_period_end",
            (user_id, plan, status, end, auth.iso()))


class Tiers(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("entitlement-tiers")
        db.migrate()

    def test_a_new_account_is_free(self):
        user = make_user("tier-free")
        with db.db() as conn:
            self.assertEqual(entitlement.tier_for(conn, user), "free")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "free")
        self.assertEqual(snap["chat"]["allowance"], 5)

    def test_an_active_paid_plan_is_premium(self):
        user = make_user("tier-paid")
        set_plan(user["id"], "premium")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "premium")
        self.assertEqual(snap["chat"]["allowance"], 25)

    def test_a_free_plan_is_not_premium(self):
        user = make_user("tier-freeplan")
        set_plan(user["id"], "free", "active")
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")

    def test_a_canceled_or_past_due_plan_is_free(self):
        for i, status in enumerate(("canceled", "past_due")):
            user = make_user(f"tier-{status}-{i}")
            set_plan(user["id"], "premium", status)
            self.assertEqual(entitlement.snapshot(user)["tier"], "free", status)

    def test_an_expired_period_is_free(self):
        user = make_user("tier-expired")
        set_plan(user["id"], "premium", "active", "2020-01-01T00:00:00Z")
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")

    def test_a_future_period_is_premium(self):
        user = make_user("tier-future")
        set_plan(user["id"], "premium", "active", "2099-01-01T00:00:00Z")
        self.assertEqual(entitlement.snapshot(user)["tier"], "premium")

    def test_a_developer_grant_bypasses_the_plan(self):
        user = make_user("tier-dev")
        entitlement.set_developer_grant({"id": "adm-test", "email": "a@test.local"},
                                        user["id"], True)
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "developer")
        self.assertTrue(snap["developer"])
        self.assertTrue(snap["premium"])
        self.assertEqual(snap["sections"]["books"], "open")
        self.assertEqual(snap["chat"]["allowance"], 25)
        entitlement.set_developer_grant({"id": "adm-test", "email": "a@test.local"},
                                        user["id"], False)
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")

    def test_the_grant_is_by_account_not_by_name(self):
        first = make_user("tier-same-name")
        second = make_user("tier-same-name-2")
        entitlement.set_developer_grant({"id": "adm-test", "email": "a@test.local"},
                                        first["id"], True)
        self.assertEqual(entitlement.snapshot(first)["tier"], "developer")
        self.assertEqual(entitlement.snapshot(second)["tier"], "free")

    def test_an_unknown_account_is_free(self):
        self.assertEqual(entitlement.snapshot(None)["tier"], "free")


class Sections(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("entitlement-sections")
        db.migrate()

    def test_the_five_free_sections_are_open_to_free_accounts(self):
        for section in ("home", "review", "today", "account", "analyze"):
            self.assertEqual(entitlement.section_access("free", section), "open", section)

    def test_level_and_books_are_open_for_free_accounts_for_now(self):
        # Only Vocabulary is gated; every other section is restored to open.
        self.assertEqual(entitlement.section_access("free", "level"), "open")
        self.assertEqual(entitlement.section_access("free", "books"), "open")

    def test_vocabulary_grammar_and_listen_are_limited_for_free_accounts(self):
        self.assertEqual(entitlement.section_access("free", "vocabulary"), "limited")
        self.assertEqual(entitlement.section_access("free", "grammar"), "limited")
        self.assertEqual(entitlement.section_access("free", "listening"), "limited")
        for section in ("say", "reading", "stories", "path"):
            self.assertEqual(entitlement.section_access("free", section), "open", section)

    def test_premium_opens_every_section(self):
        for section in ("level", "books", "vocabulary", "path", "home"):
            self.assertEqual(entitlement.section_access("premium", section), "open")
            self.assertEqual(entitlement.section_access("developer", section), "open")

    def test_require_section_refuses_only_a_section_the_policy_locks(self):
        # The policy locks nothing today, so require_section refuses nothing.
        # It stays as the one guard for the day a section is locked again.
        user = make_user("sections-free")
        with db.db() as conn:
            entitlement.require_section(conn, user, "books")

    def test_require_section_allows_a_limited_one(self):
        user = make_user("sections-limited")
        with db.db() as conn:
            entitlement.require_section(conn, user, "vocabulary")


class VocabularyLocks(unittest.TestCase):
    def test_free_opens_first_two_in_each_group(self):
        groups = [[
            {"id": "a"}, {"id": "b"}, {"id": "c"},
        ], [
            {"id": "d"}, {"id": "e"}, {"id": "f"}, {"id": "g"},
        ], [{"id": "h"}]]
        opened = entitlement.vocabulary_open_by_group(groups, "free")
        self.assertEqual(opened, {"a", "b", "d", "e", "h"})

    def test_flat_old_call_opens_first_two_only(self):
        opened = entitlement.vocabulary_open_ids(["a", "b", "c", "d"], "free")
        self.assertEqual(opened, {"a", "b"})

    def test_premium_and_developer_open_everything(self):
        groups = [[{"id": "a"}, {"id": "b"}, {"id": "c"}]]
        for tier in ("premium", "developer"):
            self.assertEqual(entitlement.vocabulary_open_by_group(groups, tier), {"a", "b", "c"}, tier)

    def test_grammar_first_two_per_level(self):
        topics = [
            {"id": "a1", "level": "A1"}, {"id": "a2", "level": "A1"},
            {"id": "a3", "level": "A1"}, {"id": "b1", "level": "B1"},
            {"id": "b2", "level": "B1"}, {"id": "b3", "level": "B1"},
        ]
        self.assertEqual(entitlement.grammar_open_ids(topics, "free"), {"a1", "a2", "b1", "b2"})
        self.assertTrue(entitlement.is_first_two_locked(topics[2], topics, "free"))
        self.assertFalse(entitlement.is_first_two_locked(topics[2], topics, "premium"))

    def test_overlap_domain_must_be_first_two_everywhere(self):
        # `food` is first in its own Collection but seventh in another:
        # it must stay locked in both, so neither Collection shows more
        # than two open domains.
        cols = [
            {"id": "food-shop", "domains": ["food", "fruits", "veg"]},
            {"id": "shopping", "domains": ["clothes", "shoes", "hats", "bags", "toys", "books", "food"]},
            {"id": "daily", "domains": ["home", "family", "time"]},
        ]
        opened = entitlement.vocabulary_open_with_overlap(cols, "free")
        self.assertNotIn("food", opened)
        self.assertEqual(opened, {"fruits", "clothes", "shoes", "home", "family"})
        for col in cols:
            self.assertLessEqual(len([d for d in col["domains"] if d in opened]), 2)

    def test_overlap_domain_in_no_collection_never_opens(self):
        cols = [{"id": "c", "domains": ["a", "b", "c"]}]
        self.assertNotIn("orphan", entitlement.vocabulary_open_with_overlap(cols, "free"))

    def test_overlap_premium_opens_everything(self):
        cols = [{"id": "c1", "domains": ["a", "b", "c"]},
                {"id": "c2", "domains": ["c", "d"]}]
        for tier in ("premium", "developer"):
            self.assertEqual(entitlement.vocabulary_open_with_overlap(cols, tier),
                             {"a", "b", "c", "d"}, tier)


class Previews(unittest.TestCase):
    def test_the_preview_is_one_fifth(self):
        self.assertEqual(entitlement.preview_count(50), 10)
        self.assertEqual(entitlement.preview_count(10), 2)
        self.assertEqual(entitlement.preview_count(5), 1)
        self.assertEqual(entitlement.preview_count(3), 1)

    def test_an_empty_set_has_no_preview(self):
        self.assertEqual(entitlement.preview_count(0), 0)
        self.assertEqual(entitlement.preview_indices(0), [])

    def test_the_preview_reaches_the_end_of_the_list(self):
        total = 50
        picked = entitlement.preview_indices(total)
        self.assertEqual(len(picked), 10)
        self.assertEqual(picked[0], 0)
        self.assertGreater(picked[-1], total * 0.6)
        self.assertEqual(len(set(picked)), len(picked))

    def test_the_preview_never_changes_between_calls(self):
        self.assertEqual(entitlement.preview_indices(32),
                         entitlement.preview_indices(32))

    def test_a_tiny_section_still_gives_one_item(self):
        self.assertEqual(entitlement.preview_indices(1), [0])
        self.assertEqual(entitlement.preview_indices(2), [0])


class ChatTokens(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("entitlement-chat")
        db.migrate()

    def test_a_free_account_gets_five_and_no_more(self):
        owner = "user:chat-free"
        for i in range(5):
            self.assertIsNotNone(entitlement.reserve_chat(owner, 5), i)
        self.assertIsNone(entitlement.reserve_chat(owner, 5))
        quota = entitlement.chat_quota(owner, 5)
        self.assertEqual(quota["used"], 5)
        self.assertEqual(quota["remaining"], 0)
        self.assertTrue(quota["exhausted"])

    def test_a_premium_account_gets_twenty_five(self):
        owner = "user:chat-premium"
        for i in range(25):
            self.assertIsNotNone(entitlement.reserve_chat(owner, 25), i)
        self.assertIsNone(entitlement.reserve_chat(owner, 25))

    def test_a_refund_returns_one_token(self):
        owner = "user:chat-refund"
        entitlement.reserve_chat(owner, 5)
        entitlement.refund_chat(owner)
        self.assertEqual(entitlement.chat_quota(owner, 5)["used"], 0)

    def test_a_refund_cannot_go_below_zero(self):
        owner = "user:chat-refund-floor"
        entitlement.refund_chat(owner)
        self.assertEqual(entitlement.chat_quota(owner, 5)["used"], 0)

    def test_two_owners_do_not_share_a_bucket(self):
        entitlement.reserve_chat("user:chat-a", 5)
        self.assertEqual(entitlement.chat_quota("user:chat-b", 5)["used"], 0)

    def test_concurrent_requests_cannot_spend_more_than_five(self):
        owner = "user:chat-race"
        outcomes = []
        lock = threading.Lock()

        def spend():
            result = entitlement.reserve_chat(owner, 5)
            with lock:
                outcomes.append(result is not None)

        threads = [threading.Thread(target=spend) for _ in range(16)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(1 for ok in outcomes if ok), 5, outcomes)
        self.assertEqual(entitlement.chat_quota(owner, 5)["used"], 5)


class Market(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("entitlement-market")
        db.migrate()

    def test_pack_prices_are_the_published_ones(self):
        packs = {p["tokens"]: p["price_toman"] for p in entitlement.TOKEN_PACKS}
        self.assertEqual(packs, {25: 20000, 50: 38000, 100: 75000, 500: 350000, 1000: 670000})

    def test_bought_tokens_extend_chat_after_daily(self):
        owner = "user:market-test"
        self.assertEqual(entitlement.grant_tokens(owner, 3), 3)
        for _ in range(5):
            self.assertIsNotNone(entitlement.reserve_chat(owner, 5))
        # daily 5 spent; bought tokens now serve
        r = entitlement.reserve_chat(owner, 5)
        self.assertIsNotNone(r)
        self.assertTrue(r.get("_bought_used"))
        self.assertEqual(entitlement.chat_quota(owner, 5)["bought"], 2)
        entitlement.refund_chat(owner, True, r.get("_bought_grant"))
        self.assertEqual(entitlement.chat_quota(owner, 5)["bought"], 3)

    def test_subscription_plans_are_the_published_ones(self):
        plans = {p["days"]: p["price_toman"] for p in entitlement.SUBSCRIPTION_PLANS}
        self.assertEqual(plans, {30: 250000, 90: 730000, 180: 1400000, 365: 2400000})
        catalog = entitlement.market_catalog()
        self.assertEqual([p["days"] for p in catalog["subscriptions"]], [30, 90, 180, 365])

    def test_subscription_order_uses_the_server_price(self):
        user = make_user("market-sub-order")
        with db.db() as conn:
            o = entitlement.create_purchase_order(conn, user, "subscription", 0)
        self.assertEqual(o["price_toman"], entitlement.SUBSCRIPTION_PRICE_TOMAN)
        self.assertEqual(o["price_toman"], 250000)
        self.assertEqual(o["subscription_days"], 30)
        self.assertEqual(o["status"], "pending_payment")
        # an order by itself never grants: still free, no bought tokens
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")
        self.assertEqual(entitlement.snapshot(user)["chat"]["bought"], 0)

    def test_each_subscription_plan_order_stores_its_days(self):
        user = make_user("market-sub-plans")
        for days, price in ((30, 250000), (90, 730000), (180, 1400000), (365, 2400000)):
            with db.db() as conn:
                o = entitlement.create_purchase_order(conn, user, "subscription", 0, days)
            self.assertEqual((o["subscription_days"], o["price_toman"]), (days, price), days)
            self.assertEqual(entitlement.snapshot(user)["tier"], "free", days)

    def test_a_verified_one_year_plan_gives_one_year(self):
        user = make_user("market-sub-year")
        with db.db() as conn:
            o = entitlement.create_purchase_order(conn, user, "subscription", 0, 365)
            entitlement.set_order_provider(conn, o["id"], "track-year")
        with self.assertRaises(Exception):
            with db.db() as conn:
                entitlement.complete_paid_order(conn, o["id"], "track-year", 2500000)
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")
        with db.db() as conn:
            done = entitlement.complete_paid_order(conn, o["id"], "track-year", 2400000 * 10)
        self.assertEqual(done["status"], "paid")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "premium")
        end = entitlement.parse_iso(snap["expires_at"])
        self.assertTrue(end and end.year >= 2027, snap["expires_at"])

    def test_only_a_verified_completion_grants(self):
        user = make_user("market-paid")
        owner = "user:" + user["id"]
        with db.db() as conn:
            o = entitlement.create_purchase_order(conn, user, "token_pack", 50)
        with db.db() as conn:
            saved = entitlement.set_order_provider(conn, o["id"], "track-123")
        self.assertEqual(saved["status"], "pending_payment")
        self.assertEqual(saved["price_toman"], 38000)
        # wrong trackId: no grant
        with self.assertRaises(Exception):
            with db.db() as conn:
                entitlement.complete_paid_order(conn, o["id"], "other-track", 380000)
        # wrong amount: no grant
        with self.assertRaises(Exception):
            with db.db() as conn:
                entitlement.complete_paid_order(conn, o["id"], "track-123", 1)
        with db.db() as conn:
            self.assertEqual(entitlement.bought_balance(conn, owner), 0)
        # verified amount + trackId: grants once
        with db.db() as conn:
            done = entitlement.complete_paid_order(conn, o["id"], "track-123", 380000)
        self.assertEqual(done["status"], "paid")
        with db.db() as conn:
            self.assertEqual(entitlement.bought_balance(conn, owner), 50)
        # repeat: returns paid, grants nothing more
        with db.db() as conn:
            again = entitlement.complete_paid_order(conn, o["id"], "track-123", 380000)
        self.assertEqual(again["status"], "paid")
        with db.db() as conn:
            self.assertEqual(entitlement.bought_balance(conn, owner), 50)

    def test_paid_subscription_opens_premium(self):
        user = make_user("market-sub-paid")
        with db.db() as conn:
            o = entitlement.create_purchase_order(conn, user, "subscription", 0)
            entitlement.set_order_provider(conn, o["id"], "track-sub")
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")
        with db.db() as conn:
            done = entitlement.complete_paid_order(
                conn, o["id"], "track-sub", entitlement.SUBSCRIPTION_PRICE_TOMAN * 10)
        self.assertEqual(done["status"], "paid")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "premium")
        self.assertEqual(snap["chat"]["daily_allowance"], 25)

    def test_order_uses_server_price_not_client(self):
        user = make_user("market-order")
        with db.db() as conn:
            o = entitlement.create_purchase_order(conn, user, "token_pack", 100)
        self.assertEqual(o["price_toman"], 75000)
        self.assertEqual(o["status"], "pending_payment")
        with self.assertRaises(Exception):
            with db.db() as conn:
                entitlement.create_purchase_order(conn, user, "token_pack", 999)


class SubscriptionChanges(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("entitlement-change")
        db.migrate()

    def test_an_upgrade_request_never_grants_premium_by_itself(self):
        user = make_user("upgrade-free")
        with db.db() as conn:
            queued = entitlement.request_upgrade(conn, user, "please")
        self.assertEqual(queued["status"], "open")
        self.assertEqual(entitlement.snapshot(user)["tier"], "free")

    def test_activating_the_plan_unlocks_and_cancelling_restores(self):
        user = make_user("upgrade-cycle")
        self.assertEqual(entitlement.snapshot(user)["sections"]["vocabulary"], "limited")
        set_plan(user["id"], "premium")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "premium")
        self.assertEqual(snap["sections"]["vocabulary"], "open")
        self.assertEqual(snap["chat"]["allowance"], 25)
        set_plan(user["id"], "premium", "canceled")
        snap = entitlement.snapshot(user)
        self.assertEqual(snap["tier"], "free")
        self.assertEqual(snap["sections"]["vocabulary"], "limited")
        self.assertEqual(snap["chat"]["allowance"], 5)

    def test_the_policy_is_configurable_and_bounded(self):
        saved = entitlement.save_policy({"preview_fraction": 0.25})
        self.assertAlmostEqual(saved["preview_fraction"], 0.25)
        self.assertEqual(entitlement.preview_count(40), 10)
        entitlement.save_policy({"preview_fraction": 9})
        self.assertEqual(entitlement.policy()["preview_fraction"], 1.0)
        entitlement.save_policy({"preview_fraction": 0.2})


if __name__ == "__main__":
    unittest.main()
