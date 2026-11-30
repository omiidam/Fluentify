"""The rest of the website pages, plus the build and its checks."""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

from content import legal, product, site
from content.site import T

from build import (
    ASSETS,
    BASE,
    BUILD_STAMP,
    DIST,
    HERE,
    LANGS,
    PAGES,
    ROOT,
    asset,
    cta_band,
    h,
    icon,
    L,
    other,
    page_header,
    page_shell,
    section,
    url,
)

txt = lambda en, fa: (en, fa)


def meta(lang, en_title, fa_title, en_desc, fa_desc):
    return (en_title if lang == "en" else fa_title), (en_desc if lang == "en" else fa_desc)


def plan_card(lang, plan):
    features = "".join(
        f"<li>{icon('check')}<span>{h(L(f, lang))}</span></li>" for f in plan["features"]
    )
    cta_href = url(plan["cta_href"], lang)
    if plan["available"]:
        cta = (
            f'<a class="btn{" btn-gold" if plan["featured"] else ""} btn-wide" href="{cta_href}">'
            f'{h(L(plan["cta"], lang))}</a>'
        )
    else:
        cta = (
            f'<a class="btn btn-ghost btn-wide" href="{cta_href}" aria-disabled="true">'
            f'{h(L(plan["cta"], lang))}</a>'
        )
    flag = f'<span class="plan-flag">{h(L(plan["flag"], lang))}</span>' if plan.get("flag") else ""
    return f'''
      <article class="plan{' featured' if plan['featured'] else ''} reveal">
        {flag}
        <div>
          <h3>{h(L(plan['name'], lang))}</h3>
          <div class="price"><b>{h(L(plan['price'], lang))}</b></div>
          <span class="plan-note">{h(L(plan['period'], lang))}</span>
        </div>
        <p>{h(L(plan['summary'], lang))}</p>
        <ul class="feature-list">{features}</ul>
        {cta}
      </article>'''


def arrow_link(href, label):
    return f'<a class="link-arrow" href="{href}">{h(label)}{icon("arrow")}</a>'


# ------------------------------------------------------------------- pricing
def pricing(lang):
    rows = ""
    for row in product.PLAN_COMPARISON["rows"]:
        cells = [f'<td>{h(L(row[0], lang))}</td>']
        for cell in row[1:]:
            if cell == "yes":
                cells.append(f'<td class="yes">{h(L(T("Included", "شامل"), lang))}</td>')
            elif cell == "no":
                cells.append(f'<td class="no">{h(L(T("No", "نه"), lang))}</td>')
            else:
                cells.append(f"<td>{h(L(cell, lang))}</td>")
        rows += "<tr>" + "".join(cells) + "</tr>"
    head = "".join(f"<th>{h(L(c, lang))}</th>" for c in product.PLAN_COMPARISON["columns"])

    body = page_header(
        lang, "pricing",
        T("Pricing", "قیمت‌ها"),
        T("Free today, and honest about what is next", "امروز رایگان، و صادق دربارهٔ قدم بعد"),
        T("Fluentify has no paid tier and no billing. This page shows the plan that exists, the website account "
          "that is in development, and a paid column that is not for sale — so nothing here pretends to be a price.",
          "Fluentify طرح پولی و صورت‌حساب ندارد. این صفحه طرحی که وجود دارد، حساب وب‌سایتی که در حال توسعه است و "
          "ستون پولی که فروشی نیست را نشان می‌دهد — تا هیچ‌چیز اینجا خودش را قیمت جا نزند."),
        T("Pricing", "قیمت‌ها"),
    ) + f"""
<section class="section-tight">
  <div class="wrap">
    <div class="plans">{''.join(plan_card(lang, p) for p in product.PLANS)}</div>
    <p class="small muted mt-3">{h(L(product.PRICING_NOTE, lang))}</p>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="section-head">
      <h2>{h(L(T("Side by side", "کنار هم"), lang))}</h2>
      <p class="lede">{h(L(T("Compared on the things that can be checked today, not on benefits that do not exist.",
        "مقایسه بر پایهٔ چیزهایی که امروز می‌توان سنجید، نه مزایایی که وجود ندارند."), lang))}</p>
    </div>
    <div class="table-wrap">
      <table class="compare">
        <thead><tr>{head}</tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="grid g2">
      <article class="card reveal">
        <div class="icon-tile steel">{icon('lock')}</div>
        <h3>{h(L(T("Why checkout is closed", "چرا پرداخت بسته است"), lang))}</h3>
        <p>{h(L(T(
          "An approved price list and a payment provider are both missing, and neither can be invented on the "
          "website. The checkout page documents exactly what is needed; it does not collect a card.",
          "هم فهرست قیمت تصویب‌شده و هم درگاه پرداخت وجود ندارد و هیچ‌یک را نمی‌توان در وب‌سایت ساخت. صفحهٔ "
          "پرداخت دقیقاً می‌گوید چه لازم است؛ اطلاعات کارت نمی‌گیرد."), lang))}</p>
        <p class="mt-2">{arrow_link(url("checkout", lang), L(T("See the checkout status", "وضعیت پرداخت را ببینید"), lang))}</p>
      </article>
      <article class="card reveal">
        <div class="icon-tile mint">{icon('shield')}</div>
        <h3>{h(L(T("What a subscription will have to do", "اشتراک باید چه کار کند"), lang))}</h3>
        <p>{h(L(T(
          "Server-side checkout creation, verified webhooks, idempotent events, and one entitlement record the app "
          "and the website both read. The rules are written down in the repository so an integration cannot "
          "quietly diverge.",
          "ساخت پرداخت در سمت سرور، وبهوک تأییدشده، رویدادهای تکرارناپذیر، و یک سابقهٔ دسترسی که برنامه و وب‌سایت "
          "هر دو بخوانند. قواعد در مخزن نوشته شده‌اند تا یکپارچه‌سازی بی‌صدا منحرف نشود."), lang))}</p>
      </article>
    </div>
  </div>
</section>

{section(
    {'lang': lang, 'title': T('Billing questions', 'پرسش‌های صورت‌حساب')},
    '<div class="faq">' + ''.join(
        f'<details class="qa"><summary>{h(L(q, lang))}</summary><div class="a">{h(L(a, lang))}</div></details>'
        for q, a in [
            (T('Will the free app become paid?', 'آیا برنامهٔ رایگان پولی می‌شود؟'),
             T('Nothing in the app is gated today, and the roadmap lists no plan to gate it. If that ever changes, '
               'it will be announced before it takes effect, not after.',
               'امروز هیچ بخشی از برنامه قفل نیست و نقشهٔ راه طرحی برای قفل کردن آن ندارد. اگر روزی تغییر کند، '
               'پیش از اجرا اعلام می‌شود، نه بعد از آن.')),
            (T('Are there any taxes, currencies or renewal terms to show?', 'مالیات، واحد پول یا شرایط تمدید وجود دارد؟'),
             T('None exist, because no price and no provider have been chosen. A currency and a renewal term will '
               'be published with the first paid plan, and not before.',
               'هیچ‌کدام وجود ندارد، چون نه قیمتی و نه درگاهی انتخاب نشده. واحد پول و شرایط تمدید همراه نخستین '
               'طرح پولی منتشر می‌شود، نه پیش از آن.')),
            (T('Can I get a refund?', 'امکان بازگشت پول هست؟'),
             T('There is nothing to refund: this site cannot take a payment. The free app costs nothing, so there '
               'is no purchase to reverse.',
               'چیزی برای بازگشت نیست: این سایت نمی‌تواند پرداخت بگیرد. برنامهٔ رایگان هزینه‌ای ندارد، پس خریدی '
               'برای برگرداندن نیست.')),
            (T('Does a website account unlock anything in the app?', 'حساب وب‌سایت چیزی را در برنامه باز می‌کند؟'),
             T('No. The app is already complete and offline; a website account belongs to this site. Until a shared '
               'identity service exists, the two accounts are separate by design.',
               'نه. برنامه از پیش کامل و آفلاین است؛ حساب وب‌سایت متعلق به همین سایت است. تا زمانی که سرویس هویت '
               'مشترک وجود ندارد، دو حساب آگاهانه جدا هستند.')),
        ]
    ) + '</div>',
)}
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "Pricing and plans — Fluentify",
        "قیمت‌ها و طرح‌ها — Fluentify",
        "Fluentify is free today with no billing. Paid plans are not for sale: no price has been approved and no "
        "payment provider is configured.",
        "Fluentify امروز رایگان و بی‌صورت‌حساب است. طرح‌های پولی فروشی نیستند: هیچ قیمتی تصویب نشده و هیچ درگاه "
        "پرداختی تنظیم نشده است.",
    )
    return page_shell(lang, "pricing", title, desc, body)


# ------------------------------------------------------------------ download
def download(lang):
    d = site.DOWNLOADS["android"]
    steps = [
        (T("Open the build page", "صفحهٔ ساخت را باز کنید"),
         T("The APK is produced by the project's GitHub Actions workflow. Open the latest successful run.",
           "APK توسط گردش‌کار GitHub Actions پروژه ساخته می‌شود. آخرین اجرای موفق را باز کنید.")),
        (T("Download the artifact", "فایل خروجی را دانلود کنید"),
         T("Under Artifacts, download Fluentify-apk. It contains app-debug.apk, version 1.0 (build 146 or newer).",
           "زیر بخش Artifacts، فایل Fluentify-apk را دانلود کنید. در آن app-debug.apk نسخهٔ ۱٫۰ (ساخت ۱۴۶ یا "
           "بالاتر) است.")),
        (T("Allow the install", "اجازهٔ نصب بدهید"),
         T("Android will ask permission to install from this source. Approve it for your browser or file manager.",
           "اندروید اجازهٔ نصب از این منبع را می‌پرسد. برای مرورگر یا مدیر فایل خود تأیید کنید.")),
        (T("Open it", "بازش کنید"),
         T("Install, open, and the app asks for your name, email, username, password and age — then works offline.",
           "نصب کنید، باز کنید؛ برنامه نام، ایمیل، نام کاربری، گذرواژه و سن را می‌پرسد و سپس آفلاین کار می‌کند.")),
    ]
    steps_html = "".join(
        f'<div><b>{h(L(t, lang))}</b><p>{h(L(p, lang))}</p></div>' for t, p in steps
    )
    body = page_header(
        lang, "download",
        T("Download", "دانلود"),
        T("Get Fluentify on Android or on a computer", "دریافت برنامه برای اندروید یا رایانه"),
        T("The Android build is a sideloaded APK made by the project's own CI. There is no store listing yet, and "
          "this page does not link to one.",
          "نسخهٔ اندروید یک APK است که با CI خود پروژه ساخته و دستی نصب می‌شود. هنوز صفحه‌ای در فروشگاه نیست و "
          "این صفحه به یکی پیوند نمی‌دهد."),
        T("Download", "دانلود"),
    ) + f"""
<section class="section-tight" id="android">
  <div class="wrap download-grid">
    <article class="dl-card reveal">
      <div class="icon-tile">{icon('phone')}</div>
      <h2>{h(L(T("Android APK", "APK اندروید"), lang))}</h2>
      <p>{h(L(T("Version 1.0 · build 146 or newer · Android 7 and above · built by GitHub Actions",
        "نسخهٔ ۱٫۰ · ساخت ۱۴۶ یا بالاتر · اندروید ۷ و بالاتر · ساختهٔ GitHub Actions"), lang))}</p>
      <div class="btn-row mt-2">
        <a class="btn" href="{d['url']}" rel="noopener">{icon('download')}{h(L(T("Open the APK build", "باز کردن ساخت APK"), lang))}</a>
        <a class="btn btn-ghost" href="{site.SITE['repo']}" rel="noopener">{h(L(T("Repository", "مخزن"), lang))}{icon('arrow')}</a>
      </div>
      <p class="small muted mt-3">{h(L(T(
        "The build page is a GitHub Actions run, not a download button on this site: GitHub may ask you to sign in, "
        "and the artifact is built per commit. That is why no QR code is printed here — the destination is not a "
        "stable URL, and a code that expires would be worse than none.",
        "صفحهٔ ساخت یک اجرای GitHub Actions است، نه یک دکمهٔ دانلود روی این سایت: ممکن است GitHub ورود بخواهد و "
        "فایل خروجی برای هر کامیت ساخته می‌شود. به همین دلیل اینجا کد QR چاپ نشده — مقصد یک نشانی پایدار نیست و "
        "کدی که منقضی شود بدتر از نبودن کد است."), lang))}</p>
      <div class="steps-mini mt-3">{steps_html}</div>
    </article>

    <aside>
      <div class="dl-card reveal" id="desktop">
        <div class="icon-tile steel">{icon('grid')}</div>
        <h3>{h(L(T("On a computer", "روی رایانه"), lang))}</h3>
        <p>{h(L(site.DOWNLOADS['desktop'], lang))}</p>
        <pre class="small" style="overflow:auto;background:#fffef9;border:1px solid var(--line);border-radius:12px;padding:12px"><code>git clone {site.SITE['repo']}.git
cd Fluentify
python3 webapp.py</code></pre>
      </div>
      <div class="dl-card reveal mt-2">
        <div class="icon-tile small">{icon('globe')}</div>
        <h3 class="mt-2">{h(L(T("Where it runs", "کجا اجرا می‌شود"), lang))}</h3>
        <dl class="kv mt-2">
          <div><dt>{h(L(T("Android", "اندروید"), lang))}</dt><dd><span class="pill">{h(L(T("APK", "APK"), lang))}</span></dd></div>
          <div><dt>{h(L(T("Desktop", "رایانه"), lang))}</dt><dd><span class="pill">{h(L(T("Python", "پایتون"), lang))}</span></dd></div>
          <div><dt>{h(L(T("Google Play", "گوگل‌پلی"), lang))}</dt><dd><span class="pill muted">{h(L(T("Not listed", "منتشر نشده"), lang))}</span></dd></div>
          <div><dt>{h(L(T("App Store", "اپ‌استور"), lang))}</dt><dd><span class="pill muted">{h(L(T("No iOS app", "نسخهٔ iOS نیست"), lang))}</span></dd></div>
        </dl>
      </div>
    </aside>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="callout">
      <b>{h(L(T("Some Android phones will warn about the source.", "برخی گوشی‌های اندروید دربارهٔ منبع هشدار می‌دهند."), lang))}</b>
      {h(L(T(" That warning is Android's, not a problem with the file: the APK is not distributed by a store, so the "
        "system has no store signature to check. The build is produced from this repository's own workflow.",
        " آن هشدار از سوی اندروید است، نه ایراد فایل: APK از فروشگاهی توزیع نمی‌شود، پس سامانه امضای فروشگاه برای "
        "بررسی ندارد. ساخت از گردش‌کار همین مخزن می‌آید."), lang))}
    </div>
  </div>
</section>
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "Download Fluentify for Android and desktop",
        "دریافت برنامه برای اندروید و رایانه",
        "Install Fluentify: a sideloaded Android APK built by the project's CI, or the desktop build with Python. "
        "No store listing exists yet.",
        "نصب Fluentify: APK اندروید ساختهٔ CI پروژه، یا نسخهٔ رایانه با پایتون. هنوز صفحه‌ای در فروشگاه نیست.",
    )
    return page_shell(lang, "download", title, desc, body)


# --------------------------------------------------------------------- about
def about(lang):
    from content import about as story

    def shot(src):
        return next(s for s in site.SCREENS if s["src"] == src)

    adult_shot, kids_shot = shot("today.png"), shot("kids-today.png")
    principles = "".join(
        f'<article class="card hover reveal"><div class="icon-tile {tone}">{icon(p["icon"])}</div>'
        f'<h3>{h(L(p["title"], lang))}</h3><p>{h(L(p["text"], lang))}</p></article>'
        for p, tone in zip(story.APPROACH, ["", "steel", "mint", "rose", "", "steel"])
    )
    development = "".join(
        f'<article class="dev-item reveal"><b>{h(L(d["title"], lang))}</b>'
        f'<p>{h(L(d["text"], lang))}</p></article>'
        for d in story.DEVELOPMENT
    )
    experiences = "".join(
        f'''<article class="exp exp-{e["id"]} reveal" id="{e["id"]}">
          <div>
            <span class="tag">{h(L(e["tag"], lang))}</span>
            <h3>{h(L(e["title"], lang))}</h3>
            <p>{h(L(e["body"], lang))}</p>
            <ul class="feature-list">
              {''.join(f'<li>{icon("check")}<span>{h(L(i, lang))}</span></li>' for i in e["points"])}
            </ul>
          </div>
          <figure class="exp-shot">
            <img src="{asset("img/screens/" + e["shot"])}" width="720" height="1280" loading="lazy"
                 decoding="async" alt="{h(L(e["alt"], lang))}">
          </figure>
        </article>'''
        for e in product.EXPERIENCES
    )

    body = page_header(
        lang, "about",
        T("About", "درباره"),
        T("An English tutor built for one learner at a time", "آموزگاری برای یک زبان‌آموز در هر زمان"),
        story.INTRO,
        T("About", "درباره"),
    ) + f"""
<section class="section-tight">
  <div class="wrap about-intro">
    <div class="prose about-intro-copy">
      <span class="eyebrow">{h(L(T("Meet Fluentify", "با Fluentify آشنا شوید"), lang))}</span>
      <h2>{h(L(T("One product, one promise: something you can use today", "یک محصول، یک وعده: چیزی که امروز به کار بیاید"), lang))}</h2>
      {''.join(f'<p>{h(L(p, lang))}</p>' for p in product.WHAT_IS['body'][:2])}
      <p>{h(L(T(
        "It is built for people who study alone, in a language they already read, on a device that is not "
        "always connected — and for parents who want a first English experience that is not a cartoon with "
        "a vocabulary list attached.",
        "برای کسانی ساخته شده که تنها درس می‌خوانند، به زبانی که از پیش می‌خوانند، روی دستگاهی که همیشه "
        "به اینترنت نیست — و برای والدینی که نخستین تجربهٔ انگلیسی را می‌خواهند، نه یک کارتون با فهرست "
        "واژه چسبیده به آن."), lang))}</p>
    </div>
    <div class="about-shots">
      <figure class="about-shot main">
        <img src="{asset('img/screens/today.png')}" width="720" height="1507" decoding="async"
             alt="{h(L(adult_shot['alt'], lang))}">
        <figcaption>{h(L(adult_shot['title'], lang))}</figcaption>
      </figure>
      <figure class="about-shot side">
        <img src="{asset('img/screens/kids-today.png')}" width="720" height="1507" loading="lazy" decoding="async"
             alt="{h(L(kids_shot['alt'], lang))}">
        <figcaption>{h(L(kids_shot['title'], lang))}</figcaption>
      </figure>
    </div>
  </div>
</section>

<section class="section-tight">
  <div class="wrap editorial">
    <div class="prose">
      <span class="eyebrow">{h(L(T("Mission", "مأموریت"), lang))}</span>
      <h2>{h(L(product.MISSION['heading'], lang))}</h2>
      {''.join(f'<p>{h(L(p, lang))}</p>' for p in product.MISSION['body'])}
      <p>{h(L(product.PROBLEM['body'], lang))}</p>
    </div>
    <aside class="editorial-aside">
      <div class="callout">
        <b>{h(L(T("What it refuses to do", "چه کاری را نمی‌پذیرد"), lang))}</b>
        {h(L(T(
          " It does not promise fluency in a month, it does not score speaking it cannot hear, and it does "
          "not claim a CEFR band the answers do not support. Those are limits, and they are on the page "
          "rather than in a footnote.",
          " یک‌ماهه روان شدن را وعده نمی‌دهد، گفتاری را که نمی‌شنود امتیاز نمی‌دهد، و سطح CEFR را که پاسخ‌ها "
          "پشتیبانی نمی‌کنند ادعا نمی‌کند. این‌ها محدودیت‌اند و روی صفحه آمده‌اند، نه در پانویس."), lang))}
      </div>
    </aside>
  </div>
</section>

<section class="section-tight">
  <div class="wrap editorial">
    <div class="prose">
      <span class="eyebrow">{h(L(T("Vision", "چشم‌انداز"), lang))}</span>
      <h2>{h(L(story.VISION['heading'], lang))}</h2>
      {''.join(f'<p>{h(L(p, lang))}</p>' for p in story.VISION['body'])}
    </div>
    <aside class="editorial-aside">
      <div class="kv-card card reveal">
        <h3>{h(L(T("What the direction depends on", "مسیر به چه چیزی وابسته است"), lang))}</h3>
        <ul class="feature-list">
          <li>{icon('check')}<span>{h(L(T("A shared identity service for both products", "سرویس هویت مشترک برای هر دو محصول"), lang))}</span></li>
          <li>{icon('check')}<span>{h(L(T("One signed entitlement record the app can read offline", "یک سابقهٔ دسترسی امضاشده که برنامه آفلاین بخواند"), lang))}</span></li>
          <li>{icon('check')}<span>{h(L(T("Approved prices and a payment provider, before any checkout", "قیمت‌های تصویب‌شده و درگاه پرداخت، پیش از هر پرداخت"), lang))}</span></li>
        </ul>
        <p class="mt-2">{arrow_link(url('roadmap', lang), L(T("Read the roadmap", "نقشهٔ راه را بخوانید"), lang))}</p>
      </div>
    </aside>
  </div>
</section>

{section(
    {'lang': lang, 'eyebrow': T('Our approach', 'رویکرد ما'),
     'title': T('Six decisions that shape the product', 'شش تصمیم که محصول را شکل می‌دهند'),
     'body': T('Each one is visible in the shipped app, not only in this sentence.',
               'هر یک در برنامهٔ منتشرشده دیده می‌شود، نه فقط در همین جمله.')},
    f'<div class="grid g2">{principles}</div>',
)}

<section class="section-tight">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(T("Two experiences", "دو تجربه"), lang))}</span>
      <h2>{h(L(T("The same account, two deliberately different interfaces", "همان حساب، دو رابط آگاهانه متفاوت"), lang))}</h2>
      <p class="lede">{h(L(T(
        "Age decides which one opens. Kids is not a smaller adult app and the adult app is not a Kids mode "
        "with the colours off — they were designed for different readers.",
        "سن تعیین می‌کند کدام باز شود. کودکان نسخهٔ کوچک‌تر برنامهٔ بزرگسالان نیست و برنامهٔ بزرگسالان حالت "
        "کودکان با رنگ‌های خاموش نیست — برای دو خوانندهٔ متفاوت طراحی شده‌اند."), lang))}</p>
    </div>
    <div class="experiences">{experiences}</div>
    <p class="small muted mt-3">{h(L(T(
      "Screenshots are captured from the running app; the full set is on the screens page.",
      "تصاویر از برنامهٔ در حال اجرا گرفته شده‌اند؛ مجموعهٔ کامل در صفحهٔ تصاویر است."), lang))}
      {arrow_link(url('showcase', lang), L(T("See every screen", "همهٔ تصاویر را ببینید"), lang))}</p>
  </div>
</section>

{section(
    {'lang': lang, 'eyebrow': T('Development philosophy', 'فلسفهٔ توسعه'),
     'title': T('How it is made, and what is checked before it ships', 'چگونه ساخته می‌شود و پیش از انتشار چه چیزی بررسی می‌شود')},
    f'<div class="dev-grid">{development}</div>',
)}

<section class="section-tight">
  <div class="wrap grid g2">
    <article class="prose card reveal">
      <span class="eyebrow">{h(L(story.TEAM['heading'], lang))}</span>
      <h2>{h(L(T("Small, independent, and on the record", "کوچک، مستقل و ثبت‌شده"), lang))}</h2>
      {''.join(f'<p>{h(L(p, lang))}</p>' for p in story.TEAM['body'])}
      <p>{arrow_link(site.SITE['repo'], L(story.TEAM['link'], lang))}</p>
    </article>
    <article class="prose card reveal">
      <span class="eyebrow">{h(L(T("Brand story", "داستان برند"), lang))}</span>
      <h2>{h(L(story.STORY['heading'], lang))}</h2>
      {''.join(f'<p>{h(L(p, lang))}</p>' for p in story.STORY['body'])}
    </article>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="callout">
      <b>{h(L(T("The application teaches. The website presents.", "برنامه درس می‌دهد. وب‌سایت معرفی می‌کند."), lang))}</b>
      {h(L(T(
        " Fluentify the app is an offline Android and desktop application with its own device-local account. "
        "Fluentify the website is this site: product information, a roadmap, a journal, support pages and "
        "website accounts. They share a name, a mascot and a palette — and, for now, they do not share an "
        "account.",
        " برنامهٔ Fluentify یک برنامهٔ آفلاین اندروید و رایانه با حساب محلی روی دستگاه است. وب‌سایت Fluentify "
        "همین سایت است: معرفی محصول، نقشهٔ راه، ژورنال، صفحه‌های پشتیبانی و حساب‌های وب‌سایت. نام، شخصیت و رنگ "
        "را شریک‌اند — و فعلاً حساب را نه."), lang))}
    </div>
  </div>
</section>

<section class="section-tight" id="contact">
  <div class="wrap">
    <div class="grid g2">
      <article class="card reveal">
        <div class="icon-tile steel">{icon("mail")}</div>
        <h3>{h(L(T("Talk to the project", "گفت‌وگو با پروژه"), lang))}</h3>
        <p>{h(L(T(
          "The contact page explains what can be received today, where a message actually goes, and which "
          "questions the help centre already answers.",
          "صفحهٔ تماس توضیح می‌دهد امروز چه چیزی دریافت می‌شود، پیام واقعاً کجا می‌رود و کدام پرسش‌ها را "
          "مرکز راهنما از پیش پاسخ داده است."), lang))}</p>
        <p class="mt-2">{arrow_link(url('contact', lang), L(T("Contact and support", "تماس و پشتیبانی"), lang))}</p>
      </article>
      <article class="card reveal">
        <div class="icon-tile small">{icon("book")}</div>
        <h3 class="mt-2">{h(L(T("Read before you ask", "پیش از پرسیدن بخوانید"), lang))}</h3>
        <p>{h(L(T(
          "The help centre holds every published answer, with a review date and the topic it belongs to; the "
          "resources page is the directory of everything about running the product.",
          "مرکز راهنما هر پاسخ منتشرشده را با تاریخ بازبینی و موضوعش نگه می‌دارد؛ صفحهٔ منابع فهرست هر چیزی "
          "است که به استفاده از محصول مربوط است."), lang))}</p>
        <p class="mt-2">{arrow_link(url('faq', lang), L(T("Open the help centre", "باز کردن مرکز راهنما"), lang))}</p>
      </article>
    </div>
  </div>
</section>
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "About Fluentify — mission, vision and how it is built",
        "دربارهٔ Fluentify — مأموریت، چشم‌انداز و چگونه ساخته می‌شود",
        "What Fluentify is, why it exists, where it is going, how Kids and Adults differ, and who builds it — "
        "with no invented team, dates or credentials.",
        "Fluentify چیست، چرا وجود دارد، به کجا می‌رود، کودکان و بزرگسالان چه تفاوتی دارند و چه کسی می‌سازدش — "
        "بی‌تیم، تاریخ یا مدرک ساختگی.",
    )
    return page_shell(lang, "about", title, desc, body)


# --------------------------------------------------------------- legal pages
def _legal_page(lang, slug, title_pair, intro, sections, desc_pair):
    toc = "".join(
        f'<li><a href="#{s["id"]}">{h(L(s["title"], lang))}</a></li>' for s in sections
    )
    body = page_header(
        lang, slug,
        T("Legal", "حقوقی"),
        title_pair[0] if lang == "en" else title_pair[1],
        intro,
        title_pair[0] if lang == "en" else title_pair[1],
    ) + f"""
<section class="section-tight">
  <div class="wrap-narrow">
    <div class="legal-meta">
      <span>{h(L(legal.REVIEWED, lang))}</span>
      <span>{h(L(T("Version 1.0 · last updated 28 November 2026",
                   "نسخهٔ ۱٫۰ · آخرین به‌روزرسانی ۲۸ نوامبر ۲۰۲۶"), lang))}</span>
      <span>{h(L(T("Applies to this website only", "فقط برای این وب‌سایت"), lang))}</span>
      <span><a href="{url('terms' if slug == 'privacy' else 'privacy', lang)}">{h(L(T("Also read the other document", "سند دیگر را هم بخوانید"), lang))}</a></span>
    </div>
    <nav class="toc" aria-label="{h(L(T('Contents', 'فهرست'), lang))}">
      <b>{h(L(T("On this page", "در این صفحه"), lang))}</b>
      <ol>{toc}</ol>
    </nav>
    <div class="prose">
      {''.join(
          f'<h2 id="{s["id"]}">{h(L(s["title"], lang))}</h2>' +
          ''.join(f'<p>{h(L(p, lang))}</p>' for p in s["body"])
          for s in sections
      )}
      <p class="note mt-4">{h(L(T(
        "Written to match how the site behaves today. If a sentence here stops being true, the sentence changes "
        "first and the feature second.",
        "نوشته‌شده تا با رفتار امروز سایت بخواند. اگر جمله‌ای اینجا دیگر درست نباشد، اول جمله عوض می‌شود و بعد "
        "ویژگی."), lang))}</p>
    </div>
  </div>
</section>"""
    title, desc = meta(
        lang,
        f"{title_pair[0]} — Fluentify",
        f"{title_pair[1]} — Fluentify",
        desc_pair[0],
        desc_pair[1],
    )
    # site.js is needed even on a legal page: it runs the header menu on narrow
    # screens. Nothing here opts into auth.js.
    return page_shell(lang, slug, title, desc, body)


def privacy(lang):
    return _legal_page(
        lang, "privacy",
        ("Privacy policy", "سیاست حفظ حریم خصوصی"),
        legal.PRIVACY_INTRO, legal.PRIVACY,
        ("What this website stores, where it is kept, how children's accounts are handled, and why no analytics "
         "are used.",
         "این وب‌سایت چه نگه می‌دارد، کجا نگه می‌دارد، حساب کودکان چگونه اداره می‌شود و چرا هیچ تحلیلی به کار نمی‌رود."),
    )


def terms(lang):
    return _legal_page(
        lang, "terms",
        ("Terms of service", "شرایط استفاده"),
        legal.TERMS_INTRO, legal.TERMS,
        ("The terms for using this website: accounts, acceptable use, plans, availability and ownership.",
         "شرایط استفاده از این وب‌سایت: حساب‌ها، استفادهٔ مجاز، طرح‌ها، دسترس‌پذیری و مالکیت."),
    )
