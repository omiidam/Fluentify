"""Authentication, account, checkout and not-found pages.

These pages are the markup half of the website account layer. The behaviour —
PBKDF2, session expiry, validation — is in assets/js/auth.js, which uses the
same password rules as the application.
"""

from __future__ import annotations

from content.site import T

from build import asset, cta_band, h, icon, L, page_header, page_shell, section, url
from tail import arrow_link, meta


def tabs(lang, active):
    signin_cls = ' class="on" aria-current="page"' if active == "signin" else ""
    signup_cls = ' class="on" aria-current="page"' if active == "signup" else ""
    return f"""
    <div class="auth-tabs">
      <a href="{url('signin', lang)}"{signin_cls}>{h(L(T("Sign in", "ورود"), lang))}</a>
      <a href="{url('signup', lang)}"{signup_cls}>{h(L(T("Create account", "ساخت حساب"), lang))}</a>
    </div>"""


def field(label, input_html, hint=None, extra=""):
    hint_html = f'<div class="hint">{h(hint)}</div>' if hint else ""
    return f"""
      <div class="field">
        <label for="{extra or 'x'}">{h(label)}</label>
        {input_html}
        {hint_html}
      </div>"""


def input_block(input_id, kind="text", autocomplete="", required=True, extra_attrs="", reveal=None, lang="en"):
    attrs = [
        f'id="{input_id}"',
        f'name="{input_id}"',
        f'type="{kind}"',
        f'autocomplete="{autocomplete}"' if autocomplete else "",
        "required" if required else "",
        extra_attrs,
    ]
    attrs = " ".join(a for a in attrs if a)
    inp = f"<input {attrs}>"
    if not reveal:
        return inp
    show = L(T("Show", "نمایش"), lang)
    hide = L(T("Hide", "پنهان"), lang)
    return (
        f'<div class="input-wrap">{inp}'
        f'<button class="reveal-btn" type="button" data-reveal="{input_id}" '
        f'data-show-label="{h(show)}" data-hide-label="{h(hide)}" aria-pressed="false">{h(show)}</button></div>'
    )


def auth_aside(lang, title, points, note=None):
    items = "".join(f"<li>{icon('check')}<span>{h(p)}</span></li>" for p in points)
    note_html = f'<p class="small muted mt-2">{h(L(note, lang))}</p>' if note else ""
    return f"""
    <aside class="auth-aside">
      <div class="card reveal">
        <div class="icon-tile small">{icon('shield')}</div>
        <h3 class="mt-2">{h(L(title, lang))}</h3>
        <ul class="feature-list mt-2">{items}</ul>
        {note_html}
      </div>
      <div class="card reveal">
        <div class="icon-tile small steel">{icon('lock')}</div>
        <h3 class="mt-2">{h(L(T("Where the record lives", "سابقه کجا زندگی می‌کند"), lang))}</h3>
        <p class="small">{h(L(T(
            "In this browser's local storage, protected by PBKDF2-SHA256 at 150,000 iterations. This site has no "
            "server database, so this account works on this browser only — the app keeps its own account on the "
            "device separately.",
            "در حافظهٔ محلی همین مرورگر، با PBKDF2-SHA256 و ۱۵۰٬۰۰۰ دور محافظت می‌شود. این سایت پایگاه دادهٔ "
            "سروری ندارد، پس این حساب فقط در همین مرورگر کار می‌کند — برنامه حساب خودش را جدا روی دستگاه نگه "
            "می‌دارد."), lang))}</p>
      </div>
    </aside>"""


# ------------------------------------------------------------------- sign up
def _msg(input_id, cls="field-msg"):
    return f'<p class="{cls}" id="{input_id}-msg" role="alert"></p>'


def _field(input_id, label, kind="text", autocomplete="", hint=None, reveal=False,
           ltr=False, extra="", lang="en"):
    described = []
    if hint:
        described.append(f"{input_id}-hint")
    described.append(f"{input_id}-msg")
    attrs = [
        f'id="{input_id}"',
        f'name="{input_id}"',
        f'type="{kind}"',
        f'aria-describedby="{" ".join(described)}"',
    ]
    if autocomplete:
        attrs.append(f'autocomplete="{autocomplete}"')
    if kind == "email":
        attrs.append('inputmode="email" spellcheck="false" autocapitalize="none"')
    if kind == "number":
        attrs.append('inputmode="numeric" min="0" max="120"')
    if ltr:
        attrs.append('dir="ltr"')
    if extra:
        attrs.append(extra)
    inp = f'<input {" ".join(attrs)} required>'
    if reveal:
        show = L(T("Show", "نمایش"), lang)
        hide = L(T("Hide", "پنهان"), lang)
        inp = (
            f'<div class="input-wrap">{inp}'
            f'<button class="reveal-btn" type="button" data-reveal="{input_id}" '
            f'data-show-label="{h(show)}" data-hide-label="{h(hide)}" '
            f'aria-controls="{input_id}" aria-pressed="false">{h(show)}</button></div>'
        )
    hint_html = f'<p class="hint" id="{input_id}-hint">{h(hint)}</p>' if hint else ""
    return f"""
        <div class="field">
          <label for="{input_id}">{h(label)}</label>
          {inp}
          {hint_html}
          {_msg(input_id)}
        </div>"""


def auth_brand(lang):
    points = [
        T("A written CEFR path, a real dictionary, offline", "مسیر نوشته‌شدهٔ CEFR، واژه‌نامه‌ای واقعی، آفلاین"),
        T("Same password rules as the application", "همان قواعد گذرواژهٔ برنامه"),
        T("No ads, no tracking, no third-party scripts", "بی‌تبلیغ، بی‌ردیابی، بی‌اسکریپت شخص ثالث"),
    ]
    items = "".join(f"<li>{icon('check')}<span>{h(L(p, lang))}</span></li>" for p in points)
    return f"""
    <aside class="auth-brand">
      <a class="auth-brand-logo" href="{url('', lang)}" aria-label="Fluentify">
        <img src="{asset('img/fox-mark.png')}" width="40" height="40" alt="">
        <span>Fluentify</span>
      </a>
      <p class="auth-brand-title">{h(L(T("Your next chapter in English starts here.",
        "فصل تازهٔ انگلیسی شما از همین‌جا شروع می‌شود."), lang))}</p>
      <p class="auth-brand-sub">{h(L(T(
        "One account for this website's account area, its plan and its security settings. The lessons stay in "
        "the application, on the device, where they work without a connection.",
        "یک حساب برای بخش حساب این وب‌سایت، طرح و تنظیمات امنیتی‌اش. درس‌ها در برنامه و روی دستگاه می‌مانند، "
        "جایی که بدون اینترنت کار می‌کنند."), lang))}</p>
      <figure class="auth-brand-shot">
        <img src="{asset('img/screens/today.png')}" width="720" height="1507" decoding="async"
             alt="{h(L(T("The Fluentify home screen with today's English", "صفحهٔ خانهٔ Fluentify با انگلیسی امروز"), lang))}">
        <figcaption>{h(L(T("A real screen from the app", "تصویری واقعی از برنامه"), lang))}</figcaption>
      </figure>
      <ul class="auth-brand-list">{items}</ul>
    </aside>"""


def auth_panel_head(lang, eyebrow, title, lede, active=None):
    tabs_html = tabs(lang, active) if active else ""
    return f"""
      {tabs_html}
      <span class="eyebrow">{h(L(eyebrow, lang))}</span>
      <h1>{h(L(title, lang))}</h1>
      <p class="auth-lede">{h(L(lede, lang))}</p>"""


def auth_page(lang, slug, inner, wide=False):
    return f"""
<section class="auth-page">
  <div class="wrap auth-split{' auth-wide' if wide else ''}">
    {auth_brand(lang)}
    <div class="auth-panel">
      <a class="auth-mobile-logo" href="{url('', lang)}" aria-label="Fluentify">
        <img src="{asset('img/fox-mark.png')}" width="34" height="34" alt="">
        <span>Fluentify</span>
      </a>
      {inner}
    </div>
  </div>
</section>"""


def auth_legal(lang):
    return f"""
      <p class="auth-legal">{h(L(T("By continuing you agree to the", "با ادامه، می‌پذیرید"), lang))}
        <a href="{url('terms', lang)}">{h(L(T("terms of service", "شرایط استفاده"), lang))}</a>
        {h(L(T("and the", "و"), lang))}
        <a href="{url('privacy', lang)}">{h(L(T("privacy policy", "سیاست حفظ حریم خصوصی"), lang))}</a>.</p>"""


def signup(lang):
    rules_labels = [
        T("At least 8 characters", "دست‌کم ۸ نویسه"),
        T("Upper and lower case", "حرف بزرگ و کوچک"),
        T("Letters and numbers", "حرف و رقم"),
        T("One of @ # $ % !", "یکی از @ # $ % !"),
    ]
    rules = "".join(f'<li>{h(L(r, lang))}</li>' for r in rules_labels)
    inner = auth_panel_head(
        lang,
        T("Create account", "ساخت حساب"),
        T("Start with an account", "با یک حساب شروع کنید"),
        T("This is the website's account — the account area, plan and security. The app keeps its own account "
          "on the device, so this does not replace it.",
          "این حساب وب‌سایت است — بخش حساب، طرح و امنیت. برنامه حساب خودش را روی دستگاه نگه می‌دارد، پس جای "
          "آن را نمی‌گیرد."),
        active="signup",
    ) + f"""
      <div class="auth-status" id="su-error" role="alert" aria-live="polite"></div>
      <form id="signup-form" class="auth-form" novalidate>
        {_field("su-name", L(T("Full name", "نام و نام خانوادگی"), lang), "text", "name", lang=lang)}
        {_field("su-user", L(T("Username", "نام کاربری"), lang), "text", "username", lang=lang,
                ltr=True,
                hint=L(T("3–32 letters, digits, dot, dash or underscore.",
                         "۳ تا ۳۲ حرف یا رقم، نقطه، خط تیره یا زیرخط."), lang))}
        {_field("su-email", L(T("Email", "ایمیل"), lang), "email", "email", lang=lang, ltr=True,
                hint=L(T("Used to prove identity during recovery. No mail is sent yet.",
                         "برای اثبات هویت در بازیابی. هنوز ایمیلی فرستاده نمی‌شود."), lang))}
        {_field("su-age", L(T("Age", "سن"), lang), "number", "", lang=lang,
                hint=L(T("Under 15 opens the Kids experience, exactly as in the app. A guardian must confirm a "
                         "child's account.",
                         "زیر ۱۵ سال تجربهٔ کودکان را باز می‌کند، دقیقاً مانند برنامه. حساب کودک باید تأیید "
                         "سرپرست داشته باشد."), lang))}
        <div class="field">
          <label for="su-pass">{h(L(T("Password", "گذرواژه"), lang))}</label>
          <div class="input-wrap">
            <input id="su-pass" name="su-pass" type="password" autocomplete="new-password"
                   aria-describedby="su-pass-msg su-rules" required>
            <button class="reveal-btn" type="button" data-reveal="su-pass"
                    data-show-label="{h(L(T("Show", "نمایش"), lang))}"
                    data-hide-label="{h(L(T("Hide", "پنهان"), lang))}"
                    aria-controls="su-pass" aria-pressed="false">{h(L(T("Show", "نمایش"), lang))}</button>
          </div>
          <div class="meter" id="su-meter" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
          <ul class="rules" id="su-rules">{rules}</ul>
          {_msg("su-pass")}
        </div>
        {_field("su-pass2", L(T("Confirm password", "تکرار گذرواژه"), lang), "password", "new-password", lang=lang)}

        <div id="guardian-block" hidden>
          <div class="callout" role="note">
            <b>{h(L(T("A child's account", "حساب یک کودک"), lang))}</b>
            {h(L(T(
              " Because the age entered is under 15, this account uses the Kids experience. A parent or guardian "
              "must create and supervise it. Only the fields above are stored.",
              " چون سن واردشده زیر ۱۵ است، این حساب تجربهٔ کودکان را به کار می‌برد. والد یا سرپرست باید آن را بسازد "
              "و نظارت کند. فقط فیلدهای بالا ذخیره می‌شوند."), lang))}
          </div>
          <label class="check-row mt-2">
            <input type="checkbox" id="su-guardian">
            <span>{h(L(T("I am this child's parent or guardian and I approve this account.",
                        "من والد یا سرپرست این کودک هستم و این حساب را تأیید می‌کنم."), lang))}</span>
          </label>
        </div>

        <label class="check-row">
          <input type="checkbox" id="su-terms">
          <span>{h(L(T("I accept the", "می‌پذیرم"), lang))}
          <a href="{url('terms', lang)}">{h(L(T("terms of service", "شرایط استفاده"), lang))}</a>
          {h(L(T("and the", "و"), lang))}
          <a href="{url('privacy', lang)}">{h(L(T("privacy policy", "سیاست حفظ حریم خصوصی"), lang))}</a>.</span>
        </label>

        <button class="btn btn-primary btn-wide auth-submit" type="submit"
                data-busy-label="{h(L(T("Creating your account…", "در حال ساخت حساب…"), lang))}">
          {h(L(T("Create account", "ساخت حساب"), lang))}{icon('arrow')}</button>
        <p class="auth-ok" id="su-ok" role="status" aria-live="polite" hidden></p>

        <p class="auth-switch">{h(L(T("Already have an account?", "حساب دارید؟"), lang))}
          <a href="{url('signin', lang)}">{h(L(T("Sign in", "ورود"), lang))}</a></p>
      </form>
      {auth_legal(lang)}"""
    body = auth_page(lang, "signup", inner)
    title, desc = meta(
        lang, "Create a Fluentify account", "ساخت حساب Fluentify",
        "Create a website account for Fluentify: same password rules as the app, stored only in this browser, "
        "with a guardian's confirmation for children.",
        "ساخت حساب وب‌سایت Fluentify: همان قواعد گذرواژهٔ برنامه، فقط در همین مرورگر، با تأیید سرپرست برای کودکان.",
    )
    return page_shell(lang, "signup", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)


# ------------------------------------------------------------------- sign in
def signin(lang):
    inner = auth_panel_head(
        lang,
        T("Website account", "حساب وب‌سایت"),
        T("Welcome back.", "خوش آمدید."),
        T("Sign in to continue your Fluentify experience.", "برای ادامهٔ تجربهٔ Fluentify وارد شوید."),
        active="signin",
    ) + f"""
      <div class="auth-status" id="si-error" role="alert" aria-live="polite"></div>
      <form id="signin-form" class="auth-form" novalidate>
        {_field("si-user", L(T("Email or username", "ایمیل یا نام کاربری"), lang), "text", "username",
                lang=lang, ltr=True)}
        <div class="field">
          <div class="field-row">
            <label for="si-pass">{h(L(T("Password", "گذرواژه"), lang))}</label>
            <a class="field-aside" href="{url('forgot-password', lang)}">{h(L(T("Forgot password?", "گذرواژه را فراموش کرده‌اید؟"), lang))}</a>
          </div>
          <div class="input-wrap">
            <input id="si-pass" name="si-pass" type="password" autocomplete="current-password"
                   aria-describedby="si-pass-msg si-caps" required>
            <button class="reveal-btn" type="button" data-reveal="si-pass"
                    data-show-label="{h(L(T("Show", "نمایش"), lang))}"
                    data-hide-label="{h(L(T("Hide", "پنهان"), lang))}"
                    aria-controls="si-pass" aria-pressed="false">{h(L(T("Show", "نمایش"), lang))}</button>
          </div>
          <p class="caps-hint" id="si-caps" hidden>{icon('warning')}{h(L(T("Caps Lock is on.", "Caps Lock روشن است."), lang))}</p>
          {_msg("si-pass")}
        </div>
        <button class="btn btn-primary btn-wide auth-submit" type="submit"
                data-busy-label="{h(L(T("Signing in…", "در حال ورود…"), lang))}">
          {h(L(T("Sign in", "ورود"), lang))}{icon('arrow')}</button>
        <p class="auth-ok" id="si-ok" role="status" aria-live="polite" hidden></p>

        <p class="auth-switch">{h(L(T("New to Fluentify?", "تازه با Fluentify آشنا شده‌اید؟"), lang))}
          <a href="{url('signup', lang)}">{h(L(T("Create an account", "ساخت حساب"), lang))}</a></p>
      </form>
      <p class="auth-note">{h(L(T(
        "Sessions last seven days after your last visit and are kept in this browser only. The account inside "
        "the app is separate and is not affected by signing in here.",
        "نشست‌ها هفت روز پس از آخرین بازدید می‌مانند و فقط در همین مرورگر نگه داشته می‌شوند. حساب درون برنامه "
        "جدا است و ورود در اینجا بر آن اثری ندارد."), lang))}</p>
      {auth_legal(lang)}"""
    body = auth_page(lang, "signin", inner)
    title, desc = meta(
        lang, "Sign in — Fluentify", "ورود — Fluentify",
        "Sign in to your Fluentify website account.",
        "ورود به حساب وب‌سایت Fluentify.",
    )
    return page_shell(lang, "signin", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)


# --------------------------------------------------------- password recovery
def forgot(lang):
    inner = auth_panel_head(
        lang,
        T("Password recovery", "بازیابی گذرواژه"),
        T("Reset your password", "گذرواژه را بازنشانی کنید"),
        T("This site has no mail service, so recovery works the way the app's does: confirm the username and "
          "email already on the account, then set a new password.",
          "این سایت سرویس ایمیل ندارد، پس بازیابی مانند برنامه کار می‌کند: نام کاربری و ایمیل روی حساب را تأیید "
          "کنید و سپس گذرواژهٔ تازه بگذارید."),
    ) + f"""
      <div class="auth-status" id="fp-error" role="alert" aria-live="polite"></div>
      <div class="auth-ok" id="fp-done" role="status" hidden>
        {h(L(T("Identity confirmed. Continue to set a new password.", "هویت تأیید شد. برای گذاشتن گذرواژهٔ تازه ادامه دهید."), lang))}
      </div>
      <form id="forgot-form" class="auth-form" novalidate>
        {_field("fp-user", L(T("Username", "نام کاربری"), lang), "text", "username", lang=lang, ltr=True)}
        {_field("fp-email", L(T("Email on the account", "ایمیل روی حساب"), lang), "email", "email",
                lang=lang, ltr=True)}
        <button class="btn btn-primary btn-wide auth-submit" type="submit"
                data-busy-label="{h(L(T("Checking…", "در حال بررسی…"), lang))}">
          {h(L(T("Verify and continue", "تأیید و ادامه"), lang))}{icon('arrow')}</button>
        <a class="auth-continue" href="{url('reset-password', lang)}" id="fp-continue" hidden>{h(L(T("Continue to the new password", "ادامه به گذرواژهٔ تازه"), lang))}</a>
        <p class="auth-switch"><a href="{url('signin', lang)}">{h(L(T("Back to sign in", "بازگشت به ورود"), lang))}</a></p>
      </form>
      <p class="auth-note">{h(L(T(
        "A mismatched username and email get the same answer as an unknown account, so this form cannot be used "
        "to discover who has one. Nothing is emailed: the record it checks is the one in this browser.",
        "نام کاربری و ایمیل ناهماهنگ همان پاسخی را می‌گیرند که حساب ناشناس، تا از این فرم برای کشف صاحبان حساب "
        "استفاده نشود. چیزی ایمیل نمی‌شود: سابقه‌ای که بررسی می‌شود همان سابقهٔ این مرورگر است."), lang))}</p>"""
    body = auth_page(lang, "forgot-password", inner)
    title, desc = meta(
        lang, "Password recovery — Fluentify", "بازیابی گذرواژه — Fluentify",
        "Recover a Fluentify website account without email, using the username and email on the account.",
        "بازیابی حساب وب‌سایت Fluentify بدون ایمیل، با نام کاربری و ایمیل روی حساب.",
    )
    return page_shell(lang, "forgot-password", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)


def reset(lang):
    rules_labels = [T("At least 8 characters", "دست‌کم ۸ نویسه"), T("Upper and lower case", "حرف بزرگ و کوچک"),
                    T("Letters and numbers", "حرف و رقم"), T("One of @ # $ % !", "یکی از @ # $ % !")]
    rules = "".join(f"<li>{h(L(r, lang))}</li>" for r in rules_labels)
    inner = auth_panel_head(
        lang,
        T("New password", "گذرواژهٔ تازه"),
        T("Set a new password", "گذرواژهٔ تازه بگذارید"),
        T("Choose something long and memorable. The old password stops working the moment this succeeds.",
          "چیزی بلند و به‌یادماندنی انتخاب کنید. گذرواژهٔ پیشین همان لحظه که این کار موفق شود از کار می‌افتد."),
    ) + f"""
      <div class="auth-status show" id="rp-guest" role="alert">
        {h(L(T("Confirm your identity on the recovery page first.", "ابتدا هویت خود را در صفحهٔ بازیابی تأیید کنید."), lang))}
        <a href="{url('forgot-password', lang)}">{h(L(T("Go to recovery", "رفتن به بازیابی"), lang))}</a>
      </div>
      <div id="rp-app" hidden>
        <p class="auth-target">{h(L(T("Setting a new password for", "گذاشتن گذرواژهٔ تازه برای"), lang))}
          <strong id="rp-who" dir="ltr">—</strong></p>
        <div class="auth-status" id="rp-error" role="alert" aria-live="polite"></div>
        <div class="auth-ok" id="rp-ok" role="status" hidden>{h(L(T("Password changed. You are signed in.", "گذرواژه عوض شد. وارد شده‌اید."), lang))}</div>
        <form id="reset-form" class="auth-form" novalidate>
          <div class="field">
            <label for="rp-pass">{h(L(T("New password", "گذرواژهٔ تازه"), lang))}</label>
            <div class="input-wrap">
              <input id="rp-pass" name="rp-pass" type="password" autocomplete="new-password"
                     aria-describedby="rp-pass-msg rp-rules" required>
              <button class="reveal-btn" type="button" data-reveal="rp-pass"
                      data-show-label="{h(L(T("Show", "نمایش"), lang))}"
                      data-hide-label="{h(L(T("Hide", "پنهان"), lang))}"
                      aria-controls="rp-pass" aria-pressed="false">{h(L(T("Show", "نمایش"), lang))}</button>
            </div>
            <div class="meter" id="rp-meter" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
            <ul class="rules" id="rp-rules">{rules}</ul>
            {_msg("rp-pass")}
          </div>
          {_field("rp-pass2", L(T("Confirm new password", "تکرار گذرواژهٔ تازه"), lang), "password", "new-password", lang=lang)}
          <button class="btn btn-primary btn-wide auth-submit" type="submit"
                  data-busy-label="{h(L(T("Saving…", "در حال ذخیره…"), lang))}">
            {h(L(T("Save new password", "ذخیرهٔ گذرواژهٔ تازه"), lang))}{icon('arrow')}</button>
          <p class="auth-switch"><a href="{url('signin', lang)}">{h(L(T("Back to sign in", "بازگشت به ورود"), lang))}</a></p>
        </form>
      </div>"""
    body = auth_page(lang, "reset-password", inner)
    title, desc = meta(
        lang, "Set a new password — Fluentify", "گذاشتن گذرواژهٔ تازه — Fluentify",
        "Set a new password for your Fluentify website account.",
        "گذاشتن گذرواژهٔ تازه برای حساب وب‌سایت Fluentify.",
    )
    return page_shell(lang, "reset-password", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)


def verify(lang):
    steps = [
        (T("A link would be sent", "پیوندی فرستاده می‌شد"),
         T("Verification by email needs a transactional mail provider. None is configured for this project, so "
           "no message is sent and no link exists to expire.", 
           "تأیید با ایمیل به سرویس ایمیل تراکنشی نیاز دارد. هیچ‌کدام برای این پروژه تنظیم نشده، پس پیامی فرستاده "
           "نمی‌شود و پیوندی نیست که منقضی شود.")),
        (T("Your account still works", "حساب شما همچنان کار می‌کند"),
         T("The account area marks the address as unverified and explains why. Signing in, the plan section and "
           "password changes are unaffected.",
           "بخش حساب نشانی را تأییدنشده نشان می‌دهد و دلیلش را می‌گوید. ورود، بخش طرح و تغییر گذرواژه اثری "
           "نمی‌گیرند.")),
        (T("When it does exist", "وقتی وجود داشته باشد"),
         T("A verification link will be time-limited, single-use and tied to this account. A resend button will "
           "only appear once that service can actually deliver.",
           "پیوند تأیید زمان‌دار، یک‌بارمصرف و وابسته به همین حساب خواهد بود. دکمهٔ ارسال دوباره تنها وقتی "
           "ظاهر می‌شود که آن سرویس واقعاً بتواند تحویل دهد.")),
    ]
    timeline = "".join(
        f'<li><b>{h(L(t, lang))}</b><p>{h(L(p, lang))}</p></li>' for t, p in steps
    )
    body = f"""
<section class="auth-page">
  <div class="wrap-narrow">
    <div class="verify-card">
      <span class="pill muted">{h(L(T("Not available yet", "هنوز در دسترس نیست"), lang))}</span>
      <h1>{h(L(T("Verify your email", "تأیید ایمیل"), lang))}</h1>
      <p class="lede">{h(L(T(
        "This page exists so the state is never guessed at: email verification is not built, and the site says so "
        "instead of showing a button that cannot work.",
        "این صفحه هست تا وضعیت هیچ‌وقت حدس زده نشود: تأیید ایمیل ساخته نشده و سایت همین را می‌گوید، نه اینکه "
        "دکمه‌ای نشان دهد که کار نمی‌کند."), lang))}</p>
      <ol class="verify-steps">{timeline}</ol>
      <div class="btn-row">
        <a class="btn btn-primary" href="{url('account', lang)}">{h(L(T("Go to your account", "رفتن به حساب شما"), lang))}</a>
        <a class="btn btn-ghost" href="{url('roadmap', lang)}">{h(L(T("See it on the roadmap", "دیدنش در نقشهٔ راه"), lang))}</a>
      </div>
    </div>
  </div>
</section>"""
    title, desc = meta(
        lang, "Email verification — Fluentify", "تأیید ایمیل — Fluentify",
        "Email verification is not available yet: this project has no transactional mail service configured.",
        "تأیید ایمیل هنوز در دسترس نیست: این پروژه سرویس ایمیل تراکنشی تنظیم‌شده ندارد.",
    )
    return page_shell(lang, "verify-email", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)



# ------------------------------------------------------------------- account
def account(lang):
    body = f"""
<section class="section section-tight">
  <div class="wrap">
    <div id="acct-guest" hidden>
      <div class="auth-card" style="max-width:560px;margin-inline:auto;text-align:center">
        <div class="icon-tile small" style="margin-inline:auto">{icon('user')}</div>
        <h1 class="mt-2">{h(L(T("Sign in to see your account", "برای دیدن حسابتان وارد شوید"), lang))}</h1>
        <p class="muted">{h(L(T("The account area holds your profile, plan and security settings for this website.",
          "بخش حساب، نمایه، طرح و تنظیمات امنیتی شما را برای این وب‌سایت نگه می‌دارد."), lang))}</p>
        <div class="btn-row" style="justify-content:center">
          <a class="btn" href="{url('signin', lang)}">{h(L(T("Sign in", "ورود"), lang))}</a>
          <a class="btn btn-ghost" href="{url('signup', lang)}">{h(L(T("Create an account", "ساخت حساب"), lang))}</a>
        </div>
      </div>
    </div>

    <div id="acct-member" hidden>
      <div class="account-head">
        <div style="display:flex;gap:16px;align-items:center">
          <span class="avatar" id="acct-initials" aria-hidden="true">F</span>
          <div>
            <h2 class="acct-title">{h(L(T("Hello", "سلام"), lang))}, <span id="acct-hello">—</span></h2>
            <p><span id="acct-email">—</span></p>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <span class="pill gold" id="acct-band">—</span>
          <span class="pill" id="acct-plan-badge">{h(L(T("Free plan", "طرح رایگان"), lang))}</span>
        </div>
      </div>

      <div class="account-grid">
        <div>
          <section class="card">
            <h3>{h(L(T("Profile", "نمایه"), lang))}</h3>
            <dl class="kv">
              <div><dt>{h(L(T("Name", "نام"), lang))}</dt><dd id="acct-name">—</dd></div>
              <div><dt>{h(L(T("Username", "نام کاربری"), lang))}</dt><dd id="acct-username">—</dd></div>
              <div><dt>{h(L(T("Email", "ایمیل"), lang))}</dt><dd id="acct-email-row">—</dd></div>
              <div><dt>{h(L(T("Email status", "وضعیت ایمیل"), lang))}</dt>
                <dd><span class="pill muted" id="acct-verified">{h(L(T("Unverified — no mail service", "تأییدنشده — بی‌سرویس ایمیل"), lang))}</span></dd></div>
              <div><dt>{h(L(T("Experience", "تجربه"), lang))}</dt><dd id="acct-experience">—</dd></div>
              <div><dt>{h(L(T("Created", "تاریخ ساخت"), lang))}</dt><dd id="acct-since">—</dd></div>
              <div><dt>{h(L(T("Session", "نشست"), lang))}</dt><dd id="acct-session">—</dd></div>
            </dl>
            <p class="small muted mt-2">{h(L(T("This account lives in this browser. It is not the account inside the app.",
              "این حساب در همین مرورگر زندگی می‌کند. حساب درون برنامه نیست."), lang))}</p>
          </section>

          <section class="card mt-2" id="acct-kids-note" hidden>
            <h3>{h(L(T("A supervised account", "حساب زیر نظر سرپرست"), lang))}</h3>
            <p class="small">{h(L(T(
              "This is a child's account, confirmed by a guardian. It has no billing, no advertising and no "
              "promotions, and it stores nothing beyond the profile fields above.",
              "این حساب یک کودک است که سرپرست تأیید کرده. صورتحساب، تبلیغ و پیشنهاد ندارد و چیزی بیش از فیلدهای "
              "نمایهٔ بالا ذخیره نمی‌کند."), lang))}</p>
          </section>
        </div>

        <div>
          <section class="card">
            <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap">
              <h3 class="mt-0">{h(L(T("Subscription", "اشتراک"), lang))}</h3>
              <span class="pill slate" id="acct-plan-status">{h(L(T("No paid plan exists", "طرح پولی وجود ندارد"), lang))}</span>
            </div>
            <dl class="kv">
              <div><dt>{h(L(T("Current plan", "طرح کنونی"), lang))}</dt><dd id="acct-plan-name">—</dd></div>
              <div><dt>{h(L(T("Price", "قیمت"), lang))}</dt><dd>{h(L(T("Free", "رایگان"), lang))}</dd></div>
              <div><dt>{h(L(T("Billing period", "دورهٔ صورتحساب"), lang))}</dt><dd>{h(L(T("None", "ندارد"), lang))}</dd></div>
              <div><dt>{h(L(T("Renews on", "تمدید در"), lang))}</dt><dd>{h(L(T("Not applicable", "موضوعیت ندارد"), lang))}</dd></div>
              <div><dt>{h(L(T("Payment history", "سابقهٔ پرداخت"), lang))}</dt><dd>{h(L(T("Empty — no payments taken", "خالی — پرداختی گرفته نشده"), lang))}</dd></div>
            </dl>
            <div class="callout mt-2">
              {h(L(T(
                "There is nothing to upgrade, cancel or renew: no paid plan has been approved for Fluentify. This "
                "section is empty because the product has no billing, not because a check failed.",
                "چیزی برای ارتقا، لغو یا تمدید نیست: هیچ طرح پولی برای Fluentify تصویب نشده. این بخش خالی است چون "
                "محصول صورتحساب ندارد، نه چون بررسی‌ای شکست خورده."), lang))}
            </div>
            <p class="mt-2">{arrow_link(url('pricing', lang), L(T("See the plans and their status", "طرح‌ها و وضعیتشان را ببینید"), lang))}</p>
          </section>

          <section class="card mt-2">
            <h3>{h(L(T("Security", "امنیت"), lang))}</h3>
            <div class="form-error" id="cp-error" role="alert" aria-live="polite"></div>
            <div class="form-ok" id="cp-ok" hidden>{h(L(T("Password changed. Other sessions on this browser were signed out.",
              "گذرواژه عوض شد. نشست‌های دیگر این مرورگر بسته شدند."), lang))}</div>
            <form id="password-form" novalidate>
              <div class="field">
                <label for="cp-current">{h(L(T("Current password", "گذرواژهٔ کنونی"), lang))}</label>
                {input_block('cp-current', 'password', 'current-password', True, lang=lang, reveal=True)}
              </div>
              <div class="field">
                <label for="cp-new">{h(L(T("New password", "گذرواژهٔ تازه"), lang))}</label>
                {input_block('cp-new', 'password', 'new-password', True, lang=lang, reveal=True)}
              </div>
              <div class="field">
                <label for="cp-confirm">{h(L(T("Confirm new password", "تکرار گذرواژهٔ تازه"), lang))}</label>
                {input_block('cp-confirm', 'password', 'new-password', True, lang=lang)}
              </div>
              <div class="btn-row">
                <button class="btn btn-sm" type="submit">{h(L(T("Change password", "تغییر گذرواژه"), lang))}</button>
                <button class="btn btn-ghost btn-sm" type="button" id="btn-signout">{h(L(T("Sign out", "خروج"), lang))}</button>
              </div>
            </form>
          </section>

          <section class="card danger-zone mt-2">
            <h3>{h(L(T("Delete this account", "حذف این حساب"), lang))}</h3>
            <p class="small">{h(L(T(
              "Removes the website record from this browser: profile, session and password hash. The Fluentify app "
              "and its progress are untouched. This cannot be undone and there is no copy anywhere else.",
              "سابقهٔ وب‌سایت را از این مرورگر پاک می‌کند: نمایه، نشست و هش گذرواژه. برنامهٔ Fluentify و پیشرفتش "
              "دست‌نخورده می‌مانند. این کار بازگشت‌پذیر نیست و نسخهٔ دیگری وجود ندارد."), lang))}</p>
            <div class="form-error" id="del-error" role="alert" aria-live="polite"></div>
            <div class="btn-row mt-2">
              <button class="btn btn-sm" type="button" id="btn-delete" style="background:#8c2f41">
                {h(L(T("Delete account", "حذف حساب"), lang))}
              </button>
              <span class="small muted" id="del-hint">{h(L(T("You will be asked to confirm.", "از شما تأیید خواسته می‌شود."), lang))}</span>
            </div>
          </section>
        </div>
      </div>
    </div>
  </div>
</section>"""
    title, desc = meta(
        lang, "Your account — Fluentify", "حساب شما — Fluentify",
        "Your Fluentify website profile, plan and security settings.",
        "نمایه، طرح و تنظیمات امنیتی حساب وب‌سایت Fluentify.",
    )
    return page_shell(lang, "account", title, desc, body, scripts=("site.js", "auth.js"), noindex=True)


# ------------------------------------------------------------------ checkout
def checkout(lang):
    body = f"""
<section class="section">
  <div class="wrap-narrow">
    <span class="eyebrow">{h(L(T("Checkout", "پرداخت"), lang))}</span>
    <h1>{h(L(T("Payments are not enabled", "پرداخت‌ها فعال نیست"), lang))}</h1>
    <div class="callout warn">
      <b>{h(L(T("No payment provider is configured for Fluentify.", "هیچ درگاه پرداختی برای Fluentify تنظیم نشده است."), lang))}</b>
      {h(L(T(
        " No price has been approved, and this page cannot take a card. It will not simulate a purchase either: a "
        "fake success screen would be worse than an honest stop.",
        " هیچ قیمتی تصویب نشده و این صفحه نمی‌تواند کارت بگیرد. خرید را شبیه‌سازی هم نمی‌کند: صفحهٔ موفقیت قلابی "
        "بدتر از یک توقف صادقانه است."), lang))}
    </div>

    <h2 class="mt-4">{h(L(T("What an integration has to provide", "یکپارچه‌سازی باید چه فراهم کند"), lang))}</h2>
    <ol>
      <li>{h(L(T("Prices, currency, billing period, renewal and cancellation terms, approved by the owner.",
        "قیمت، واحد پول، دورهٔ صورتحساب، تمدید و شرایط لغو، تصویب‌شده توسط مالک."), lang))}</li>
      <li>{h(L(T("A provider available in the intended market, chosen rather than assumed.",
        "درگاهی در دسترس در بازار هدف، انتخاب‌شده نه فرض‌شده."), lang))}</li>
      <li>{h(L(T("Server-side checkout creation, so no secret ever reaches the browser.",
        "ساخت پرداخت در سمت سرور، تا هیچ رمزی به مرورگر نرسد."), lang))}</li>
      <li>{h(L(T("Signed webhooks with idempotent handling, so one payment cannot be counted twice.",
        "وبهوکِ امضاشده با پردازش تکرارناپذیر، تا یک پرداخت دو بار شمرده نشود."), lang))}</li>
      <li>{h(L(T("One authoritative entitlement record that the app and the website both read.",
        "یک سابقهٔ دسترسی معتبر که برنامه و وب‌سایت هر دو بخوانند."), lang))}</li>
      <li>{h(L(T("Explicit handling of success, failure, pending, expired and cancelled payments.",
        "برخورد روشن با پرداخت موفق، ناموفق، در انتظار، منقضی و لغوشده."), lang))}</li>
    </ol>
    <p class="mt-3">{h(L(T(
      "The contract for all six is written down in the repository (website/docs/PAYMENTS.md) so the work can be "
      "reviewed before a line of billing code is added.",
      "قرارداد هر شش مورد در مخزن نوشته شده (website/docs/PAYMENTS.md) تا کار پیش از افزودن یک خط کد صورتحساب "
      "بازبینی شود."), lang))}</p>

    <div class="card mt-4">
      <h3>{h(L(T("What you can do today", "امروز چه می‌توانید بکنید"), lang))}</h3>
      <ul class="feature-list">
        <li>{icon('check')}<span>{h(L(T("Use the whole app for free, offline.", "تمام برنامه را رایگان و آفلاین به کار ببرید."), lang))}</span></li>
        <li>{icon('check')}<span>{h(L(T("Create a website account — it costs nothing and unlocks nothing paid.",
          "حساب وب‌سایت بسازید — هزینه‌ای ندارد و چیز پولی را باز نمی‌کند."), lang))}</span></li>
        <li>{icon('check')}<span>{h(L(T("Read exactly what a subscription will have to do before one exists.",
          "دقیقاً بخوانید اشتراک پیش از وجود داشتن باید چه کار کند."), lang))}</span></li>
      </ul>
      <div class="btn-row mt-3">
        <a class="btn" href="{url('download', lang)}">{icon('download')}{h(L(T("Get Fluentify", "دریافت برنامه"), lang))}</a>
        <a class="btn btn-ghost" href="{url('pricing', lang)}">{h(L(T("Back to pricing", "بازگشت به قیمت‌ها"), lang))}</a>
      </div>
    </div>
  </div>
</section>"""
    title, desc = meta(
        lang, "Checkout status — Fluentify", "وضعیت پرداخت — Fluentify",
        "Checkout is not enabled: no payment provider is configured and no price has been approved.",
        "پرداخت فعال نیست: هیچ درگاهی تنظیم نشده و هیچ قیمتی تصویب نشده است.",
    )
    return page_shell(lang, "checkout", title, desc, body, scripts=("site.js",), noindex=True)


# ---------------------------------------------------------------------- 404
def not_found(lang):
    body = f"""
<section class="section">
  <div class="wrap-narrow" style="text-align:center">
    <span class="eyebrow">{h(L(T("404", "۴۰۴"), lang))}</span>
    <h1>{h(L(T("This page does not exist", "این صفحه وجود ندارد"), lang))}</h1>
    <p class="lede">{h(L(T("The link may be old, or the page may have moved. The rest of the site is here.",
      "ممکن است پیوند قدیمی باشد یا صفحه جابه‌جا شده باشد. بقیهٔ سایت اینجاست."), lang))}</p>
    <div class="btn-row" style="justify-content:center;margin-top:24px">
      <a class="btn" href="{url('', lang)}">{h(L(T("Go home", "رفتن به خانه"), lang))}</a>
      <a class="btn btn-ghost" href="{url('features', lang)}">{h(L(T("See the features", "دیدن امکانات"), lang))}</a>
      <a class="btn btn-ghost" href="{url('download', lang)}">{h(L(T("Download", "دانلود"), lang))}</a>
    </div>
  </div>
</section>"""
    title, desc = meta(lang, "Page not found — Fluentify", "صفحه پیدا نشد — Fluentify",
                       "That page does not exist.", "آن صفحه وجود ندارد.")
    return page_shell(lang, "", title, desc, body, noindex=True)
