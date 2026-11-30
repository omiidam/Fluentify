"""Copy for the features page.

The capabilities themselves come from `product.FEATURE_GROUPS`; this file holds
only the words around them, so the page can be read as a dossier rather than a
list of cards. Nothing here describes a feature that is not in the build.
"""

from __future__ import annotations

from .site import T

KICKERS = {
    "structure": T("The course", "دوره"),
    "language": T("The language", "زبان"),
    "practice": T("The practice", "تمرین"),
    "management": T("The record", "سند"),
}

PAGE = {
    "eyebrow": T("Feature dossier", "پروندهٔ امکانات"),
    "lede": T(
        "Four chapters, in the order a learner meets them: the course that sets the order, the language work "
        "that fills it, the practice that makes it stay, and the record that keeps it. Every line on this page "
        "is in the build you can download today.",
        "چهار فصل، به همان ترتیبی که زبان‌آموز با آن روبه‌رو می‌شود: دوره‌ای که ترتیب را می‌سازد، کار زبانی که "
        "آن را پر می‌کند، تمرینی که ماندگارش می‌کند و سندی که نگهش می‌دارد. هر خط این صفحه در همان نسخه‌ای "
        "است که همین امروز می‌توانید دریافت کنید.",
    ),
    "claim": T(
        "No roadmap items, no mockups, no feature waiting on a server.",
        "بی‌قلم از نقشهٔ راه، بی‌ماکت، بی‌ویژگی در انتظار سرور.",
    ),
    "toc": T("In this dossier", "در این پرونده"),
    "get": T("Get Fluentify", "دریافت برنامه"),
    "screens_cta": T("See the screens", "دیدن تصاویر"),
    "inside_eyebrow": T("Look inside", "نگاهی به درون"),
    "inside_title": T("Three screens, captured from the build", "سه صفحه، برگرفته از خود برنامه"),
    "inside_body": T(
        "Vocabulary, grammar and the level check — the three places most of the work happens. Every image opens "
        "full size, and each was taken from the running application rather than drawn for this page.",
        "واژگان، دستور زبان و سنجش سطح — سه جایی که بیشتر کار در آن رخ می‌دهد. هر تصویر در اندازهٔ کامل باز "
        "می‌شود و همه از برنامهٔ در حال اجرا گرفته شده‌اند، نه برای این صفحه کشیده شده‌اند.",
    ),
    "exp_eyebrow": T("Two experiences", "دو تجربه"),
    "exp_title": T("One product, two interfaces", "یک محصول، دو رابط"),
    "exp_body": T(
        "Age is asked once, at sign-up, and it decides the whole surface: content, palette, pacing and the "
        "guardrails around it. The language engine underneath is the same for both.",
        "سن یک‌بار در ثبت‌نام پرسیده می‌شود و کل سطح را تعیین می‌کند: محتوا، رنگ، آهنگ و مرزهای پیرامونش. موتور "
        "زبانی زیر هر دو یکی است.",
    ),
    "exp_link": T("See the screens", "دیدن تصاویر"),
    "honest_title": T("No lessons live here.", "هیچ درسی اینجا نیست."),
    "honest_body": T(
        "The website describes the app; it does not teach. Lessons, vocabulary lists, exercises and reading "
        "passages stay in the application, where progress can be recorded and the content can be kept current. "
        "The screenshots on this site are pictures of the interface, not working study material.",
        "وب‌سایت برنامه را معرفی می‌کند؛ درس نمی‌دهد. درس‌ها، فهرست واژه‌ها، تمرین‌ها و متن‌های خواندن در برنامه "
        "می‌مانند، جایی که پیشرفت ثبت می‌شود و محتوا به‌روز می‌ماند. تصاویر این سایت نمای رابط برنامه‌اند، نه "
        "مواد درسی قابل استفاده.",
    ),
    "next_eyebrow": T("Keep going", "ادامه"),
    "next_title": T("Where a visitor usually goes next", "بازدیدکننده معمولاً کجا می‌رود"),
    "next": [
        {
            "icon": "grid",
            "title": T("Every screen", "همهٔ صفحه‌ها"),
            "text": T(
                "The interface, captured screen by screen — adults and kids side by side.",
                "رابط برنامه، صفحه به صفحه — بزرگسالان و کودکان کنار هم.",
            ),
            "href": "showcase",
            "link": T("Open the showcase", "دیدن تصاویر"),
        },
        {
            "icon": "route",
            "title": T("What ships next", "چه چیزی بعد می‌رسد"),
            "text": T(
                "Completed, in progress and planned — kept apart, with no promised dates.",
                "انجام‌شده، در جریان و برنامه‌ریزی‌شده — جدا از هم، بی‌تاریخ وعده‌داده‌شده.",
            ),
            "href": "roadmap",
            "link": T("Read the roadmap", "خواندن نقشهٔ راه"),
        },
        {
            "icon": "book",
            "title": T("Questions, answered", "پرسش‌ها، پاسخ‌داده"),
            "text": T(
                "What works offline, what the app cannot assess, and how accounts behave.",
                "چه چیزی آفلاین کار می‌کند، برنامه چه چیزی را نمی‌سنجد و حساب‌ها چگونه رفتار می‌کنند.",
            ),
            "href": "faq",
            "link": T("Open the FAQ", "رفتن به پرسش‌های متداول"),
        },
    ],
}
