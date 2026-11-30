# Test report

Date: 28 November 2026. Target: `website/` served locally from `website/dist`
(static, Python `http.server`), Chromium (the desktop app's packaged browser),
plus headless Chromium for capture and screenshots.

## Automated checks that run on every build

| Check | Command | Result |
| --- | --- | --- |
| Page render (17 pages × 2 languages + 2 × 404) | `python3 website/build.py` | 34 pages built |
| Internal links and assets | same, built-in | every `href`/`src` resolves |
| JavaScript syntax | `node --check assets/js/site.js`, `auth.js` | pass |
| One `<h1>` per page | structural sweep of `dist/**/*.html` | pass |
| Meta description on every page | same | pass |
| `alt` on every `<img>` | same | pass |
| `lang`/`dir` per tree | same | `en`/`ltr` at root, `fa`/`rtl` under `/fa/` |
| Sitemap | built | 18 URLs, with `hreflang` alternates |
| `robots.txt` | built | private pages disallowed |

## Routes

Direct requests (fresh navigation, not client-side routing — there is no router):

`/`, `/features/`, `/showcase/`, `/roadmap/`, `/pricing/`, `/download/`,
`/about/`, `/privacy/`, `/terms/`, `/signup/`, `/signin/`, `/forgot-password/`,
`/reset-password/`, `/verify-email/`, `/account/`, `/checkout/`, and the same
set under `/fa/` — all served `200`, with the correct `<html lang dir>`, title,
description and a single `h1`. Refresh-in-place works because every URL is a real
file (`…/index.html`), so Back/Forward and deep links need no special handling.

`/404.html` and `/fa/404.html` exist for hosts that map a miss to that file.

## Account flows (executed in the browser, not read from code)

| Flow | Observation |
| --- | --- |
| Sign-up, valid | Redirects to `/account/`; record stored with `band: "adults"`, `iter: 150000`, 44-character base64 hash, 24-character salt; account page shows the name, email, plan and session |
| Sign-up, weak password (`password`) | Rejected: "That password is on every list a cracker tries first."; meter reads 0 of 4 |
| Sign-up, age 9 | Guardian block appears with the consent checkbox; submitting without it is refused |
| Sign-up, age 9 + guardian consent | Account created with `band: "kids"`, `guardian: true`; account page shows "Fluentify Kids (under 15)", Kids badge and the supervised-account note |
| Sign-in, wrong password | Generic message, no hint which field was wrong; failure recorded for throttling |
| Sign-in, correct password | Session written, redirect to `/account/`; failure count cleared |
| Change password, wrong current | "The current password is not right." |
| Change password, correct | Re-hashed with a new salt, confirmation shown |
| Sign-out | Session removed, redirected to `/signin/` |
| Recovery, mismatched email | Refused with the same generic wording as an unknown account |
| Recovery, matching username + email | 15-minute ticket, redirect to `/reset-password/?confirmed=1` |
| Reset without a ticket | Page shows "Confirm your identity on the recovery page first" and hides the form |
| Reset with a ticket | New password accepted, old password no longer works, session opened |
| Delete account | Two-step confirmation; record, session, ticket and throttle counters removed, redirected home |

## Still to verify by hand (cannot be automated here)

- **A real screen reader pass.** Semantic landmarks, labels and focus outlines
  are in the markup; no assistive technology was run.
- **Safari / iOS and Firefox.** Chromium was the only engine available. Layout
  uses logical properties and no engine-specific APIs beyond `crypto.subtle`
  and `IntersectionObserver` (both widely supported; reveal content is visible
  without JavaScript as a fallback).
- **Lighthouse / Core Web Vitals.** Not measured. Static pages, one CSS file, two
  small JS files, self-hosted fonts, lazy-loaded images (1.8 MB of screenshots
  in total, palette-encoded).
- **Contrast** was computed, not audited visually: `#232838` on `#f7f1e0` is
  13.0:1, `#4a5065` 7.1:1, `#5b6279` 5.5:1, links `#33526e` 7.2:1 — all AA for
  body text. Decorative gold-on-cream is never used for running text.

## Responsive

Checked at 1280×800 (desktop), 1280×1400 (long desktop), 430×900 and 390×844
(mobile), by screenshot and by measuring `document.scrollWidth` against the
viewport: no horizontal overflow on `/account/` at 390 px, and the mobile header
collapses to brand + language + Download + menu. The gallery is a horizontal
scroll rail with snap points; the roadmap and plan columns stack.

Not tested on a physical iOS device or a tablet in landscape.

## Blocked, and why

| Area | Status |
| --- | --- |
| Real checkout | **Blocked**: no payment provider, no approved price, no server. `/checkout/` documents the contract instead of faking a success page. |
| Email verification | **Blocked**: no transactional mail service. The page says so. |
| Mailed password reset | **Blocked** for the same reason; device-level recovery works. |
| Shared identity with the app | **Blocked**: the app has no server and no user API. Website accounts are labelled website-only. |
| Subscription → app entitlement | **Blocked** on the two above; the intended shape is in `PAYMENTS.md`. |
| Store listing / QR to a stable download | **Absent by fact**: no published listing, and the CI artifact URL is not stable. Download sends people to the real build page and says GitHub may ask them to sign in. |
| Canonical URLs / Open Graph absolute URLs | **Placeholder** `https://fluentify.example` until `FLUENTIFY_SITE_URL` is set. |

## Regression on the existing products

- The application was started from the unmodified `webapp.py` and served `200`
  at `http://127.0.0.1:8765/`; screenshots in the gallery were taken from that
  running app.
- No file outside `website/`, `.github/workflows/website.yml` and one appended
  `.gitignore` line was modified. The APK workflow, Gradle project, `webapp.py`,
  `chatbot.py` and every data file are untouched.
- The Android build was **not** run (a full Gradle build is outside this change);
  nothing it depends on was edited, so it should be unaffected — but that is an
  argument, not a test.

## Landing page (this revision)

The home page was rebuilt around the screenshot-led hero, the two-audience
selector, the interactive walkthrough, the progress path, the bento grid and an
evidence band. What was checked:

- `python3 website/build.py` → 34 pages, every internal link and asset resolves.
- Every page: one `<h1>`, unique `<title>`, a description, `lang`/`dir` on
  `<html>`.
- Audience selector and walkthrough: clicking and arrow-key navigation were run
  in Chromium at 1280 px and 390 px; `aria-selected`, `tabindex`, the visible
  panel and `aria-labelledby` all follow the choice, and each screenshot loads
  at 720 px wide when selected.
- `document.scrollWidth` equals the viewport at 375 px: no horizontal overflow;
  the hero deck, audience frames and bento all fit.
- Visual review by screenshot at 1440, 1280 and 390 px in English, and 1440 and
  390 px in Persian (RTL): no clipped text, no orphan headline word, no empty
  catch-all cells in the facts strip.
- Console clean; no third-party requests. The hero image is preloaded with
  `fetchpriority="high"`; everything below it is lazy and dimensioned.
- CSS and JS URLs carry a content hash, so a returning visitor cannot run a
  stale stylesheet.

Not tested: a real screen reader, Safari/iOS or Firefox, and Lighthouse/Core
Web Vitals numbers (no measurement was taken, so no claim is made).

## Informational pages (29 November 2026)

Routes added on the same shell: `/contact/`, `/faq/`, `/blog/`, five journal
articles under `/blog/<slug>/`, `/resources/` — and the same set under `/fa/`.
`/about/` was rebuilt; `/pricing/`, `/privacy/` and `/terms/` keep their
architecture, with the legal documents extended (privacy 11 sections, terms 14).

| Check | Result |
| --- | --- |
| Build | 52 pages, link check passes, sitemap 36 URLs incl. every published post |
| One `h1`, unique title, meta description, `alt` on every image | pass on all 52 |
| Draft FAQ entry (`planned-shared-login`) | absent from the build, the search index and the sitemap |
| FAQ search (English) | "offline" → 3 answers, the matching groups only, popular links hidden; "zzzz" → no-results card |
| FAQ search (Persian) | «می شود», «میشود», «گذرواژه», «کودکان», «cefr» all return matches (ZWNJ and Arabic-letter normalisation) |
| FAQ category filter + clear | "Accounts and security" → 4 answers, one group; clear restores 29 |
| Resource search / category / sort | "password" → 2 cards; billing → 2; sort by title reorders groups and cards |
| Journal filter | "account" → 1 entry; category "Kids" → 1; nonsense query → empty state |
| Contact form, empty submit | five field errors, focus moved to the first invalid field, no panel |
| Contact form, valid submit | panel shows the composed message; status says nothing has been sent; issue link carries title/body and no email address |
| Contact form, copy | "Copied. Paste it into an email or an issue." |
| Contact honeypot | filled → submit is ignored |
| Language switch on a post | points at the same slug under `/fa/` |
| RTL | Persian pages are `dir="rtl"`, logical properties only, Persian list numerals in document outlines |

No backend is configured for contact submission: `CONTACT_ENDPOINT` in
`content/support.py` is empty, so the form prepares the message and offers copy
or a prefilled public issue. When an endpoint is set, `support.js` POSTs JSON,
disables the button while in flight, applies a 30-second client-side rate limit,
and shows success only after a 2xx response.

Still unverified: a real screen reader, Safari/Firefox, and the send path against
a live endpoint (none exists).
## Authentication pages (29 November 2026)

Sign in, sign up, recovery and reset were rebuilt on one shared split layout:
navy brand panel beside an ivory form surface (`auth_pages.py`, `.auth-*` block
at the end of `site.css`). The account model did not change — still one
PBKDF2-SHA256 record per browser under `fluentify.site.*`, 150,000 iterations,
same password rule as the app, same seven-day sliding session, same
five-failures/5-minute throttle, same 15-minute single-use recovery ticket.
`/verify-email/` is an explicit "not available" state, not a fake flow.

Executed in the real browser (English and Persian):

| Check | Result |
| --- | --- |
| Sign up, valid details | record written (`iter: 150000`), session opened, redirected to `/account/`, first name and Adults band shown |
| Sign up, existing record | refused with "An account already exists in this browser." — no second record |
| Sign up, invalid email on blur | field message "That does not look like an email address.", `aria-invalid="true"`; cleared on correction |
| Submit button while hashing | `aria-busy="true"`, disabled, label swapped; restored on every failure path |
| Sign in, wrong password | generic message, password left in the field, busy state released |
| Sign in, `?next=https://evil.example/steal` | redirected to `/account/`; the external `next` is ignored |
| Recovery, mismatched email | same generic answer as an unknown account, no ticket written, busy released |
| Recovery, matching details | 15-minute ticket written, redirected to the reset page with the username shown |
| Reset, weak password | message under the field and in the banner, ticket kept |
| Reset, valid password | hash re-derived, "Password changed. You are signed in.", ticket deleted (single use), session opened |
| Expired ticket | reset page shows only the "confirm your identity first" state |
| Old password after reset | rejected |
| Console and network | no console errors; every asset 200 |

Blocked: email verification and resend (no transactional mail service), mailed
recovery links, OAuth providers (no credentials or backend), MFA, passkeys
(no WebAuthn server). The pages say so in place of the controls.

Not verified: a screen reader, Safari and Firefox, a password manager's
autofill UI, Caps Lock on a physical keyboard, and any live endpoint (none
exists).
## Features page (30 November 2026)

`/features/` was rebuilt as a dossier: a hero with a numbered contents panel and
the five headline facts, four numbered chapters (sticky editorial head beside a
hairline list of capabilities), a dark band showing three real screens, the two
experiences side by side, the "no lessons live here" note and three onward
links. Markup lives in `features_page.py`; page copy in `content/features.py`;
capabilities still come from `product.FEATURE_GROUPS`, so no new product claim
was introduced. Styles are the `.feat-*` block at the end of `site.css`.

| Check | Result |
| --- | --- |
| `python3 build.py` | 52 pages, sitemap 36, "every internal link and asset resolves" |
| English and Persian at 1440 px | hero, contents panel, chapters, screens band, experiences and closing all render; panel mirrors to the inline-start in `/fa/` |
| 900 px (`/fa/`) | chapters stack head above list, contents panel full width, no horizontal overflow |
| 390 px (`/features/`) | single column; screens band becomes a swipe rail with the next card peeking; facts 2-up with the last item full width |
| Anchors from the contents panel | each `#structure`, `#language`, `#practice`, `#management` resolves with a 96 px scroll margin |
| Contrast of new small text | chapter kicker 5.26:1, contents subtitle 7.71:1, screens captions 6.45:1+, all AA for body text |
| Screens | three real captures (`vocabulary.png`, `grammar.png`, `level.png`) open in the existing lightbox |

No JavaScript was added; the lightbox and reveal behaviour are the existing
`site.js`. Not verified: a screen reader, Safari and Firefox, and rail gestures
on a physical touch device.
