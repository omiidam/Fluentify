# Fluentify website

The public website: product information, screenshots of the real app, the
development roadmap, pricing presentation, website accounts and the account
area. It is a **separate product** from the Fluentify application. Nothing in
this folder is loaded by the app, and nothing in this folder changes the app's
build, navigation or data.

```
website/
  build.py              entry point: python3 website/build.py
  home_page.py          the landing page, section by section
  render.py             features, showcase, roadmap
  info_pages.py         contact, help centre, journal, resources
  tail.py               pricing, download, about, privacy, terms
  auth_pages.py         sign-up, sign-in, recovery, reset, account, checkout, 404
  builder.py            build + link check + sitemap + local server
  content/
    home.py             landing-page copy: hero, audiences, walkthrough, journey, bento
    site.py             identity, navigation, downloads, screenshots, FAQ, facts
    product.py          features, experiences, roadmap, plans, about copy
    legal.py            privacy policy, terms of service
    about.py            mission, vision, approach, authorship, brand story
    support.py          contact details + the help centre's knowledge base
    blog.py             journal posts, categories, editorial metadata
    resources.py        the product resource directory
  assets/
    css/site.css        the design system (logical properties, LTR + RTL)
    js/site.js          navigation, reveals, gallery, lightbox, filters
    js/auth.js          website accounts (PBKDF2-SHA256, same rules as the app)
    js/support.js       help search, resource filters, contact-form validation
    fonts/              Baloo 2, Kalam, Vazirmatn (SIL OFL, vendored — no CDN)
    img/                brand fox mark + real app screenshots
  tools/
    capture.py          headless-Chrome screenshots of the running app
    optimize_images.py  resample + palette-encode the screenshots
  dist/                 build output (generated, not tracked)
```

## Build and preview

No dependencies. Python 3.9+ standard library only.

```bash
python3 website/build.py                  # writes website/dist/
python3 website/build.py --serve 8090     # build, then serve on 127.0.0.1:8090
```

The build renders every page twice — English at the site root, Persian under
`/fa/` with `dir="rtl"` — then checks that every internal link and every `src`
resolves to a file that exists. A broken link fails the build with the page and
the target named.

Set `FLUENTIFY_SITE_URL` (for example `https://fluentify.example`) before a real
deployment. It fills canonical URLs, `hreflang` alternates, Open Graph URLs and
`sitemap.xml`. Without it the build still succeeds and prints a warning, using
`https://fluentify.example` as the documented placeholder.

## Deploy

`dist/` is a plain static tree; any static host works (GitHub Pages, Netlify,
Cloudflare Pages, an object bucket behind a CDN). `.github/workflows/website.yml`
builds it on every change under `website/`, uploads it as an artifact, and can
publish to GitHub Pages when the repository variable `WEBSITE_PAGES` is `true`.
The APK workflow is untouched and independent.

Serving requirements:

- HTTPS in production (the account layer uses `crypto.subtle`, which browsers
  restrict to secure contexts).
- One origin for HTML, CSS, JS, fonts and images — there are no third-party
  requests of any kind.
- Send `X-Content-Type-Options: nosniff` and a sane `Referrer-Policy`; the
  development server in `builder.py` already does.

## Editing content

All public copy lives in `website/content/`, never in the page templates. A
localized string is a `(English, Persian)` tuple; a plain string is used as-is.

| Change | File |
| --- | --- |
| Navigation, footer, download state, screenshots, FAQ, headline numbers | `content/site.py` |
| Feature groups, Kids/Adults, how it works, advantages, roadmap, plans, about | `content/product.py` |
| Privacy policy, terms | `content/legal.py` |
| About narrative, vision, development philosophy | `content/about.py` |
| Contact channels, FAQ entries | `content/support.py` |
| Journal posts and categories | `content/blog.py` |
| Resource directory | `content/resources.py` |

Journal posts carry `status` (`published` or `draft`); `blog.published()` is the
only list the router, the index, related links and the sitemap read, so a draft
entry can sit in `content/blog.py` without leaking into the build. FAQ entries
work the same way. To publish, set the status and give the post a real date.

Roadmap items carry a status (`done`, `now`, `next`) and a short `when` label.
Add or move an item and the home preview and the roadmap page both follow; no
template needs touching. A plan's `available: false` renders as a disabled,
labelled card instead of a price, and `PLANS` is the only place a price could
ever be written.

## Accounts, honestly

The application has **no server**: accounts are PBKDF2-SHA256 records in the
device's own storage and nothing is uploaded. The website therefore has no
identity service to share. `assets/js/auth.js` implements a website account in
the browser with the same rules as the app — 8–128 characters, both cases,
letters with digits, one of `@#$%!`, the same weak-password list, PBKDF2-SHA256
at 150,000 iterations, a 16-byte salt, and a seven-day sliding session.

What that means, plainly:

- A website account is **not** the app's account and does not unlock anything in
  the app. The account pages say so in as many words.
- It is a browser-local record, so it only exists in that browser profile. There
  is no recovery across devices and no email verification (no mail service is
  configured).
- It is not a security boundary against someone who controls the browser; no
  localStorage design can be one. It stores nothing but the profile fields.

When a shared identity service exists, `auth.js` is the only file that has to
change: every form already validates and every page already reads its state from
`fluentify.site.*`.

## Screenshots

The gallery images are real captures of the running app, taken with
`tools/capture.py` (headless Chrome over CDP, signed in to a demo account the
script creates through the app's own sign-up gate):

```bash
python3 webapp.py &                       # the app on :8765
python3 website/tools/capture.py          # adults
python3 website/tools/capture.py --kids   # kids
python3 website/tools/optimize_images.py  # resample + palette encode
```

Captures are 720 px wide phone frames (~150–200 KB) and 1000 px desktop frames.
Regenerating them after a UI change is the intended workflow; nothing is drawn,
mocked or generated by an image model.

## Deliberately absent

No lessons, vocabulary lists, grammar exercises, reading passages or stories:
the website describes the product and shows its interface, and the app teaches.
No analytics, no advertising pixels, no third-party fonts or scripts, no
testimonials, user counts, ratings or certifications, and no invented price,
email address or social account.
