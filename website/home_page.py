"""The landing page.

Structure follows the marketing brief: a screenshot-led hero, a two-audience
selector, an interactive walkthrough of real screens, the progress path, a bento
grid of capabilities, evidence, roadmap, questions and one closing action.
Every screenshot is an actual capture; every number is a fact from site.py.
"""

from __future__ import annotations

import json

from content import home as landing, product, site
from content.site import T

from build import asset, cta_band, h, icon, L, page_shell, url


# ------------------------------------------------------------------- helpers
def facts_strip(lang: str) -> str:
    cells = "".join(
        f'<div class="fact"><b>{h(f["value"])}</b>'
        f'<span>{h(L(f["label"], lang))}</span>'
        f'<i>{h(L(f["note"], lang))}</i></div>'
        for f in site.FACTS
    )
    return f'<div class="facts reveal">{cells}</div>'


def audience_switch(lang: str) -> str:
    tabs, panels = [], []
    for idx, item in enumerate(landing.AUDIENCES["items"]):
        selected = idx == 0
        tabs.append(
            f'<button class="switch-btn" type="button" role="tab" id="aud-tab-{item["id"]}" '
            f'data-target="aud-{item["id"]}" aria-selected="{"true" if selected else "false"}" '
            f'tabindex="{0 if selected else -1}" aria-controls="aud-{item["id"]}">'
            f'{icon(item["icon"])}<span>{h(L(item["tab"], lang))}</span></button>'
        )
        points = "".join(f"<li>{icon('check')}<span>{h(L(p, lang))}</span></li>" for p in item["points"])
        panels.append(f"""
      <div class="panel aud-panel aud-{item['tone']}" id="aud-{item['id']}" role="tabpanel"
           aria-labelledby="aud-tab-{item['id']}" tabindex="0"{' hidden' if not selected else ''}>
        <div class="aud-copy">
          <span class="tag">{h(L(item['tag'], lang))}</span>
          <h3>{h(L(item['title'], lang))}</h3>
          <p>{h(L(item['body'], lang))}</p>
          <ul class="feature-list">{points}</ul>
          <a class="link-arrow mt-2" href="{url(item['href'], lang)}#{item['anchor']}">
            {h(L(item['cta'], lang))}{icon('arrow')}</a>
        </div>
        <div class="aud-visual">
          <figure class="aud-shot aud-shot-main">
            <img src="{asset('img/screens/' + item['shot'])}" width="430" height="900"
                 alt="{h(L(item['shot_alt'], lang))}" loading="lazy" decoding="async">
          </figure>
          <figure class="aud-shot aud-shot-small">
            <img src="{asset('img/screens/' + item['small_shot'])}" width="430" height="900"
                 alt="{h(L(item['small_alt'], lang))}" loading="lazy" decoding="async">
          </figure>
        </div>
      </div>""")

    return f"""
<div class="switch" data-gallery>
  <div class="switch-bar" role="tablist" aria-label="{h(L(T("Learning experience", "تجربهٔ یادگیری"), lang))}">
    {''.join(tabs)}
  </div>
  {''.join(panels)}
</div>"""


def inside_showcase(lang: str) -> str:
    tabs, slides = [], []
    for idx, item in enumerate(landing.INSIDE["items"]):
        selected = idx == 0
        tabs.append(f"""
      <button class="inside-item" type="button" role="tab" id="inside-tab-{item['id']}"
              data-shot="{item['id']}" aria-selected="{"true" if selected else "false"}"
              tabindex="{0 if selected else -1}" aria-controls="inside-stage">
        <span class="inside-num" aria-hidden="true">{idx + 1:02d}</span>
        <span class="inside-text"><b>{h(L(item['title'], lang))}</b>
          <span>{h(L(item['text'], lang))}</span></span>
      </button>""")
        slides.append(f"""
        <figure class="inside-slide" data-shot-img="{item['id']}"{' hidden' if not selected else ''}>
          <img src="{asset('img/screens/' + item['src'])}" width="720" height="1507"
               alt="{h(L(item['alt'], lang))}"{' fetchpriority="high"' if selected else ' loading="lazy"'}
               decoding="async">
        </figure>""")

    return f"""
<section class="section inside" id="inside">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(landing.INSIDE['eyebrow'], lang))}</span>
      <h2>{h(L(landing.INSIDE['heading'], lang))}</h2>
      <p class="lede">{h(L(landing.INSIDE['lede'], lang))}</p>
    </div>
    <div class="inside-grid" data-inside>
      <div class="inside-list" role="tablist" aria-orientation="vertical"
           aria-label="{h(L(T("App screens", "صفحه‌های برنامه"), lang))}">
        {''.join(tabs)}
      </div>
      <div class="inside-stage" id="inside-stage" role="tabpanel" tabindex="0"
           aria-labelledby="inside-tab-{landing.INSIDE['items'][0]['id']}">
        <div class="inside-frame">{''.join(slides)}</div>
      </div>
    </div>
  </div>
</section>"""


def journey(lang: str) -> str:
    steps = "".join(f"""
      <li class="journey-step reveal">
        <span class="journey-num" aria-hidden="true">{i + 1:02d}</span>
        <figure class="journey-shot">
          <img src="{asset('img/screens/' + s['src'])}" width="430" height="700"
               alt="{h(L(s['alt'], lang))}" loading="lazy" decoding="async">
        </figure>
        <h3>{h(L(s['title'], lang))}</h3>
        <p>{h(L(s['text'], lang))}</p>
      </li>""" for i, s in enumerate(landing.JOURNEY["steps"]))

    return f"""
<section class="section journey-section">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(landing.JOURNEY['eyebrow'], lang))}</span>
      <h2>{h(L(landing.JOURNEY['heading'], lang))}</h2>
      <p class="lede">{h(L(landing.JOURNEY['lede'], lang))}</p>
    </div>
    <ol class="journey">{steps}</ol>
  </div>
</section>"""


def bento(lang: str) -> str:
    cards = []
    for c in landing.BENTO["cards"]:
        shot = ""
        if c.get("shot"):
            shot = (
                f'<figure class="bento-shot"><img src="{asset("img/screens/" + c["shot"])}" '
                f'width="430" height="700" alt="{h(L(c["alt"], lang))}" loading="lazy" decoding="async"></figure>'
            )
        link = ""
        if c.get("href"):
            link = (
                f'<a class="link-arrow bento-link" href="{url(c["href"], lang)}#{c["anchor"]}">'
                f'{h(L(c["link"], lang))}{icon("arrow")}</a>'
            )
        cards.append(f"""
      <article class="bento-card b-{c['span']}" id="bento-{c['id']}">
        <div class="icon-tile small {c['tone']}">{icon(c['icon'])}</div>
        <h3>{h(L(c['title'], lang))}</h3>
        <p>{h(L(c['text'], lang))}</p>
        {link}{shot}
      </article>""")

    return f"""
<section class="section bento-section">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(landing.BENTO['eyebrow'], lang))}</span>
      <h2>{h(L(landing.BENTO['heading'], lang))}</h2>
      <p class="lede">{h(L(landing.BENTO['lede'], lang))}</p>
    </div>
    <div class="bento">{''.join(cards)}</div>
    <div class="btn-row mt-3">
      <a class="btn btn-ghost" href="{url('features', lang)}">{icon('grid')}
        {h(L(T("All features in detail", "همهٔ امکانات با جزئیات"), lang))}</a>
    </div>
  </div>
</section>"""


def evidence(lang: str) -> str:
    items = "".join(f"""
      <div class="evidence-item">
        <span class="evidence-icon">{icon(i['icon'])}</span>
        <b>{h(L(i['title'], lang))}</b>
        <p>{h(L(i['text'], lang))}</p>
      </div>""" for i in landing.EVIDENCE["items"])

    return f"""
<section class="section">
  <div class="wrap">
    <div class="evidence reveal">
      <div class="evidence-head">
        <span class="eyebrow light">{h(L(landing.EVIDENCE['eyebrow'], lang))}</span>
        <h2>{h(L(landing.EVIDENCE['heading'], lang))}</h2>
        <p>{h(L(landing.EVIDENCE['lede'], lang))}</p>
      </div>
      <div class="evidence-grid">{items}</div>
      <a class="link-arrow evidence-link" href="{url('roadmap', lang)}">
        {h(L(T("Read the roadmap and the limits", "نقشهٔ راه و محدودیت‌ها را بخوانید"), lang))}{icon('arrow')}</a>
    </div>
  </div>
</section>"""


def roadmap_col(lang: str, column: dict, limit: int = 2) -> str:
    rows = "".join(
        f'<div class="road-item"><span class="tag">{h(L(i["when"], lang))}</span>'
        f'<b>{h(L(i["title"], lang))}</b><p>{h(L(i["text"], lang))}</p></div>'
        for i in column["items"][:limit]
    )
    return (
        f'<div class="road-col" data-road-group="{column["group"]}">'
        f'<div class="road-head"><span class="status-dot status-{column["status"]}"></span>'
        f'<h3>{h(L(column["title"], lang))}</h3></div>{rows}</div>'
    )


# ---------------------------------------------------------------------- page
def home_page(lang: str) -> str:
    hero = landing.HERO
    title = (
        f'{h(L(hero["title_before"], lang))} '
        f'<span class="accent">{h(L(hero["title_accent"], lang))}</span>{h(L(hero["title_after"], lang))}'
    )
    notes = "".join(
        f"<span>{icon('check')}{h(L(n, lang))}</span>" for n in hero["notes"]
    )
    audiences = audience_switch(lang)
    meta_description = T(
        "Fluentify is a bilingual English-learning app for Persian speakers: a CEFR path, a real level check, "
        "vocabulary, grammar, reading and practice that work offline, plus a separate experience for children.",
        "Fluentify برنامه‌ای دوزبانه برای یادگیری انگلیسی فارسی‌زبانان است: مسیر CEFR، سنجش سطح واقعی، "
        "واژگان، دستور زبان، خواندن و تمرینی که آفلاین کار می‌کند، به‌همراه تجربه‌ای جدا برای کودکان.",
    )

    body = f"""
<section class="hero">
  <div class="hero-bg" aria-hidden="true">
    <span class="blob b1"></span><span class="blob b2"></span><span class="blob b3"></span>
  </div>
  <div class="wrap hero-grid">
    <div class="hero-content">
      <span class="eyebrow">{h(L(hero["eyebrow"], lang))}</span>
      <h1>{title}</h1>
      <p class="hero-sub">{h(L(hero["sub"], lang))}</p>
      <div class="btn-row">
        <a class="btn btn-primary btn-lg" href="{url('download', lang)}">
          {icon('download')}{h(L(hero["cta_primary"], lang))}</a>
        <a class="btn btn-ghost btn-lg" href="{url('features', lang)}">
          {h(L(hero["cta_secondary"], lang))}{icon('arrow')}</a>
      </div>
      <div class="hero-note">{notes}</div>
    </div>
    <div class="hero-stage">
      <div class="fox-note">
        <img src="{asset('img/fox-face.png')}" width="56" height="56" alt="" aria-hidden="true">
        <span>{h(L(hero["fox_note"], lang))}</span>
      </div>
      <figure class="device device-phone hero-phone hero-phone-main">
        <div class="screen"><img src="{asset('img/screens/today.png')}" width="720" height="1507"
             alt="{h(L(hero["hero_alt"], lang))}" fetchpriority="high" decoding="async"></div>
      </figure>
      <figure class="device device-phone hero-phone hero-phone-side">
        <div class="screen"><img src="{asset('img/screens/kids-today.png')}" width="720" height="1507"
             alt="{h(L(hero["kids_alt"], lang))}" loading="lazy" decoding="async"></div>
      </figure>
      <div class="hero-chip">
        {icon('measure')}<span>{h(L(T("Level check + certificate", "سنجش سطح + گواهی"), lang))}</span>
      </div>
    </div>
  </div>
  <div class="wrap">{facts_strip(lang)}</div>
</section>

<section class="section-tight meet">
  <div class="wrap-narrow">
    <h2>{h(L(T("An English tutor that fits in a pocket — and asks nothing of the network.",
              "آموزگار انگلیسی‌ای که در جیب جا می‌شود — و چیزی از اینترنت نمی‌خواهد."), lang))}</h2>
    <p>{h(L(product.WHAT_IS["body"][0], lang))}</p>
    <p>{h(L(product.WHAT_IS["body"][1], lang))}</p>
    <a class="link-arrow" href="{url('about', lang)}">
      {h(L(T("Why Fluentify exists", "چرا Fluentify هست"), lang))}{icon('arrow')}</a>
  </div>
</section>

<section class="section audience" id="experiences">
  <div class="wrap">
    <div class="section-head center">
      <span class="eyebrow">{h(L(landing.AUDIENCES['eyebrow'], lang))}</span>
      <h2>{h(L(landing.AUDIENCES['heading'], lang))}</h2>
      <p class="lede">{h(L(landing.AUDIENCES['lede'], lang))}</p>
    </div>
    {audiences}
  </div>
</section>

{inside_showcase(lang)}

{journey(lang)}

{bento(lang)}

{evidence(lang)}

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(T("Development", "توسعه"), lang))}</span>
      <h2>{h(L(T("Where the product is", "محصول کجاست"), lang))}</h2>
      <p class="lede">{h(L(product.ROADMAP_NOTE, lang))}</p>
    </div>
    <div class="road-cols">{''.join(roadmap_col(lang, c) for c in product.ROADMAP)}</div>
    <div class="btn-row mt-3">
      <a class="btn btn-ghost" href="{url('roadmap', lang)}">
        {h(L(T("Read the full roadmap", "نقشهٔ راه کامل را بخوانید"), lang))}{icon('arrow')}</a>
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(T("Questions", "پرسش‌ها"), lang))}</span>
      <h2>{h(L(T("Straight answers", "پاسخ‌های روشن"), lang))}</h2>
    </div>
    <div class="grid g2">
      {''.join(
          f'<details class="qa reveal"><summary>{h(L(q["q"], lang))}</summary>'
          f'<div class="a">{h(L(q["a"], lang))}</div></details>'
          for q in site.FAQ[:6]
      )}
    </div>
    <div class="btn-row mt-3">
      <a class="btn btn-ghost" href="{url('faq', lang)}">
        {h(L(T("See every answer in the help centre", "همهٔ پاسخ‌ها را در مرکز راهنما ببینید"), lang))}{icon('arrow')}</a>
    </div>
  </div>
</section>

{cta_band(lang)}
"""

    title_tag, desc = (
        ("Fluentify — build the English you can actually use", meta_description[0])
        if lang == "en"
        else ("Fluentify — انگلیسی‌ای که واقعاً به کارتان می‌آید", meta_description[1])
    )
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "Fluentify",
                "applicationCategory": "EducationalApplication",
                "operatingSystem": "Android, Linux, macOS, Windows",
                "inLanguage": ["en", "fa"],
                "description": desc,
                "offers": {"@type": "Offer", "price": "0"},
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": L(q["q"], "en"),
                        "acceptedAnswer": {"@type": "Answer", "text": L(q["a"], "en")},
                    }
                    for q in site.FAQ[:6]
                ],
            },
        ],
    }
    return page_shell(
        lang, "", title_tag, desc, body,
        jsonld=jsonld,
        preload_image=asset("img/screens/today.png"),
    )


def home(lang: str) -> str:
    return home_page(lang)
