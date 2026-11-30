"""Fluentify website — static builder.

    python3 website/build.py                 # writes website/dist/
    python3 website/build.py --serve 8080    # build, then serve it on 127.0.0.1

Python standard library only, like the app. Each page is rendered twice, once
per language: English at the site root and Persian under /fa/ with a real
right-to-left document. Content lives in website/content/ so a page never
restates a fact the product owns.

Set FLUENTIFY_SITE_URL (e.g. https://fluentify.example) to emit canonical and
Open Graph URLs; without it the build stays valid for a local preview and warns.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from content import blog, legal, product, site  # noqa: E402
from content.site import T  # noqa: E402

ROOT = HERE.parent
DIST = HERE / "dist"
ASSETS = HERE / "assets"
LANGS = ("en", "fa")
BASE = os.environ.get("FLUENTIFY_SITE_URL", "").rstrip("/")
BUILD_STAMP = "2026-11-28"


def _asset_version(*names: str) -> str:
    """A short content hash, so a returning visitor never runs last week's CSS."""
    digest = hashlib.sha1()
    for name in names:
        path = ASSETS / name
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:8]


CSS_V = _asset_version("css/site.css")
JS_V = {name: _asset_version("js/" + name) for name in ("site.js", "auth.js", "support.js")}

PAGES = [
    "", "features", "showcase", "roadmap", "pricing", "download", "about",
    "contact", "faq", "blog", "resources",
    "privacy", "terms", "signin", "signup", "forgot-password",
    "reset-password", "verify-email", "account", "checkout",
] + ["blog/" + post["slug"] for post in blog.published()]


# --------------------------------------------------------------- primitives
def L(value, lang):
    """A localized value is a (en, fa) tuple; anything else passes through."""
    if isinstance(value, tuple):
        return value[0] if lang == "en" else value[1]
    return value


def h(value) -> str:
    return html.escape(str(value), quote=True)


def url(slug: str, lang: str = "en") -> str:
    prefix = "" if lang == "en" else "/fa"
    return f"{prefix}/{slug}/" if slug else f"{prefix}/"


def asset(path: str) -> str:
    return f"/assets/{path.lstrip('/')}"


def other(lang: str) -> str:
    return "fa" if lang == "en" else "en"


def icon(name: str, cls: str = "") -> str:
    paths = ICONS.get(name, ICONS["dot"])
    klass = f' class="{cls}"' if cls else ""
    return (
        f'<svg{klass} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )


ICONS = {
    "dot": '<circle cx="12" cy="12" r="4"/>',
    "arrow": '<path d="M4 12h15"/><path d="m13 6 6 6-6 6"/>',
    "download": '<path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M4 20h16"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "route": '<circle cx="6" cy="18" r="2.4"/><circle cx="18" cy="6" r="2.4"/><path d="M8.4 18H14a4 4 0 0 0 0-8h-4a4 4 0 0 1 0-8"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5V5.5"/><path d="M9 7h7"/>',
    "target": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.6"/><circle cx="12" cy="12" r="1"/>',
    "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="8" y="12" width="3" height="5"/><rect x="13" y="8" width="3" height="9"/><rect x="18" y="10" width="2" height="7"/>',
    "offline": '<path d="m3 3 18 18"/><path d="M9.5 5.2A9.4 9.4 0 0 1 12 5c5 0 9 3.4 9 7.6a7.4 7.4 0 0 1-1.6 4.6"/><path d="M6.4 7.3A9.7 9.7 0 0 0 3 12.6C3 16.8 7 20 12 20a10 10 0 0 0 4.3-.9"/><path d="M12 18h.01"/>',
    "layers": '<path d="m12 3 9 4.6-9 4.6L3 7.6z"/><path d="m4.5 12 7.5 3.9 7.5-3.9"/><path d="m4.5 16.4 7.5 3.9 7.5-3.9"/>',
    "bilingual": '<path d="M3 6h8"/><path d="M7 4v2c0 4-1.8 6.6-4 8"/><path d="M5 10c1 2 3 3.6 5 4.4"/><path d="m13 20 4-11 4 11"/><path d="M14.4 16h5.2"/>',
    "measure": '<path d="M3 15.5 15.5 3 21 8.5 8.5 21z"/><path d="m8 10 2 2"/><path d="m11 7 2 2"/><path d="m5 13 2 2"/>',
    "shield": '<path d="M12 3 5 6v5.5c0 4.4 3 8 7 9.5 4-1.5 7-5.1 7-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
    "lock": '<rect x="4.5" y="10" width="15" height="10.5" rx="2.4"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/>',
    "phone": '<rect x="6.5" y="2.5" width="11" height="19" rx="2.6"/><path d="M10.5 5.5h3"/>',
    "mail": '<rect x="3" y="5.5" width="18" height="13" rx="2.4"/><path d="m4 7 8 6 8-6"/>',
    "user": '<circle cx="12" cy="8" r="3.6"/><path d="M4.6 20c.7-3.6 3.7-5.6 7.4-5.6s6.7 2 7.4 5.6"/>',
    "spark": '<path d="M12 3v4"/><path d="M12 17v4"/><path d="M4.5 12h4"/><path d="M15.5 12h4"/><path d="m6.8 6.8 2.4 2.4"/><path d="m14.8 14.8 2.4 2.4"/><path d="m17.2 6.8-2.4 2.4"/><path d="m9.2 14.8-2.4 2.4"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "globe": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/><path d="M12 3.5c2.4 2.3 3.7 5.4 3.7 8.5S14.4 18.2 12 20.5C9.6 18.2 8.3 15.1 8.3 12S9.6 5.8 12 3.5"/>',
    "warning": '<path d="M12 4 3 20h18z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    "play": '<path d="M8 5.5v13l11-6.5z"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="1.6"/><rect x="13" y="4" width="7" height="7" rx="1.6"/><rect x="4" y="13" width="7" height="7" rx="1.6"/><rect x="13" y="13" width="7" height="7" rx="1.6"/>',
}


# ------------------------------------------------------------------- pieces
def brand(lang: str, home: bool = True) -> str:
    href = url("", lang) if home else url("", lang)
    return (
        f'<a class="brand" href="{href}" aria-label="Fluentify — {"home" if lang == "en" else "خانه"}">'
        f'<img src="{asset("img/fox-mark.png")}" width="38" height="38" alt="">'
        f"<span>Fluentify</span></a>"
    )


def header(lang: str, current: str) -> str:
    links = []
    for slug, label in site.NAV:
        active = ' aria-current="page"' if slug and (slug == current or current.startswith(slug + "/")) else ""
        links.append(f'<a href="{url(slug, lang)}"{active}>{h(L(label, lang))}</a>')
    mobile_links = list(links)
    mobile_links.append(f'<a href="{url("download", lang)}">{h(L(T("Download", "دانلود"), lang))}</a>')
    mobile_links.append(f'<a href="{url("signin", lang)}">{h(L(T("Sign in", "ورود"), lang))}</a>')
    switch_lang = other(lang)
    switch_href = url(current, switch_lang)
    return f"""
<header class="site-header">
  <div class="wrap header-inner">
    {brand(lang)}
    <nav class="nav-main" aria-label="{h(L(T("Main", "اصلی"), lang))}">
      {''.join(links)}
    </nav>
    <div class="header-actions">
      <a class="lang-switch" href="{switch_href}" hreflang="{switch_lang}" data-lang-switch="{switch_lang}"
         aria-label="{h(L(T("View this page in Persian", "نمایش این صفحه به انگلیسی"), lang))}">
        <b class="lang-short" aria-hidden="true">{'FA' if lang == 'en' else 'EN'}</b>
        <span>{'فارسی' if lang == 'en' else 'English'}</span>{icon("globe")}
      </a>
      <a class="btn btn-ghost btn-sm" href="{url('signin', lang)}" data-session-link>{h(L(T("Sign in", "ورود"), lang))}</a>
      <a class="btn btn-primary btn-sm" href="{url("download", lang)}">{icon("download")}{h(L(T("Download", "دانلود"), lang))}</a>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="mobile-nav"
              aria-label="{h(L(T("Menu", "منو"), lang))}"><span></span></button>
    </div>
  </div>
  <nav class="mobile-nav" id="mobile-nav" aria-label="{h(L(T("Mobile", "موبایل"), lang))}">
    {''.join(mobile_links)}
  </nav>
</header>"""


def footer(lang: str) -> str:
    year = "2026"
    nav = "".join(
        f'<li><a href="{url(slug, lang)}">{h(L(label, lang))}</a></li>'
        for slug, label in site.FOOTER_LINKS
    )
    account = "".join(
        f'<li><a href="{url(slug, lang)}">{h(L(label, lang))}</a></li>'
        for slug, label in site.FOOTER_ACCOUNT
    )
    legal_links = "".join(
        f'<li><a href="{url(slug, lang)}">{h(L(label, lang))}</a></li>'
        for slug, label in site.FOOTER_LEGAL
    )
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <div class="footer-grid">
      <div class="footer-brand">
        {brand(lang)}
        <p>{h(L(T(
            "A bilingual English tutor for Persian speakers: a CEFR path, a real dictionary, practice that "
            "stays offline, and a separate experience for children.",
            "آموزگار انگلیسی دوزبانه برای فارسی‌زبانان: مسیر CEFR، واژه‌نامه‌ای واقعی، تمرینی که آفلاین "
            "می‌ماند و تجربه‌ای جدا برای کودکان."), lang))}</p>
        <p class="footer-note">{h(L(T(
            "This website is a separate product from the Fluentify application. It presents the app and holds "
            "website accounts; the lessons live in the app.",
            "این وب‌سایت محصولی جداست از برنامهٔ Fluentify. برنامه را معرفی می‌کند و حساب‌های وب‌سایت را "
            "نگه می‌دارد؛ درس‌ها در برنامه‌اند."), lang))}</p>
      </div>
      <div class="footer-col">
        <h4>{h(L(T("Product", "محصول"), lang))}</h4>
        <ul>{nav}</ul>
      </div>
      <div class="footer-col">
        <h4>{h(L(T("Account", "حساب"), lang))}</h4>
        <ul>{account}</ul>
      </div>
      <div class="footer-col">
        <h4>{h(L(T("Legal", "حقوقی"), lang))}</h4>
        <ul>{legal_links}<li><a href="{url('about', lang)}#contact">{h(L(T("Contact", "تماس"), lang))}</a></li></ul>
        <h4 class="mt-3">{h(L(T("Download", "دانلود"), lang))}</h4>
        <ul>
          <li><a href="{url('download', lang)}">{h(L(T("Android APK", "APK اندروید"), lang))}</a></li>
          <li><a href="{url('download', lang)}#desktop">{h(L(T("Desktop build", "نسخهٔ رایانه"), lang))}</a></li>
        </ul>
      </div>
    </div>
    <div class="footer-bottom">
      <span>© {year} Fluentify. {h(L(T("All rights reserved.", "همهٔ حقوق محفوظ است."), lang))}</span>
      <span>{h(L(T(
          "No tracking, no third-party scripts. Prices: none are set.",
          "بی‌ردیابی، بی‌اسکریپت شخص ثالث. قیمت‌ها: هیچ قیمتی تعیین نشده."), lang))}</span>
    </div>
  </div>
</footer>"""


def page_shell(
    lang: str,
    slug: str,
    title: str,
    description: str,
    body: str,
    scripts: tuple[str, ...] = ("site.js",),
    noindex: bool = False,
    jsonld: dict | None = None,
    preload_image: str | None = None,
    og_type: str = "website",
) -> str:
    canonical = f"{BASE}{url(slug, lang)}" if BASE else url(slug, lang)
    switcher = (
        f'<link rel="alternate" hreflang="{other(lang)}" href="{BASE}{url(slug, other(lang))}">'
        f'<link rel="alternate" hreflang="x-default" href="{BASE}{url(slug, "en")}">'
        if BASE
        else ""
    )
    og_url = f'<meta property="og:url" content="{h(canonical)}">' if BASE else ""
    canonical_tag = f'<link rel="canonical" href="{h(canonical)}">'
    head_extra = ""
    if jsonld:
        head_extra = (
            '<script type="application/ld+json">'
            + json.dumps(jsonld, ensure_ascii=False)
            + "</script>"
        )
    script_tags = "".join(
        f'<script src="{asset("js/" + s)}?v={JS_V[s]}" defer></script>' for s in scripts
    )
    robots = "noindex, nofollow" if noindex else "index, follow"
    preload_tag = (
        f'<link rel="preload" as="image" href="{preload_image}" fetchpriority="high">'
        if preload_image
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{'rtl' if lang == 'fa' else 'ltr'}"
      data-home-url="{url('', lang)}" data-account-url="{url('account', lang)}"
      data-signin-url="{url('signin', lang)}" data-reset-url="{url('reset-password', lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>document.documentElement.classList.add('js')</script>
<title>{h(title)}</title>
<meta name="description" content="{h(description)}">
<meta name="robots" content="{robots}">
{canonical_tag}
{switcher}
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Fluentify">
<meta property="og:title" content="{h(title)}">
<meta property="og:description" content="{h(description)}">
<meta property="og:image" content="{asset('img/screens/today.png')}">
{og_url}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{h(title)}">
<meta name="twitter:description" content="{h(description)}">
<meta name="theme-color" content="#f7f9fc">
<link rel="icon" href="{asset('img/fox-mark.png')}" type="image/png">
<link rel="apple-touch-icon" href="{asset('img/fox-mark.png')}">
<link rel="preload" href="{asset('fonts/vazirmatn.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset('css/site.css')}?v={CSS_V}">
{preload_tag}
{head_extra}
</head>
<body>
<a class="skip" href="#main">{h(L(T("Skip to content", "رفتن به محتوا"), lang))}</a>
{header(lang, slug)}
<main id="main">
{body}
</main>
{footer(lang)}
<figure class="lightbox" id="lightbox" aria-hidden="true" role="dialog" aria-modal="true" aria-label="{h(L(T("Screenshot", "تصویر"), lang))}">
  <button class="lb-close" type="button" aria-label="{h(L(T("Close", "بستن"), lang))}">✕</button>
  <div>
    <img src="" alt="">
    <figcaption></figcaption>
  </div>
</figure>
{script_tags}
</body>
</html>
"""


def page_header(lang: str, slug: str, eyebrow, title, lede, crumb=None) -> str:
    crumbs = ""
    if crumb:
        crumbs = (
            f'<div class="breadcrumb"><a href="{url("", lang)}">{h(L(T("Home", "خانه"), lang))}</a>'
            f' <span aria-hidden="true">/</span> {h(L(crumb, lang))}</div>'
        )
    return f"""
<section class="page-hero">
  <div class="wrap">
    {crumbs}
    <span class="eyebrow">{h(L(eyebrow, lang))}</span>
    <h1>{h(L(title, lang))}</h1>
    <p class="lede">{h(L(lede, lang))}</p>
  </div>
</section>"""


def section(head: dict | None, inner: str, cls: str = "", tight: bool = False, center: bool = False) -> str:
    """A standard band with an optional heading block."""
    classes = "section" + (" section-tight" if tight else "") + (" " + cls if cls else "")
    head_html = ""
    if head:
        lang = head.get("lang", "en")
        head_html = f"""
    <div class="section-head{' center' if center else ''}">
      {'<span class="eyebrow">' + h(L(head["eyebrow"], lang)) + '</span>' if head.get("eyebrow") else ""}
      <h2>{h(L(head["title"], lang))}</h2>
      {f'<p class="lede">{h(L(head["body"], lang))}</p>' if head.get("body") else ""}
    </div>"""
    return f'<section class="{classes}"><div class="wrap">{head_html}{inner}</div></section>'


def feature_card(item: dict, lang: str, tone: str = "") -> str:
    return f"""
      <article class="card hover reveal">
        <div class="icon-tile {tone}">{icon(item.get("icon", "spark"))}</div>
        <h3>{h(L(item["name"], lang))}</h3>
        <p>{h(L(item["text"], lang))}</p>
      </article>"""


def shot_figure(shot: dict, lang: str) -> str:
    wide = " wide" if shot.get("wide") else ""
    return f"""
      <button class="shot" type="button" data-zoom aria-label="{h(L(T("Open screenshot", "باز کردن تصویر"), lang))}: {h(L(shot['title'], lang))}">
        <span class="shot-frame{wide}">
          <img src="{asset('img/screens/' + shot['src'])}" width="{shot['w']}" height="{shot['h']}"
               alt="{h(L(shot['alt'], lang))}" loading="lazy" decoding="async">
        </span>
        <span class="shot-cap"><b>{h(L(shot['title'], lang))}</b><span>{h(L(shot['caption'], lang))}</span></span>
      </button>"""


def cta_band(lang: str) -> str:
    return f"""
<section class="section">
  <div class="wrap">
    <div class="cta-band reveal">
      <div>
        <h2>{h(L(T("Start with the app. It works on the way home.", "با برنامه شروع کنید. در راه خانه هم کار می‌کند."), lang))}</h2>
        <p>{h(L(T(
            "The whole course, the dictionary and the practice are on the device — no account on a server, no "
            "connection needed, no cost today.",
            "تمام دوره، واژه‌نامه و تمرین روی دستگاه است — بی‌حساب روی سرور، بی‌نیاز از اینترنت، بی‌هزینه امروز."), lang))}</p>
        <div class="btn-row mt-3">
          <a class="btn btn-gold" href="{url('download', lang)}">{icon("download")}{h(L(T("Get Fluentify", "دریافت برنامه"), lang))}</a>
          <a class="btn btn-ghost" href="{url('signup', lang)}">{h(L(T("Create a website account", "ساخت حساب وب‌سایت"), lang))}</a>
        </div>
      </div>
      <div class="cta-art">
        <img src="{asset('img/screens/kids-today.png')}" width="720" height="1507" loading="lazy"
             alt="{h(L(T("Fluentify Kids home screen", "صفحهٔ خانهٔ Fluentify Kids"), lang))}">
      </div>
    </div>
  </div>
</section>"""


if __name__ == "__main__":
    from render import main

    sys.exit(main())
