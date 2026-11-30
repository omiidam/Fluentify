# Payments and subscriptions — design and status

**Status: not integrated. There is no checkout, no provider and no price.**
Nothing on the website can take a payment, and the checkout page says so rather
than simulating one.

This document is the contract the integration has to satisfy. It exists so the
work can be reviewed before any billing code is written, and so the website and
the app cannot end up with two subscription states that disagree.

## 1. What is missing (owner decisions, not engineering)

| Needed | Who | Today |
| --- | --- | --- |
| Prices, currency, billing period | owner | none set |
| Renewal and cancellation terms | owner | none written |
| Payment provider available in the target market | owner | not chosen |
| Provider secret key (server-side only) | owner, in the host's secret store | absent |
| Webhook signing secret | owner | absent |
| A server to create checkout sessions and receive webhooks | engineering | none exists; the app is offline and the website is static |
| Transactional email (receipts, recovery) | owner | none |

The last row is the structural one: the Fluentify app deliberately has no server,
so subscriptions cannot be "reused from the app". An integration adds a small
backend for billing only — never for learning data.

## 2. Shape of the integration

```
browser ──POST /api/checkout──▶ billing server ──create session──▶ provider
                                     │                                  │
                                     ◀────────── webhook ───────────────┘
                                     │
                          entitlements (one row per user)
                                     │
        website account area ◀───────┴───────▶ app (signed local snapshot)
```

### Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/checkout` | Authenticated. Creates a provider checkout session for an approved price id and returns its URL. The price id is chosen server-side from an allowlist; the browser never sends an amount. |
| `POST` | `/api/webhooks/<provider>` | Verifies the provider signature over the **raw** body, then records the event idempotently. |
| `GET` | `/api/subscription` | Returns the caller's authoritative subscription state. |
| `POST` | `/api/subscription/cancel` | Requests cancellation at period end. |
| `GET` | `/api/entitlement` | Returns a short, signed entitlement snapshot for the app to cache. |

### Rules

1. **No secret in the browser.** The publishable key may be public; the secret
   key and webhook secret live only in the server's environment or secret store.
   None of them belong in this repository.
2. **Server creates the session.** Amount, currency, interval and trial come
   from the server's price table, never from the request.
3. **Verify, then trust.** A subscription changes only after a webhook whose
   signature validates over the raw request body. Return `400` on a bad
   signature and change nothing.
4. **Idempotency.** Store the provider event id with a unique constraint and
   ignore a repeat. A retried webhook must not extend a period twice.
5. **Handle every state.** `active`, `trialing`, `past_due`, `canceled`,
   `unpaid`, `expired`, plus checkout `completed`, `failed`, `expired` and
   abandoned. Each maps to one row in `entitlements`, and the account area shows
   the mapped value — never the provider's raw JSON.
6. **Backend is authoritative.** The website and the app read the same record.
   Neither may infer access from a URL parameter, a local flag or a client-side
   "success" page.
7. **Never store card data.** No PAN, no CVV, no expiry. The provider hosts the
   card form; this project stores provider ids only.
8. **Audit trail.** Keep transaction id, amount, currency, status and timestamps
   per event, so a dispute can be answered.

## 3. Entitlement sync with the app

The app is offline by design, so it cannot check a server on every launch.
The agreed shape:

1. On a successful sign-in (when a shared identity exists), the app fetches
   `/api/entitlement` over HTTPS and stores the response with its signature and
   an expiry.
2. The app treats a cached, unexpired, correctly signed snapshot as the truth
   while offline.
3. A snapshot expires (suggested: 14 days) and is refreshed on the next
   connection. Past expiry, the app falls back to the free tier — never to a
   locked-out state for content the learner already has.
4. The app never writes subscription state. Only the backend does.

Until shared identity exists, **step 0 is missing**: there is no `user.sub` that
both products agree on, so entitlement sync cannot be built. That is why the
website labels its account "website account" everywhere.

## 4. What the website does today

- `content/product.py::PLANS` holds three entries: the free app (available),
  the free website account (available, in development) and paid plans
  (`available: false`, no price, no billing period).
- The pricing page renders the paid column as **not for sale**, and the
  comparison table says "Not decided" rather than inventing benefits.
- `/checkout/` exists as a status page: it lists the six requirements above and
  offers no payment form.
- The account area shows plan, billing period, renewal and payment history as
  empty-but-explicit values ("None", "Not applicable", "Empty — no payments
  taken") instead of hiding the section.

## 5. Definition of done for this workstream

- [ ] Owner approves price table, currency, interval, renewal and cancellation.
- [ ] Provider chosen for the target market; test mode keys installed.
- [ ] `/api/checkout` creates a session server-side from an allowlisted price.
- [ ] Webhook signature verification with a raw-body read, idempotent by event id.
- [ ] `entitlements` table with one row per user; website reads it.
- [ ] Shared identity service (so "one user" means one user).
- [ ] App reads `/api/entitlement` and caches a signed snapshot.
- [ ] Tests: success, failure, pending, expired, cancelled, duplicate event,
      foreign-origin checkout request, forged webhook, subscription-gated route.
- [ ] Privacy policy and terms updated before the first real payment.
