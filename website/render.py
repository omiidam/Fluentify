"""Page renderers and the build entry point (imported from build.py)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from content import blog, legal, product, site
from content.site import T

from build import (
    ASSETS,
    BASE,
    DIST,
    HERE,
    LANGS,
    PAGES,
    ROOT,
    asset,
    brand,
    cta_band,
    feature_card,
    footer,
    h,
    header,
    icon,
    L,
    other,
    page_header,
    page_shell,
    section,
    shot_figure,
    url,
)

TXT = lambda en, fa: (en, fa)


# ------------------------------------------------------------------- helpers
def meta(lang, title_en, title_fa, desc_en, desc_fa):
    return (title_en if lang == "en" else title_fa), (desc_en if lang == "en" else desc_fa)


def stats_html(lang):
    cells = "".join(
        f'<div class="stat"><b>{h(f["value"])}</b><span>{h(L(f["label"], lang))}</span>'
        f'<span class="muted small">{h(L(f["note"], lang))}</span></div>'
        for f in site.FACTS
    )
    return f'<div class="stats reveal" role="list">{cells}</div>'


def steps_html(lang, items):
    return '<div class="steps">' + "".join(
        f'<div class="step reveal"><h3>{h(L(s["title"], lang))}</h3><p>{h(L(s["text"], lang))}</p></div>'
        for s in items
    ) + "</div>"


def advantages_html(lang):
    return '<div class="grid g4">' + "".join(
        f'<article class="card hover reveal"><div class="icon-tile small">{icon(a["icon"])}</div>'
        f'<h3 class="mt-2">{h(L(a["title"], lang))}</h3><p>{h(L(a["text"], lang))}</p></article>'
        for a in product.ADVANTAGES
    ) + "</div>"


def roadmap_col(lang, column, limit=None):
    items = column["items"][:limit] if limit else column["items"]
    rows = "".join(
        f'<div class="road-item"><span class="tag">{h(L(i["when"], lang))}</span>'
        f'<b>{h(L(i["title"], lang))}</b><p>{h(L(i["text"], lang))}</p></div>'
        for i in items
    )
    return (
        f'<div class="road-col" data-road-group="{column["group"]}">'
        f'<div class="road-head"><span class="status-dot status-{column["status"]}"></span>'
        f'<h3>{h(L(column["title"], lang))}</h3></div>{rows}</div>'
    )


def plan_card(lang, plan, compact=False):
    features = "".join(
        f"<li>{icon('check')}<span>{h(L(f, lang))}</span></li>" for f in plan["features"]
    )
    cta_href = url(plan["cta_href"], lang)
    tone = " btn-gold" if plan["featured"] else ""
    if plan["available"]:
        cta = f'<a class="btn{tone} btn-wide" href="{cta_href}">{h(L(plan["cta"], lang))}</a>'
    else:
        cta = (
            f'<a class="btn btn-ghost btn-wide" href="{cta_href}" aria-disabled="true">'
            f'{h(L(plan["cta"], lang))}</a>'
        )
    flag = (
        f'<span class="plan-flag">{h(L(plan["flag"], lang))}</span>' if plan.get("flag") else ""
    )
    return f"""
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
      </article>"""


def gallery(lang, groups, title, intro=None):
    tabs, panels = [], []
    for idx, (gid, label, shots) in enumerate(groups):
        tabs.append(
            f'<button class="tab" type="button" role="tab" data-target="panel-{gid}" '
            f'aria-selected="{"true" if idx == 0 else "false"}" tabindex="{0 if idx == 0 else -1}" '
            f'aria-controls="panel-{gid}">{h(label)}</button>'
        )
        cards = "".join(shot_figure(s, lang) for s in shots)
        panels.append(
            f'<div class="panel" id="panel-{gid}" role="tabpanel" aria-label="{h(label)}">'
            f'<div class="rail">{cards}</div></div>'
        )
    return f"""
<section class="section-tight" data-gallery>
  <div class="section-head">
    <span class="eyebrow">{h(L(T("Inside Fluentify", "درون Fluentify"), lang))}</span>
    <h2>{h(L(title, lang))}</h2>
    {f'<p class="lede">{h(L(intro, lang))}</p>' if intro else ""}
    <div class="tabs" role="tablist" aria-label="{h(L(T("Screenshot groups", "گروه تصاویر"), lang))}">{''.join(tabs)}</div>
  </div>
  <div class="rail-wrap">{''.join(panels)}</div>
</section>"""


# ---------------------------------------------------------------------- home
from home_page import home  # noqa: E402


# ------------------------------------------------------------------ features
def features(lang):
    groups = []
    for g in product.FEATURE_GROUPS:
        cards = "".join(
            f'<article class="card reveal"><h3>{h(L(i["name"], lang))}</h3><p>{h(L(i["text"], lang))}</p></article>'
            for i in g["items"]
        )
        groups.append(f"""
    <div class="section section-tight" id="{g['id']}">
      <div class="section-head">
        <span class="eyebrow">{h(L(T("Features", "امکانات"), lang))}</span>
        <h2>{h(L(g['title'], lang))}</h2>
        <p class="lede">{h(L(g['body'], lang))}</p>
      </div>
      <div class="grid g2">{cards}</div>
    </div>""")

    body = page_header(
        lang, "features",
        T("Features", "امکانات"),
        T("Everything the app actually does", "هر کاری که برنامه در واقع انجام می‌دهد"),
        T("Grouped the way a learner meets it: structure, language, practice and the record that keeps it all. "
          "Nothing here is a promise of a future release.",
          "همان‌گونه که زبان‌آموز با آن روبه‌رو می‌شود: ساختار، زبان، تمرین و سندی که همه را نگه می‌دارد. "
          "هیچ‌چیز اینجا وعدهٔ نسخهٔ آینده نیست."),
        T("Features", "امکانات"),
    ) + f"""
<div class="wrap">
  <div class="road-filters" role="group" aria-label="{h(L(T("Jump to a group", "رفتن به یک گروه"), lang))}">
    {''.join(f'<a class="chip" href="#{g["id"]}">{h(L(g["title"], lang))}</a>' for g in product.FEATURE_GROUPS)}
  </div>
</div>
{''.join(groups)}
{section(
    {"lang": lang, "title": T("Two experiences, explained", "دو تجربه، با توضیح")},
    '<div class="grid g2" id="adults">' + "".join(
        f'''<article class="card reveal" id="{e['id']}-detail">
          <span class="pill {'gold' if e['id'] == 'adults' else 'slate'}">{h(L(e['tag'], lang))}</span>
          <h3 class="mt-2">{h(L(e['title'], lang))}</h3>
          <p>{h(L(e['body'], lang))}</p>
          <ul class="feature-list">{''.join(f'<li>{icon('check')}<span>{h(L(p, lang))}</span></li>' for p in e['points'])}</ul>
        </article>''' for e in product.EXPERIENCES
    ) + "</div>",
)}
{section(
    {"lang": lang, "title": T("What the website deliberately does not include", "آنچه وب‌سایت آگاهانه ندارد")},
    f'''<div class="callout">
      <b>{h(L(T("No lessons live here.", "هیچ درسی اینجا نیست."), lang))}</b>
      {h(L(T(
        "The website describes the app; it does not teach. Lessons, vocabulary lists, exercises and reading "
        "passages stay in the application, where progress can be recorded and the content can be kept current. "
        "The screenshots on this site are pictures of the interface, not working study material.",
        "وب‌سایت برنامه را معرفی می‌کند؛ درس نمی‌دهد. درس‌ها، فهرست واژه‌ها، تمرین‌ها و متن‌های خواندن در برنامه "
        "می‌مانند، جایی که پیشرفت ثبت می‌شود و محتوا به‌روز می‌ماند. تصاویر این سایت نمای رابط برنامه‌اند، نه "
        "مواد درسی قابل استفاده."), lang))}
    </div>''',
)}
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "Features — Fluentify",
        "امکانات — Fluentify",
        "The learning path, level check, 70,392-entry dictionary, grammar, reading, listening, stories, practice "
        "drills and the record that keeps them together.",
        "مسیر یادگیری، سنجش سطح، واژه‌نامه‌ای با ۷۰٬۳۹۲ مدخل، دستور زبان، خواندن، شنیدن، داستان، تمرین‌ها و "
        "سندی که همه را کنار هم نگه می‌دارد.",
    )
    return page_shell(lang, "features", title, desc, body)


# ------------------------------------------------------------------ showcase
def showcase(lang):
    adults = [s for s in site.SCREENS if s["group"] == "adults" and not s.get("wide")]
    kids = [s for s in site.SCREENS if s["group"] == "kids" and not s.get("wide")]
    body = page_header(
        lang, "showcase",
        T("Screens", "تصاویر"),
        T("Inside Fluentify, screen by screen", "درون Fluentify، صفحه به صفحه"),
        T("Every image on this page was captured from the running application on 28 November 2026, signed in to a "
          "demonstration account. Nothing here is a mockup, a redraw or a stock picture.",
          "هر تصویر این صفحه در ۲۸ نوامبر ۲۰۲۶ از برنامهٔ در حال اجرا و با یک حساب نمایشی گرفته شده است. هیچ‌چیز "
          "اینجا ماکت، بازکشیده یا تصویر آماده نیست."),
        T("Screens", "تصاویر"),
    ) + f"""
<div class="wrap">
  {gallery(lang, [
      ("adults", L(T("Fluentify Adults", "Fluentify Adults"), lang), adults),
      ("kids", L(T("Fluentify Kids", "Fluentify Kids"), lang), kids),
  ], T("Two experiences, one product", "دو تجربه، یک محصول"),
  T("The same header, the same account, two deliberately different interfaces.", "همان سربرگ، همان حساب، دو رابط آگاهانه متفاوت."))}
  <div class="section-tight">
    <div class="section-head">
      <h2>{h(L(T("On a bigger screen", "روی صفحه‌ای بزرگ‌تر"), lang))}</h2>
      <p class="lede">{h(L(T("The desktop build is the same page and the same engine as the APK — this is the Adults home and the Kids home at a wide window size.", "نسخهٔ رایانه همان صفحه و همان موتور APK است — این خانهٔ بزرگسالان و خانهٔ کودکان در پنجره‌ای عریض است."), lang))}</p>
    </div>
    <div class="grid g2">{''.join(shot_figure(x, lang) for x in site.SCREENS if x.get('wide'))}</div>
  </div>
</div>
{section(
    {"lang": lang, "title": T("What these screens are not", "این تصاویر چه چیزی نیستند")},
    f'''<div class="callout">
      {h(L(T(
        "They are pictures, not a demo. The lessons, questions and answers they show belong to the app and are "
        "not interactive here — the website presents the product, the application delivers it. Personal fields "
        "were left at the app's own demonstration values.",
        "این‌ها تصویرند، نه نمایش تعاملی. درس‌ها، پرسش‌ها و پاسخ‌هایی که نشان می‌دهند متعلق به برنامه‌اند و "
        "اینجا تعاملی نیستند — وب‌سایت محصول را معرفی می‌کند و برنامه آن را ارائه می‌دهد. فیلدهای شخصی روی "
        "مقادیر نمایشی خود برنامه مانده‌اند."), lang))}
    </div>''',
)}
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "App screenshots — Fluentify",
        "تصاویر برنامه — Fluentify",
        "Real screenshots of the Fluentify Adults and Kids interfaces: today's English, vocabulary, reading, "
        "the level check and the desktop build.",
        "تصاویر واقعی رابط بزرگسالان و کودکان Fluentify: انگلیسی امروز، واژگان، خواندن، سنجش سطح و نسخهٔ رایانه.",
    )
    return page_shell(lang, "showcase", title, desc, body)


# ------------------------------------------------------------------- roadmap
def roadmap(lang):
    cols = "".join(roadmap_col(lang, c) for c in product.ROADMAP)
    filters = "".join(
        f'<button class="chip" type="button" data-road-filter="{g}" aria-pressed="{"true" if g == "all" else "false"}">'
        f'{h(lbl)}</button>'
        for g, lbl in [
            ("all", L(T("Everything", "همه"), lang)),
            ("done", L(T("Completed", "انجام‌شده"), lang)),
            ("now", L(T("In progress", "در جریان"), lang)),
            ("next", L(T("Planned", "برنامه‌ریزی‌شده"), lang)),
        ]
    )
    body = page_header(
        lang, "roadmap",
        T("Roadmap", "نقشهٔ راه"),
        T("What is finished, what is moving, what is planned", "چه تمام شده، چه در حرکت است، چه برنامه‌ریزی شده"),
        T("Fluentify is developed in the open. This page is the honest state of it, kept in one file so it can be "
          "updated as the product moves.",
          "Fluentify آشکارا توسعه می‌یابد. این صفحه وضعیت صادقانهٔ آن است، در یک فایل نگه داشته شده تا با حرکت "
          "محصول به‌روز شود."),
        T("Roadmap", "نقشهٔ راه"),
    ) + f"""
<section class="section-tight">
  <div class="wrap">
    <div class="road-filters" role="group" aria-label="{h(L(T("Filter by status", "پالایش بر پایهٔ وضعیت"), lang))}">{filters}</div>
    <div class="road-cols">{cols}</div>
    <p class="small muted mt-3">{h(L(product.ROADMAP_NOTE, lang))}</p>
  </div>
</section>
{section(
    {"lang": lang, "title": T("What is deliberately not on this page", "آنچه آگاهانه در این صفحه نیست")},
    f'''<div class="callout warn">
      {h(L(T(
        "No launch dates, no internal ticket references, no security-sensitive detail and no feature that has not "
        "been agreed. A roadmap that promises dates is a marketing document; this one is a status report.",
        "هیچ تاریخ انتشاری، هیچ ارجاع داخلی، هیچ جزئیات امنیتی و هیچ ویژگی توافق‌نشده‌ای اینجا نیست. نقشهٔ راهی "
        "که تاریخ وعده می‌دهد یک سند تبلیغاتی است؛ این یکی گزارش وضعیت است."), lang))}
    </div>''',
)}
{cta_band(lang)}"""
    title, desc = meta(
        lang,
        "Development roadmap — Fluentify",
        "نقشهٔ راه توسعه — Fluentify",
        "Completed, in progress and planned work on Fluentify: the learning path, Kids, the website, accounts, "
        "payments and entitlement sync.",
        "کارهای انجام‌شده، در جریان و برنامه‌ریزی‌شدهٔ Fluentify: مسیر یادگیری، کودکان، وب‌سایت، حساب‌ها، "
        "پرداخت‌ها و همگام‌سازی دسترسی.",
    )
    return page_shell(lang, "roadmap", title, desc, body)


from auth_pages import (  # noqa: E402
    account,
    checkout,
    forgot,
    reset,
    signin,
    signup,
    verify,
)
from builder import build_site  # noqa: E402
from tail import about, download, pricing, privacy, terms  # noqa: E402
from info_pages import blog_index, contact, faq, post, resources_page  # noqa: E402

PAGE_FUNCS = {
    "": home,
    "features": features,
    "showcase": showcase,
    "roadmap": roadmap,
    "pricing": pricing,
    "download": download,
    "about": about,
    "contact": contact,
    "faq": faq,
    "blog": blog_index,
    "resources": resources_page,
    "privacy": privacy,
    "terms": terms,
    "signin": signin,
    "signup": signup,
    "forgot-password": forgot,
    "reset-password": reset,
    "verify-email": verify,
    "account": account,
    "checkout": checkout,
}

for _post in blog.published():
    PAGE_FUNCS["blog/" + _post["slug"]] = (lambda slug: lambda lang: post(lang, slug))(_post["slug"])


def main() -> int:
    return build_site(PAGE_FUNCS)
