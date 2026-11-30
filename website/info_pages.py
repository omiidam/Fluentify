"""Informational pages: Contact, Help centre, Journal and Resources.

These renderers sit on the same shell as every other page — same header,
footer, palette, typography and link checker. They read their copy from
`content/support.py`, `content/blog.py` and `content/resources.py`, so a change
to an answer or a post is a content edit, not a template edit.

Search and filtering are progressive enhancement in assets/js/support.js: every
page is complete and readable with JavaScript off, because the entries are
rendered as ordinary links and <details> elements.
"""

from __future__ import annotations

from build import (
    asset,
    cta_band,
    h,
    icon,
    L,
    page_header,
    page_shell,
    section,
    url,
)
from content import blog, resources, site, support
from content.site import T

# --------------------------------------------------------------------- shared
FA_MONTHS = [
    "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر",
]
EN_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def localize_digits(text: str, lang: str) -> str:
    return text.translate(FA_DIGITS) if lang == "fa" else text


def fmt_date(iso: str, lang: str) -> str:
    """A publication date, written the way each language writes it."""
    try:
        year, month, day = (int(part) for part in iso.split("-"))
    except (ValueError, AttributeError):
        return iso
    if lang == "fa":
        return f"{localize_digits(str(day), lang)} {FA_MONTHS[month - 1]} {localize_digits(str(year), lang)}"
    return f"{day} {EN_MONTHS[month - 1]} {year}"


def reading_time(minutes: int, lang: str) -> str:
    if lang == "fa":
        return f"{localize_digits(str(minutes), lang)} دقیقه مطالعه"
    return f"{minutes} min read"


def pill(text: str, tone: str = "") -> str:
    return f'<span class="pill {"gold" if tone == "gold" else ""}">{h(text)}</span>'


def search_box(lang, input_id: str, label, placeholder, count_id: str | None = None) -> str:
    clear = (
        f'<button class="search-clear" type="button" data-clear="{input_id}" hidden>'
        f'{h(L(T("Clear", "پاک کردن"), lang))}</button>'
    )
    return f"""
    <div class="search-row">
      <div class="search-field">
        {icon("target")}
        <label class="sr-only" for="{input_id}">{h(L(label, lang))}</label>
        <input type="search" id="{input_id}" data-search-input autocomplete="off" spellcheck="false"
               placeholder="{h(L(placeholder, lang))}" aria-describedby="{count_id or input_id + '-hint'}">
        {clear}
      </div>
    </div>"""


def chips(lang, items, attr: str, all_label) -> str:
    out = [
        f'<button class="chip" type="button" {attr}="all" aria-pressed="true">{h(L(all_label, lang))}</button>'
    ]
    for key, label in items:
        out.append(
            f'<button class="chip" type="button" {attr}="{h(key)}" aria-pressed="false">{h(L(label, lang))}</button>'
        )
    return '<div class="filter-row" role="group" aria-label="' + h(L(T("Filter", "پالایش"), lang)) + '">' + "".join(out) + "</div>"


def empty_state(lang, title, body, links: list[tuple[str, object]]) -> str:
    link_html = "".join(
        f'<a class="btn btn-ghost btn-sm" href="{href}">{h(L(label, lang))}</a>' for href, label in links
    )
    return f"""
    <div class="empty-state" hidden>
      <div class="icon-tile steel">{icon("warning")}</div>
      <h3>{h(L(title, lang))}</h3>
      <p>{h(L(body, lang))}</p>
      <div class="btn-row">{link_html}</div>
    </div>"""


# -------------------------------------------------------------------- contact
def contact(lang):
    cats = "".join(
        f'<option value="{cid}">{h(L(label, lang))}</option>' for cid, label in support.CONTACT["categories"]
    )
    channels = "".join(
        f"""<article class="card reveal">
          <div class="icon-tile {c['tone']}">{icon(c['icon'])}</div>
          <h3>{h(L(c['title'], lang))}</h3>
          <p>{h(L(c['body'], lang))}</p>
        </article>"""
        for c in support.CONTACT["channels"]
    )
    verified = f'<p class="small muted">{h(L(support.CONTACT["note"], lang))}</p>'
    body = page_header(
        lang, "contact",
        T("Contact", "تماس"),
        T("How can we help?", "چطور می‌توانیم کمک کنیم؟"),
        T("Questions about the product, a problem with the app, something about an account or a partnership "
          "idea — this page takes all of them, and tells you honestly where each one goes.",
          "پرسش دربارهٔ محصول، مشکلی در برنامه، موضوعی دربارهٔ حساب یا ایده‌ای برای همکاری — این صفحه همه را "
          "می‌گیرد و صادقانه می‌گوید هر یک کجا می‌رود."),
        T("Contact", "تماس"),
    ) + f"""
<section class="section-tight">
  <div class="wrap contact-grid">
    <form class="card contact-form reveal" id="contact-form" novalidate
          data-endpoint="{h(support.CONTACT_ENDPOINT)}"
          data-issues="{h(site.SITE['issues'] + '/new')}"
          data-min-interval="30000" data-lang="{lang}">
      <h2>{h(L(T("Send a message", "فرستادن پیام"), lang))}</h2>
      <p class="small muted">{h(L(support.CONTACT["note"], lang))}</p>

      <div class="field">
        <label for="ct-name">{h(L(T("Full name", "نام کامل"), lang))}</label>
        <input id="ct-name" name="name" type="text" autocomplete="name" maxlength="120"
               aria-describedby="ct-name-error">
        <p class="field-error" id="ct-name-error" hidden></p>
      </div>

      <div class="field">
        <label for="ct-email">{h(L(T("Email address", "نشانی ایمیل"), lang))}</label>
        <input id="ct-email" name="email" type="email" autocomplete="email" maxlength="160" dir="ltr"
               aria-describedby="ct-email-error">
        <p class="field-error" id="ct-email-error" hidden></p>
      </div>

      <div class="field">
        <label for="ct-category">{h(L(T("What is this about?", "موضوع پیام چیست؟"), lang))}</label>
        <select id="ct-category" name="category" aria-describedby="ct-category-error">
          <option value="">{h(L(T("Choose a category", "یک دسته انتخاب کنید"), lang))}</option>
          {cats}
        </select>
        <p class="field-error" id="ct-category-error" hidden></p>
      </div>

      <div class="field">
        <label for="ct-message">{h(L(T("Message", "پیام"), lang))}</label>
        <textarea id="ct-message" name="message" rows="7" maxlength="4000"
                  aria-describedby="ct-message-error ct-message-hint"></textarea>
        <p class="small muted" id="ct-message-hint">{h(L(T(
          "At least 20 characters. Include the build number and platform for a technical problem.",
          "دست‌کم ۲۰ نویسه. برای مشکل فنی شمارهٔ ساخت و پلتفرم را بنویسید."), lang))}</p>
        <p class="field-error" id="ct-message-error" hidden></p>
      </div>

      <div class="check-field">
        <input id="ct-consent" name="consent" type="checkbox" aria-describedby="ct-consent-error">
        <label for="ct-consent">{h(L(T(
          "I understand this message is prepared here, not sent, and that I choose how to deliver it.",
          "می‌دانم این پیام همین‌جا آماده می‌شود، نه فرستاده، و خودم راه رساندنش را انتخاب می‌کنم."), lang))}</label>
      </div>
      <p class="field-error" id="ct-consent-error" hidden></p>

      <div class="hp-field" aria-hidden="true">
        <label for="ct-website">Website</label>
        <input id="ct-website" name="website" type="text" tabindex="-1" autocomplete="off">
      </div>

      <button class="btn btn-primary btn-wide" type="submit" id="ct-submit">
        {icon("mail")}<span>{h(L(T("Prepare the message", "آماده کردن پیام"), lang))}</span>
      </button>
      <p class="form-status" id="ct-status" role="status" aria-live="polite"></p>

      <div class="send-panel" id="ct-panel" hidden>
        <h3>{h(L(T("Your message is ready", "پیام شما آماده است"), lang))}</h3>
        <p class="small">{h(L(T(
          "Nothing has been sent. Copy the text below, or open a prefilled public issue on GitHub — whichever "
          "you prefer. Your email address is not put into the public issue.",
          "هنوز چیزی فرستاده نشده. متن زیر را رونوشت کنید، یا یک ISSUE عمومی از پیش پرشده در GitHub باز "
          "کنید — هر کدام را ترجیح می‌دهید. نشانی ایمیل شما در ISSUE عمومی گذاشته نمی‌شود."), lang))}</p>
        <label class="sr-only" for="ct-payload">{h(L(T("Prepared message", "پیام آماده‌شده"), lang))}</label>
        <textarea id="ct-payload" rows="9" readonly></textarea>
        <div class="btn-row">
          <button class="btn" type="button" id="ct-copy">{h(L(T("Copy the message", "رونوشت پیام"), lang))}</button>
          <a class="btn btn-ghost" id="ct-issue" href="{h(site.SITE['issues'])}/new" target="_blank" rel="noopener">
            {h(L(T("Open a prefilled issue", "باز کردن ISSUE از پیش پرشده"), lang))}{icon("arrow")}
          </a>
        </div>
        <p class="small muted" id="ct-copy-status" role="status" aria-live="polite"></p>
      </div>
    </form>

    <aside class="contact-side">
      <div class="card reveal">
        <h3>{h(L(T("Where messages go", "پیام‌ها کجا می‌روند"), lang))}</h3>
        <p>{h(L(support.CONTACT["delivery"], lang))}</p>
        <p>{h(L(support.CONTACT["privacy"], lang))}</p>
        <p class="mt-2">{arrow(site.SITE['issues'], L(T("Open the issue tracker", "باز کردن بخش ISSUE"), lang))}</p>
      </div>
      <div class="card reveal">
        <h3>{h(L(T("Before you write", "پیش از نوشتن"), lang))}</h3>
        <p class="small muted">{h(L(T(
          "Most questions already have an answer in the help centre. It is searchable and takes a moment.",
          "بیشتر پرسش‌ها در مرکز راهنما پاسخ دارند. قابل جست‌وجو است و لحظه‌ای بیشتر نمی‌گیرد."), lang))}</p>
        <div class="btn-row mt-2">
          <a class="btn btn-ghost btn-sm" href="{url('faq', lang)}">{h(L(T("Search the help centre", "جست‌وجو در مرکز راهنما"), lang))}</a>
        </div>
      </div>
    </aside>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="section-head">
      <h2>{h(L(T("Choose the right route", "راه درست را انتخاب کنید"), lang))}</h2>
      <p class="lede">{h(L(T("Support works better when the request lands in the right place.", "پشتیبانی وقتی بهتر کار می‌کند که درخواست به جای درست برسد."), lang))}</p>
    </div>
    <div class="grid g3">{channels}</div>
    {verified}
  </div>
</section>
{cta_band(lang)}"""
    title, desc = (
        ("Contact — Fluentify", "What this project can receive, where messages go, and the honest status of "
         "support by email.") if lang == "en" else
        ("تماس — Fluentify", "این پروژه چه چیزی می‌تواند دریافت کند، پیام‌ها کجا می‌روند و وضعیت صادقانهٔ "
         "پشتیبانی ایمیلی.")
    )
    return page_shell(lang, "contact", title, desc, body, scripts=("site.js", "support.js"))


def arrow(href: str, label) -> str:
    return f'<a class="link-arrow" href="{h(href)}" rel="noopener">{h(label)}{icon("arrow")}</a>'


# ------------------------------------------------------------------------ FAQ
def faq(lang):
    entries = support.published()
    cats = {c["id"]: c for c in support.FAQ_CATEGORIES}
    by_cat: dict[str, list[dict]] = {}
    for e in entries:
        by_cat.setdefault(e["category"], []).append(e)

    popular = entries[:4]
    popular_html = "".join(
        f"""<a class="popular-item" href="#{e['id']}" data-faq-jump="{e['id']}">
          <b>{h(L(e['q'], lang))}</b>
          <span>{h(L(cats[e['category']]['title'], lang))}</span>
        </a>"""
        for e in popular
    )

    groups = []
    for cat in support.FAQ_CATEGORIES:
        items = by_cat.get(cat["id"], [])
        if not items:
            continue
        articles = []
        for e in items:
            related = "".join(
                f'<a href="#{rid}">{h(L(next(x["q"] for x in entries if x["id"] == rid), lang))}</a>'
                for rid in e.get("related", [])
                if any(x["id"] == rid for x in entries)
            )
            search_text = " ".join(
                [L(e["q"], lang), L(e["a"], lang), L(cat["title"], lang)]
                + [L(t, lang) for t in e.get("tags", [])]
            ).lower()
            articles.append(f"""
          <article class="faq-item" id="{e['id']}" data-faq-item data-cat="{e['category']}"
                   data-search="{h(search_text)}">
            <details class="qa">
              <summary><span>{h(L(e['q'], lang))}</span></summary>
              <div class="a">
                <p>{h(L(e['a'], lang))}</p>
                <div class="qa-meta">
                  <span>{h(L(T("Reviewed", "بازبینی"), lang))} <time datetime="{e['reviewed']}">{fmt_date(e['reviewed'], lang)}</time></span>
                  <a class="qa-cat" href="#cat-{cat['id']}">{h(L(cat['title'], lang))}</a>
                </div>
                {f'<div class="qa-related"><b>{h(L(T("Related", "مرتبط"), lang))}</b> {related}</div>' if related else ''}
              </div>
            </details>
          </article>""")
        groups.append(f"""
      <section class="faq-group" id="cat-{cat['id']}" data-faq-group="{cat['id']}">
        <div class="faq-group-head">
          <h2>{h(L(cat['title'], lang))}</h2>
          <span class="faq-count small muted">{localize_digits(str(len(items)), lang)} {h(L(T("answers", "پاسخ"), lang))}</span>
        </div>
        <div class="faq-list">{''.join(articles)}</div>
      </section>""")

    chips_html = chips(
        lang,
        [(c["id"], c["title"]) for c in support.FAQ_CATEGORIES],
        "data-faq-cat",
        T("All topics", "همهٔ موضوعها"),
    )

    jsonld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": L(e["q"], "en"),
                "acceptedAnswer": {"@type": "Answer", "text": L(e["a"], "en")},
            }
            for e in entries
        ],
    }

    body = page_header(
        lang, "faq",
        T("Help centre", "مرکز راهنما"),
        T("Answers, in one searchable place", "پاسخ‌ها، در یک جای قابل جست‌وجو"),
        T("Every published answer about the app, the two experiences, accounts and plans. Each one is dated, "
          "grouped and linked to what it belongs to — and the search only looks at answers that exist.",
          "هر پاسخ منتشرشده دربارهٔ برنامه، دو تجربه، حساب‌ها و طرح‌ها. هر یک تاریخ دارد، گروه‌بندی شده و به "
          "آنچه تعلق دارد پیوند دارد — و جست‌وجو فقط پاسخ‌هایی را می‌بیند که وجود دارند."),
        T("Help centre", "مرکز راهنما"),
    ) + f"""
<section class="section-tight">
  <div class="wrap">
    <div class="help-tools" data-faq>
      {search_box(lang, "faq-q", T("Search the help centre", "جست‌وجو در مرکز راهنما"),
                  T("Try \"offline\", \"password\", \"kids\"…", "مثلاً «آفلاین»، «گذرواژه»، «کودکان»…"), "faq-count")}
      {chips_html}
      <p class="search-status small muted" id="faq-count" role="status" aria-live="polite"
         data-count-label="{h(L(T('answers', 'پاسخ'), lang))}">
        {localize_digits(str(len(entries)), lang)} {h(L(T("answers", "پاسخ"), lang))}
      </p>
    </div>

    <div class="popular">
      <h2>{h(L(T("Start here", "از اینجا شروع کنید"), lang))}</h2>
      <div class="popular-grid">{popular_html}</div>
    </div>

    <div class="faq-groups" id="faq-groups">{''.join(groups)}</div>

    {empty_state(lang,
        T("No answer matched that", "هیچ پاسخی با آن نخواند"),
        T("Try a shorter word, or a different one: the search matches partial words in questions, answers and "
          "tags.", "واژهٔ کوتاه‌تری یا واژه‌ای دیگر امتحان کنید: جست‌وجو بخشی از واژه‌ها را در پرسش‌ها، پاسخ‌ها "
          "و برچسب‌ها می‌بیند."),
        [(url("contact", lang), T("Ask the project directly", "مستقیم از پروژه بپرسید")),
         (url("resources", lang), T("Browse every resource", "همهٔ منابع را ببینید"))])}

    <div class="help-foot card reveal">
      <div>
        <h2>{h(L(T("Still stuck?", "هنوز گیر کرده‌اید؟"), lang))}</h2>
        <p>{h(L(T("The help centre answers what the product does. If your case is not here, the contact page "
          "shows exactly how to reach the project — and what it cannot do yet.",
          "مرکز راهنما می‌گوید محصول چه کار می‌کند. اگر مورد شما اینجا نیست، صفحهٔ تماس دقیقاً نشان می‌دهد "
          "چگونه به پروژه برسید — و چه کاری هنوز نمی‌تواند بکند."), lang))}</p>
      </div>
      <a class="btn btn-primary" href="{url('contact', lang)}">{h(L(T("Contact the project", "تماس با پروژه"), lang))}{icon("arrow")}</a>
    </div>
  </div>
</section>
{cta_band(lang)}"""
    return page_shell(
        lang, "faq",
        "Help centre — Fluentify" if lang == "en" else "مرکز راهنما — Fluentify",
        "Searchable answers about Fluentify: the app, Kids and Adults, accounts, recovery, offline use and plans."
        if lang == "en" else
        "پاسخ‌های قابل جست‌وجو دربارهٔ Fluentify: برنامه، کودکان و بزرگسالان، حساب‌ها، بازیابی، استفادهٔ آفلاین و طرح‌ها.",
        body, scripts=("site.js", "support.js"), jsonld=jsonld,
    )


# ----------------------------------------------------------------------- blog
POST_IMAGES = {
    "news": ("screens/desktop.png", 1000, 625,
             T("The Fluentify desktop build at a wide window size", "نسخهٔ رایانهٔ Fluentify در پنجره‌ای عریض")),
    "adults": ("screens/level.png", 720, 1507,
               T("The level check page in the adult app", "صفحهٔ سنجش سطح در برنامهٔ بزرگسالان")),
    "kids": ("screens/kids-today.png", 720, 1507,
             T("The Fluentify Kids home screen", "صفحهٔ خانهٔ Fluentify Kids")),
    "behind": ("screens/vocabulary.png", 720, 1507,
               T("The vocabulary section of the adult app", "بخش واژگان برنامهٔ بزرگسالان")),
    "guides": ("screens/kids-desktop.png", 1000, 625,
               T("The Fluentify interface at a wide window size", "رابط Fluentify در پنجره‌ای عریض")),
    "product": ("screens/today.png", 720, 1507,
                T("Today's English in the adult app", "انگلیسی امروز در برنامهٔ بزرگسالان")),
}


def post_image(post) -> tuple[str, int, int, object]:
    return POST_IMAGES.get(post["category"], POST_IMAGES["product"])


def post_card(lang, post, featured=False) -> str:
    img, w, ht, alt = post_image(post)
    cat = blog.category_title(post["category"])
    cls = "post-card featured" if featured else "post-card"
    return f"""
      <article class="{cls} reveal" data-post-card data-cat="{post['category']}"
               data-search="{h((L(post['title'], lang) + ' ' + L(post['summary'], lang) + ' ' + L(cat, lang) + ' ' + ' '.join(post['tags'])).lower())}">
        <a class="post-media" href="{url('blog/' + post['slug'], lang)}" tabindex="-1" aria-hidden="true">
          <img src="{asset('img/' + img)}" width="{w}" height="{ht}" alt="" loading="lazy" decoding="async">
        </a>
        <div class="post-body">
          <div class="post-kicker"><span class="pill">{h(L(cat, lang))}</span>
            <span class="small muted">{reading_time(post['minutes'], lang)}</span></div>
          <h3><a href="{url('blog/' + post['slug'], lang)}">{h(L(post['title'], lang))}</a></h3>
          <p>{h(L(post['summary'], lang))}</p>
          <p class="post-meta small muted">
            <time datetime="{post['published']}">{fmt_date(post['published'], lang)}</time>
            <span aria-hidden="true">·</span> {h(L(blog.AUTHOR, lang))}
          </p>
        </div>
      </article>"""


def blog_index(lang):
    posts = sorted(blog.published(), key=lambda p: p["published"], reverse=True)
    featured = posts[0]
    rest = posts[1:]
    chips_html = chips(
        lang,
        [(c["id"], c["title"]) for c in blog.BLOG_CATEGORIES],
        "data-post-cat",
        T("Everything", "همه"),
    )
    body = page_header(
        lang, "blog",
        T("Journal", "ژورنال"),
        T("Notes on building Fluentify", "یادداشت‌هایی از ساختن Fluentify"),
        T("Product decisions, release notes and short guides — written for people using the product, not a "
          "second place to study English. The first entries were published with this website.",
          "تصمیم‌های محصول، یادداشت‌های انتشار و راهنماهای کوتاه — برای کسانی که از محصول استفاده می‌کنند، نه "
          "جای دومی برای خواندن انگلیسی. نخستین نوشته‌ها همراه همین وب‌سایت منتشر شدند."),
        T("Journal", "ژورنال"),
    ) + f"""
<section class="section-tight">
  <div class="wrap">
    {post_card(lang, featured, featured=True)}

    <div class="help-tools mt-4" data-posts>
      {search_box(lang, "post-q", T("Search the journal", "جست‌وجو در ژورنال"),
                  T("Try \"kids\", \"account\", \"install\"…", "مثلاً «کودکان»، «حساب»، «نصب»…"), "post-count")}
      {chips_html}
      <p class="search-status small muted" id="post-count" role="status" aria-live="polite"
         data-count-label="{h(L(T('entries', 'نوشته'), lang))}">
        {localize_digits(str(len(posts)), lang)} {h(L(T("entries", "نوشته"), lang))}
      </p>
    </div>

    <div class="post-grid" id="post-grid">{''.join(post_card(lang, p) for p in rest)}</div>

    {empty_state(lang,
        T("No entry matched that", "هیچ نوشته‌ای با آن نخواند"),
        T("Try a shorter word, or clear the search to see all entries.", "واژهٔ کوتاه‌تری امتحان کنید یا جست‌وجو را پاک کنید تا همهٔ نوشته‌ها را ببینید."),
        [(url("faq", lang), T("Search the help centre", "جست‌وجو در مرکز راهنما")),
         (url("resources", lang), T("Browse resources", "دیدن منابع"))])}
  </div>
</section>
{cta_band(lang)}"""
    return page_shell(
        lang, "blog",
        "Journal — Fluentify" if lang == "en" else "ژورنال — Fluentify",
        "Product updates, decisions and guides from the Fluentify project: accounts, the level check, Kids "
        "design, offline engineering and installation."
        if lang == "en" else
        "به‌روزرسانی‌ها، تصمیم‌ها و راهنماهای پروژهٔ Fluentify: حساب‌ها، سنجش سطح، طراحی کودکان، مهندسی آفلاین و نصب.",
        body, scripts=("site.js", "support.js"),
    )


def render_blocks(blocks, lang) -> str:
    out = []
    for kind, payload in blocks:
        if kind == "h2":
            out.append(f"<h2>{h(L(payload, lang))}</h2>")
        elif kind == "p":
            out.append(f"<p>{h(L(payload, lang))}</p>")
        elif kind == "ul":
            out.append("<ul>" + "".join(f"<li>{h(L(i, lang))}</li>" for i in payload) + "</ul>")
        elif kind == "quote":
            out.append(f"<blockquote><p>{h(L(payload, lang))}</p></blockquote>")
        elif kind == "callout":
            out.append(f'<div class="callout">{h(L(payload, lang))}</div>')
        elif kind == "img":
            out.append(
                f'<figure><img src="{asset("img/" + payload["src"])}" alt="{h(L(payload["alt"], lang))}" '
                f'loading="lazy" decoding="async"><figcaption>{h(L(payload["caption"], lang))}</figcaption></figure>'
            )
    return "\n".join(out)


def post(lang, slug):
    item = blog.by_slug(slug)
    if item is None:
        raise SystemExit(f"unknown post '{slug}'")
    img, w, ht, alt = post_image(item)
    heads = [(i, block) for i, (kind, block) in enumerate(item["body"]) if kind == "h2"]
    toc = ""
    if len(heads) >= 2:
        toc = """
    <nav class="toc toc-inline" aria-label="%s">
      <b>%s</b><ol>%s</ol>
    </nav>""" % (
            h(L(T("On this page", "در این صفحه"), lang)),
            h(L(T("On this page", "در این صفحه"), lang)),
            "".join(
                f'<li><a href="#{slug}-{i}">{h(L(block, lang))}</a></li>' for i, block in heads
            ),
        )
    body_html = []
    for i, (kind, payload) in enumerate(item["body"]):
        if kind == "h2":
            body_html.append(f'<h2 id="{slug}-{i}">{h(L(payload, lang))}</h2>')
        else:
            body_html.append(render_blocks([(kind, payload)], lang))
    cat = blog.category_title(item["category"])
    rel = blog.related(item)
    related_html = "".join(post_card(lang, p) for p in rel)
    updated = ""
    if item.get("updated"):
        updated = (
            f'<span>{h(L(T("Updated", "به‌روزرسانی"), lang))} '
            f'<time datetime="{item["updated"]}">{fmt_date(item["updated"], lang)}</time></span>'
        )

    jsonld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": L(item["title"], "en"),
        "description": L(item["summary"], "en"),
        "datePublished": item["published"],
        "dateModified": item.get("updated") or item["published"],
        "author": {"@type": "Organization", "name": "Fluentify"},
        "publisher": {"@type": "Organization", "name": "Fluentify"},
        "mainEntityOfPage": f"/blog/{item['slug']}/",
    }

    body = f"""
<section class="page-hero article-hero">
  <div class="wrap-narrow">
    <div class="breadcrumb">
      <a href="{url('', lang)}">{h(L(T("Home", "خانه"), lang))}</a> <span aria-hidden="true">/</span>
      <a href="{url('blog', lang)}">{h(L(T("Journal", "ژورنال"), lang))}</a> <span aria-hidden="true">/</span>
      {h(L(cat, lang))}
    </div>
    <span class="eyebrow">{h(L(cat, lang))}</span>
    <h1>{h(L(item['title'], lang))}</h1>
    <p class="lede">{h(L(item['summary'], lang))}</p>
    <p class="article-meta small muted">
      <span>{h(L(blog.AUTHOR, lang))}</span>
      <span><time datetime="{item['published']}">{fmt_date(item['published'], lang)}</time></span>
      <span>{reading_time(item['minutes'], lang)}</span>
      {updated}
    </p>
  </div>
</section>

<figure class="article-figure wrap-narrow">
  <img src="{asset('img/' + img)}" width="{w}" height="{ht}" alt="{h(L(alt, lang))}" decoding="async">
</figure>

<section class="section-tight">
  <div class="wrap-narrow">
    {toc}
    <div class="prose article-prose">
      {''.join(body_html)}
      <p class="small muted mt-4">{h(L(T("Tags", "برچسب‌ها"), lang))}:
        {' · '.join(item['tags'])}</p>
    </div>
  </div>
</section>

<section class="section-tight">
  <div class="wrap">
    <div class="section-head"><h2>{h(L(T("Related reading", "خواندن مرتبط"), lang))}</h2></div>
    <div class="post-grid">{related_html}</div>
  </div>
</section>

{section({'lang': lang, 'title': T('Questions this raised', 'پرسش‌هایی که این نوشته پیش آورد')},
  f'''<div class="callout">
    <b>{h(L(T("The help centre has the operational answers.", "مرکز راهنما پاسخ‌های عملی را دارد."), lang))}</b>
    {h(L(T(" If something here is unclear, the searchable answers cover accounts, offline use, the level "
      "check and plans — and the contact page shows where a report goes.", " اگر چیزی اینجا روشن نیست، "
      "پاسخ‌های قابل جست‌وجو حساب‌ها، استفادهٔ آفلاین، سنجش سطح و طرح‌ها را پوشش می‌دهند — و صفحهٔ تماس "
      "نشان می‌دهد گزارش کجا می‌رود."), lang))}
    <div class="btn-row mt-2">
      <a class="btn btn-ghost btn-sm" href="{url('faq', lang)}">{h(L(T("Help centre", "مرکز راهنما"), lang))}</a>
      <a class="btn btn-ghost btn-sm" href="{url('contact', lang)}">{h(L(T("Contact", "تماس"), lang))}</a>
    </div>
  </div>''')}
{cta_band(lang)}"""
    return page_shell(
        lang, f"blog/{item['slug']}",
        f"{L(item['title'], lang)} — Fluentify",
        L(item["summary"], lang),
        body,
        scripts=("site.js", "support.js"),
        jsonld=jsonld,
        preload_image=asset("img/" + img),
        og_type="article",
    )


# ------------------------------------------------------------------ resources
def resource_card(lang, item) -> str:
    href = item["href"]
    if "#" in href:
        slug, frag = href.split("#", 1)
        link = f"{url(slug, lang)}#{frag}"
    else:
        link = url(href, lang)
    cat = resources.category_title(item["category"])
    return f"""
      <article class="res-card card hover reveal" data-res-card data-cat="{item['category']}"
               data-title="{h(L(item['title'], lang))}" data-updated="{item['updated']}"
               data-search="{h((L(item['title'], lang) + ' ' + L(item['desc'], lang) + ' ' + L(cat, lang) + ' ' + L(item['type'], lang) + ' ' + ' '.join(L(t, lang) for t in item['tags'])).lower())}">
        <div class="icon-tile {item.get('tone', '')}">{icon(item['icon'])}</div>
        <div class="res-kicker"><span class="pill">{h(L(item['type'], lang))}</span>
          <span class="small muted">{h(L(cat, lang))}</span></div>
        <h3><a href="{link}">{h(L(item['title'], lang))}</a></h3>
        <p>{h(L(item['desc'], lang))}</p>
        <p class="res-meta small muted">
          <span>{h(L(T("Updated", "به‌روزرسانی"), lang))} <time datetime="{item['updated']}">{fmt_date(item['updated'], lang)}</time></span>
          <span class="res-go">{h(L(T("Open", "باز کردن"), lang))}{icon("arrow")}</span>
        </p>
      </article>"""


def resources_page(lang):
    items = resources.RESOURCES
    chips_html = chips(
        lang,
        [(c["id"], c["title"]) for c in resources.RESOURCE_CATEGORIES],
        "data-res-cat",
        T("All resources", "همهٔ منابع"),
    )
    groups = []
    for cat in resources.RESOURCE_CATEGORIES:
        picks = [i for i in items if i["category"] == cat["id"]]
        if not picks:
            continue
        groups.append(f"""
      <section class="res-group" id="res-{cat['id']}" data-res-group="{cat['id']}">
        <div class="faq-group-head">
          <h2>{h(L(cat['title'], lang))}</h2>
          <span class="small muted">{localize_digits(str(len(picks)), lang)} {h(L(T("items", "مورد"), lang))}</span>
        </div>
        <div class="res-grid">{''.join(resource_card(lang, i) for i in picks)}</div>
      </section>""")

    body = page_header(
        lang, "resources",
        T("Resources", "منابع"),
        T("Everything needed to run the product", "هر چیزی که برای استفاده از محصول لازم است"),
        T("Installation, accounts, updates, troubleshooting, policies and release notes — product support, "
          "not study material. Nothing here is a lesson, a word list or a worksheet.",
          "نصب، حساب‌ها، به‌روزرسانی، عیب‌یابی، سیاست‌ها و یادداشت‌های انتشار — پشتیبانی محصول، نه مواد درسی. "
          "هیچ‌چیز اینجا درس، فهرست واژه یا برگهٔ تمرین نیست."),
        T("Resources", "منابع"),
    ) + f"""
<section class="section-tight">
  <div class="wrap">
    <div class="help-tools" data-res>
      {search_box(lang, "res-q", T("Search resources", "جست‌وجو در منابع"),
                  T("Try \"install\", \"password\", \"offline\"…", "مثلاً «نصب»، «گذرواژه»، «آفلاین»…"), "res-count")}
      {chips_html}
      <div class="search-status">
        <p class="small muted" id="res-count" role="status" aria-live="polite"
           data-count-label="{h(L(T('resources', 'منبع'), lang))}">
          {localize_digits(str(len(items)), lang)} {h(L(T("resources", "منبع"), lang))}</p>
        <label class="sort-label small" for="res-sort">{h(L(T("Sort", "ترتیب"), lang))}
          <select id="res-sort" data-res-sort>
            <option value="updated">{h(L(T("Recently updated", "تازه‌ترین به‌روزرسانی"), lang))}</option>
            <option value="title">{h(L(T("Title A–Z", "عنوان A تا Z"), lang))}</option>
            <option value="category">{h(L(T("By category", "بر پایهٔ دسته"), lang))}</option>
          </select>
        </label>
      </div>
    </div>

    <div id="res-groups">{''.join(groups)}</div>

    {empty_state(lang,
        T("No resource matched that", "هیچ منبعی با آن نخواند"),
        T("Try a shorter word or clear the filters. If the guide you need does not exist, the help centre may "
          "already answer it.", "واژهٔ کوتاه‌تری امتحان کنید یا پالایه‌ها را پاک کنید. اگر راهنمای مورد نیاز شما "
          "وجود ندارد، شاید مرکز راهنما پاسخش را داشته باشد."),
        [(url("faq", lang), T("Search the help centre", "جست‌وجو در مرکز راهنما")),
         (url("contact", lang), T("Ask the project", "پرسش از پروژه"))])}

    <div class="callout mt-4">
      <b>{h(L(T("No study material lives here.", "هیچ مواد درسی اینجا نیست."), lang))}</b>
      {h(L(T(" The resources explain how to install, sign in and fix the product. Vocabulary lists, grammar "
        "courses, worksheets and exercises stay in the application, where progress is recorded and content "
        "is kept current.", " منابع توضیح می‌دهند چگونه محصول را نصب کنیم، وارد شویم و تعمیر کنیم. فهرست "
        "واژه‌ها، دوره‌های دستور زبان، برگه‌های تمرین و تمرین‌ها در برنامه می‌مانند، جایی که پیشرفت ثبت می‌شود "
        "و محتوا به‌روز می‌ماند."), lang))}
    </div>
  </div>
</section>
{cta_band(lang)}"""
    return page_shell(
        lang, "resources",
        "Resources — Fluentify" if lang == "en" else "منابع — Fluentify",
        "Install guides, account and security references, troubleshooting, policies and release notes for "
        "Fluentify — product support only, with no lessons."
        if lang == "en" else
        "راهنمای نصب، مرجع حساب و امنیت، عیب‌یابی، سیاست‌ها و یادداشت‌های انتشار Fluentify — فقط پشتیبانی محصول، بی‌درس.",
        body, scripts=("site.js", "support.js"),
    )
