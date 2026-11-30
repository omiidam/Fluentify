"""The features page.

Read as a dossier rather than a card wall: a numbered contents panel in the
hero, four chapters that explain what a learner gets and why it matters, three
real screens shown full bleed, the two experiences side by side, and an honest
note about what the website itself does not do.

Every capability comes from `content/product.py`; nothing here is new product
copy, and nothing claims a feature that is not in the shipped build.
"""

from __future__ import annotations

from content import features as copy
from content import product, site
from content.site import T

from build import asset, cta_band, h, icon, L, page_shell, shot_figure, url
from home_page import facts_strip

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def num(value: int, lang: str) -> str:
    text = f"{value:02d}"
    return text.translate(FA_DIGITS) if lang == "fa" else text


def count_label(total: int, lang: str) -> str:
    if lang == "fa":
        return f"{total} قابلیت".translate(FA_DIGITS)
    return f"{total} capabilities"


def screen(*names: str) -> list[dict]:
    by_src = {s["src"]: s for s in site.SCREENS}
    return [by_src[name] for name in names if name in by_src]


# ---------------------------------------------------------------------- hero
def hero(lang: str) -> str:
    entries = "".join(
        f"""
        <li>
          <a class="feat-toc-link" href="#{g['id']}">
            <span class="feat-toc-num" aria-hidden="true">{num(idx + 1, lang)}</span>
            <span class="feat-toc-text">
              <b>{h(L(g['title'], lang))}</b>
              <span>{h(L(copy.KICKERS[g['id']], lang))} · {h(count_label(len(g['items']), lang))}</span>
            </span>
            {icon("arrow")}
          </a>
        </li>"""
        for idx, g in enumerate(product.FEATURE_GROUPS)
    )
    return f"""
<section class="feat-hero">
  <div class="wrap">
    <div class="feat-hero-grid">
      <div class="feat-hero-copy">
        <div class="breadcrumb">
          <a href="{url('', lang)}">{h(L(T("Home", "خانه"), lang))}</a>
          <span aria-hidden="true">/</span> {h(L(T("Features", "امکانات"), lang))}
        </div>
        <span class="eyebrow">{h(L(copy.PAGE['eyebrow'], lang))}</span>
        <h1>{h(L(T("Everything the app actually does", "هر کاری که برنامه در واقع انجام می‌دهد"), lang))}</h1>
        <p class="lede">{h(L(copy.PAGE['lede'], lang))}</p>
        <div class="btn-row mt-3">
          <a class="btn btn-primary" href="{url('download', lang)}">{icon("download")}{h(L(copy.PAGE['get'], lang))}</a>
          <a class="btn btn-ghost" href="{url('showcase', lang)}">{h(L(copy.PAGE['screens_cta'], lang))}</a>
        </div>
        <p class="feat-claim">{icon("shield")}<span>{h(L(copy.PAGE['claim'], lang))}</span></p>
      </div>
      <nav class="feat-toc" aria-label="{h(L(copy.PAGE['toc'], lang))}">
        <p class="feat-toc-head">{h(L(copy.PAGE['toc'], lang))}</p>
        <ol>{entries}</ol>
      </nav>
    </div>
    {facts_strip(lang)}
  </div>
</section>"""


# ------------------------------------------------------------------ chapters
def chapter(lang: str, group: dict, idx: int) -> str:
    items = "".join(
        f"""
        <li class="feat-item">
          <span class="feat-item-num" aria-hidden="true">{num(n + 1, lang)}</span>
          <div class="feat-item-body">
            <h3>{h(L(item['name'], lang))}</h3>
            <p>{h(L(item['text'], lang))}</p>
          </div>
        </li>"""
        for n, item in enumerate(group["items"])
    )
    return f"""
<section class="feat-chapter" id="{group['id']}" aria-labelledby="{group['id']}-title">
  <div class="wrap feat-chapter-grid">
    <div class="feat-chapter-head">
      <span class="feat-chapter-kicker">
        <span aria-hidden="true">{num(idx + 1, lang)}</span>
        <span aria-hidden="true" class="feat-sep"></span>
        {h(L(copy.KICKERS[group['id']], lang))}
      </span>
      <div class="icon-tile {group['tone']}">{icon(group['icon'])}</div>
      <h2 id="{group['id']}-title">{h(L(group['title'], lang))}</h2>
      <p>{h(L(group['body'], lang))}</p>
      <p class="feat-chapter-count">
        <i class="feat-dot" aria-hidden="true"></i>
        {h(L(T("In the current build", "در نسخهٔ کنونی برنامه"), lang))}
        <span aria-hidden="true">·</span>
        {h(count_label(len(group["items"]), lang))}
      </p>
    </div>
    <ol class="feat-items">{items}</ol>
  </div>
</section>"""


# ------------------------------------------------------------------ inside
def inside(lang: str) -> str:
    cards = "".join(
        f'<div class="feat-shot">{shot_figure(shot, lang)}</div>'
        for shot in screen("vocabulary.png", "grammar.png", "level.png")
    )
    return f"""
<section class="section feat-inside" aria-labelledby="feat-inside-title">
  <div class="wrap">
    <div class="feat-inside-head">
      <div>
        <span class="eyebrow">{h(L(copy.PAGE['inside_eyebrow'], lang))}</span>
        <h2 id="feat-inside-title">{h(L(copy.PAGE['inside_title'], lang))}</h2>
      </div>
      <p class="lede">{h(L(copy.PAGE['inside_body'], lang))}</p>
    </div>
    <div class="feat-shots">{cards}</div>
  </div>
</section>"""


# ------------------------------------------------------------- experiences
def experiences(lang: str) -> str:
    panels = "".join(
        f"""
      <article class="feat-exp feat-exp-{e['id']}">
        <div class="feat-exp-copy">
          <span class="pill {'gold' if e['id'] == 'adults' else 'slate'}">{h(L(e['tag'], lang))}</span>
          <h3>{h(L(e['title'], lang))}</h3>
          <p>{h(L(e['body'], lang))}</p>
          <ul class="feature-list">{''.join(f'<li>{icon("check")}<span>{h(L(p, lang))}</span></li>' for p in e['points'])}</ul>
          <a class="link-arrow mt-2" href="{url('showcase', lang)}">{h(L(copy.PAGE['exp_link'], lang))}{icon("arrow")}</a>
        </div>
        <div class="feat-exp-visual">
          <figure class="feat-exp-shot">
            <img src="{asset('img/screens/' + e['shot'])}" width="430" height="900"
                 alt="{h(L(e['alt'], lang))}" loading="lazy" decoding="async">
          </figure>
        </div>
      </article>"""
        for e in product.EXPERIENCES
    )
    return f"""
<section class="section feat-experiences" aria-labelledby="feat-exp-title">
  <div class="wrap">
    <div class="section-head">
      <span class="eyebrow">{h(L(copy.PAGE['exp_eyebrow'], lang))}</span>
      <h2 id="feat-exp-title">{h(L(copy.PAGE['exp_title'], lang))}</h2>
      <p class="lede">{h(L(copy.PAGE['exp_body'], lang))}</p>
    </div>
    <div class="feat-exp-grid">{panels}</div>
  </div>
</section>"""


# ------------------------------------------------------------------ closing
def closing(lang: str) -> str:
    cards = "".join(
        f"""
      <a class="feat-next-card" href="{url(item['href'], lang)}">
        <div class="icon-tile small">{icon(item['icon'])}</div>
        <b>{h(L(item['title'], lang))}</b>
        <span class="feat-next-text">{h(L(item['text'], lang))}</span>
        <span class="feat-next-more">{h(L(item['link'], lang))}{icon("arrow")}</span>
      </a>"""
        for item in copy.PAGE["next"]
    )
    return f"""
<section class="section-tight feat-closing">
  <div class="wrap">
    <div class="callout feat-callout">
      <b>{h(L(copy.PAGE['honest_title'], lang))}</b>
      {h(L(copy.PAGE['honest_body'], lang))}
    </div>
    <div class="feat-next-head">
      <span class="eyebrow">{h(L(copy.PAGE['next_eyebrow'], lang))}</span>
      <h2>{h(L(copy.PAGE['next_title'], lang))}</h2>
    </div>
    <div class="feat-next-grid">{cards}</div>
  </div>
</section>"""


def features(lang: str) -> str:
    chapters = []
    for idx, group in enumerate(product.FEATURE_GROUPS):
        chapters.append(chapter(lang, group, idx))
        if group["id"] == "language":
            chapters.append(inside(lang))

    body = (
        hero(lang)
        + "".join(chapters)
        + experiences(lang)
        + closing(lang)
        + cta_band(lang)
    )
    title, desc = (
        ("Features — Fluentify", "The learning path, level check, 70,392-entry dictionary, grammar, reading, "
         "listening, stories, practice drills and the record that keeps them together.")
        if lang == "en"
        else ("امکانات — Fluentify", "مسیر یادگیری، سنجش سطح، واژه‌نامه‌ای با ۷۰٬۳۹۲ مدخل، دستور زبان، "
              "خواندن، شنیدن، داستان، تمرین‌ها و سندی که همه را کنار هم نگه می‌دارد.")
    )
    return page_shell(lang, "features", title, desc, body)
