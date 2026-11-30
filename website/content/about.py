"""About-page narrative: vision, approach, development philosophy, authorship.

Kept apart from product.py because these are statements about the project
rather than claims about the app. Nothing here invents a team, a founding date,
a funding round or a credential: the honest answer is that this is a small
independent project whose public history is the record.
"""

from __future__ import annotations

from .site import T

INTRO = T(
    "Fluentify is an English tutor for Persian speakers who study alone: a written CEFR path, a real "
    "dictionary, practice that ends in a task, and a level check that refuses to flatter. It runs on Android "
    "and on a computer, offline, and it has a separate experience for children.",
    "Fluentify آموزگار انگلیسی برای فارسی‌زبانانی است که تنها درس می‌خوانند: مسیر نوشته‌شدهٔ CEFR، واژه‌نامه‌ای "
    "واقعی، تمرینی که به یک کار می‌رسد، و سنجش سطحی که چاپلوسی نمی‌کند. روی اندروید و رایانه، آفلاین کار "
    "می‌کند و تجربه‌ای جدا برای کودکان دارد.",
)

VISION = {
    "heading": T("Where it is going", "به کجا می‌رود"),
    "body": [
        T(
            "The direction is narrow on purpose: keep the whole course usable without a connection, make the "
            "same account work in the app and on this website through a real identity service, and let one "
            "signed entitlement record travel between them. Those are the items the roadmap lists as planned.",
            "مسیر آگاهانه باریک است: تمام دوره بدون اینترنت قابل استفاده بماند، همان حساب با یک سرویس هویت "
            "واقعی در برنامه و این وب‌سایت کار کند، و یک سابقهٔ دسترسی امضاشده میان آن دو جابه‌جا شود. همین "
            "موارد در نقشهٔ راه به‌عنوان برنامه‌ریزی‌شده آمده‌اند.",
        ),
        T(
            "No date is attached to any of it. A vision that arrives as a launch calendar is a marketing "
            "document; this one is a direction with the dependencies named.",
            "به هیچ‌کدام تاریخی پیوست نشده. چشم‌اندازی که به‌صورت تقویم انتشار می‌آید یک سند تبلیغاتی است؛ این "
            "یکی مسیری است با نام بردن پیش‌نیازها.",
        ),
    ],
}

APPROACH = [
    {
        "icon": "route",
        "title": T("Order before volume", "ترتیب پیش از حجم"),
        "text": T(
            "A learner should not have to build a syllabus out of a search box. Seven levels, 216 lessons and "
            "749 exercises are ordered, and each level closes with a paper.",
            "زبان‌آموز نباید مجبور باشد از یک جعبهٔ جست‌وجو برنامهٔ درسی بسازد. هفت سطح، ۲۱۶ درس و ۷۴۹ تمرین "
            "مرتب‌اند و هر سطح با یک آزمون بسته می‌شود.",
        ),
    },
    {
        "icon": "measure",
        "title": T("CEFR, applied honestly", "CEFR، به‌درستی"),
        "text": T(
            "Seven skills are measured separately and a skipped band is never reported as proven. The level "
            "check is allowed to say less than the learner hoped.",
            "هفت مهارت جداگانه سنجیده می‌شود و سطح نادیده هرگز اثبات‌شده گزارش نمی‌شود. سنجش سطح اجازه دارد "
            "کمتر از انتظار زبان‌آموز بگوید.",
        ),
    },
    {
        "icon": "bilingual",
        "title": T("Both languages, in the same line", "هر دو زبان، در یک خط"),
        "text": T(
            "English comes first with the Persian directly under it, in the interface, the stories and the "
            "questions — not in a second tab the learner has to keep switching to.",
            "انگلیسی اول می‌آید و فارسی بی‌واسطه زیرش، در رابط، داستان‌ها و پرسش‌ها — نه در زبانهٔ دومی که "
            "زبان‌آموز مدام باید عوضش کند.",
        ),
    },
    {
        "icon": "target",
        "title": T("Every screen ends in a task", "هر صفحه به یک کار می‌رسد"),
        "text": T(
            "Read it, say it, use the word, answer the question. Practice drills, the analyser and the chat "
            "exist so the lesson leaves the page.",
            "بخوان، بگو، واژه را به کار ببر، پاسخ بده. تمرین‌ها، تحلیل‌گر و گفت‌وگو برای همین‌اند که درس از "
            "صفحه بیرون بیاید.",
        ),
    },
    {
        "icon": "offline",
        "title": T("The device is the product", "دستگاه، خودِ محصول است"),
        "text": T(
            "The course, the dictionary and the chat knowledge ship with the app. No server in the learning "
            "path means no outage and no session gate on a lesson.",
            "دوره، واژه‌نامه و دانش گفت‌وگو همراه برنامه‌اند. نبود سرور در مسیر یادگیری یعنی بی‌قطعی و "
            "بی‌دروازهٔ نشست روی درس.",
        ),
    },
    {
        "icon": "layers",
        "title": T("Two ages, one standard", "دو سن، یک استاندارد"),
        "text": T(
            "Kids gets simpler words, a warmer palette and firmer guardrails. It does not get a lower ceiling: "
            "an advanced child stays advanced.",
            "کودکان واژه‌های ساده‌تر، رنگ گرم‌تر و مرزهای محکم‌تر می‌گیرد. سقف پایین‌تر نمی‌گیرد: کودک "
            "پیشرفته پیشرفته می‌ماند.",
        ),
    },
]

DEVELOPMENT = [
    {
        "title": T("Educational accuracy", "دقت آموزشی"),
        "text": T(
            "Content is written against the CEFR bands and reviewed as content, not generated at runtime. The "
            "app would rather say a word has no Persian gloss than print an English definition under a "
            "Persian label.",
            "محتوا بر پایهٔ سطح‌های CEFR نوشته و به‌عنوان محتوا بازبینی می‌شود، نه در زمان اجرا تولید. برنامه "
            "ترجیح می‌دهد بگوید واژه معنی فارسی ندارد، تا اینکه تعریف انگلیسی زیر برچسب فارسی چاپ کند.",
        ),
    },
    {
        "title": T("Technical reliability", "اتکای فنی"),
        "text": T(
            "The desktop build is pure Python with no dependencies; the APK runs the same engine ported to "
            "JavaScript, and a parity suite compares the two so they cannot drift apart quietly.",
            "نسخهٔ رایانه پایتون خالص و بی‌وابستگی است؛ APK همان موتور پورت‌شده به جاوااسکریپت را اجرا "
            "می‌کند و مجموعهٔ آزمون هم‌ارزی دو را مقایسه می‌کند تا بی‌صدا از هم دور نشوند.",
        ),
    },
    {
        "title": T("Usability and accessibility", "کاربردپذیری و دسترس‌پذیری"),
        "text": T(
            "Keyboard order, visible focus, real labels, contrast checked against the palette, reduced-motion "
            "respected, and a Persian layout built right-to-left rather than flipped afterwards.",
            "ترتیب صفحه‌کلید، فوکوس دیدنی، برچسب‌های واقعی، کنتراست بررسی‌شده با پوسته، احترام به کاهش حرکت، "
            "و چیدمان فارسی از پایه راست‌به‌چپ، نه برگردانده‌شده در پایان.",
        ),
    },
    {
        "title": T("Responsible technology", "فناوری مسئولانه"),
        "text": T(
            "No analytics, no ads, no third-party scripts, no model calls in the learning path, and no "
            "account server holding a learner's progress. What is collected is written down in the privacy "
            "policy, in the same words the code uses.",
            "بی‌تحلیل، بی‌تبلیغ، بی‌اسکریپت شخص ثالث، بی‌فراخوانی مدل در مسیر یادگیری، و بی‌سرور حسابی که "
            "پیشرفت زبان‌آموز را نگه دارد. آنچه جمع می‌شود در سیاست حریم خصوصی با همان واژه‌هایی نوشته شده "
            "که کد به کار می‌برد.",
        ),
    },
    {
        "title": T("Continuous improvement", "بهبود پیوسته"),
        "text": T(
            "Work is done in the open: the roadmap, the issues and the build pipeline are public, and a "
            "finished item moves columns rather than disappearing from the page.",
            "کار آشکارا انجام می‌شود: نقشهٔ راه، ISSUE‌ها و خط تولید ساخت عمومی‌اند و کار تمام‌شده ستون عوض "
            "می‌کند، نه اینکه از صفحه محو شود.",
        ),
    },
    {
        "title": T("Honesty as a feature", "صداقت به‌عنوان یک ویژگی"),
        "text": T(
            "Where something is missing — a store listing, an email service, a payment provider — the product "
            "says so on the page where a visitor would expect it, instead of hiding the gap behind a button.",
            "جایی که چیزی نیست — صفحهٔ فروشگاه، سرویس ایمیل، درگاه پرداخت — محصول همان‌جا که بازدیدکننده "
            "انتظار دارد می‌گوید، نه اینکه کمبود را پشت یک دکمه پنهان کند.",
        ),
    },
]

TEAM = {
    "heading": T("Who builds it", "چه کسی می‌سازد"),
    "body": [
        T(
            "Fluentify is a small, independent project. No team page is published here, because no names, "
            "photographs or biographies have been approved for publication — and inventing a staff list to "
            "look larger would be the opposite of what this product is for.",
            "Fluentify پروژه‌ای کوچک و مستقل است. هیچ صفحهٔ تیمی اینجا منتشر نشده، چون هیچ نام، عکس یا "
            "زندگی‌نامه‌ای برای انتشار تأیید نشده — و ساختن فهرست کارمند برای بزرگ‌تر دیده شدن، وارونهٔ "
            "همان چیزی است که این محصول برایش ساخته شده.",
        ),
        T(
            "The public repository is the record: commits, issues and the build history show who has worked "
            "on what, with dates, and nothing here restates that in a form that could drift from it.",
            "مخزن عمومی خودِ سند است: کامیت‌ها، ISSUE‌ها و تاریخ ساخت نشان می‌دهند چه کسی روی چه چیزی کار "
            "کرده، با تاریخ، و هیچ‌چیز اینجا آن را در قالبی تکرار نمی‌کند که بتواند از آن جدا بیفتد.",
        ),
    ],
    "link": T("See the project on GitHub", "دیدن پروژه در GitHub"),
}

STORY = {
    "heading": T("How it started", "چگونه آغاز شد"),
    "body": [
        T(
            "Fluentify began with a practical complaint rather than a business plan: there is no shortage of "
            "English material for Persian speakers, and there is a shortage of material that is ordered, "
            "bilingual, honest about level, and available when the internet is not.",
            "Fluentify با یک گلایهٔ عملی آغاز شد، نه با یک طرح تجاری: کمبود محتوای انگلیسی برای فارسی‌زبانان "
            "نیست؛ کمبود محتوایی است که مرتب باشد، دوزبانه باشد، دربارهٔ سطح صادق باشد و وقتی اینترنت نیست در "
            "دسترس باشد.",
        ),
        T(
            "The product grew in the order the repository records: a desktop build in pure Python, then the "
            "same engine ported to the APK, then the children's experience on the same account, then this "
            "website as a separate product. Each step is listed on the roadmap as completed work, with no "
            "invented launch dates.",
            "محصول به همان ترتیبی رشد کرد که مخزن ثبت می‌کند: نسخهٔ رایانه با پایتون خالص، سپس همان موتور "
            "پورت‌شده به APK، سپس تجربهٔ کودکان روی همان حساب، و سپس این وب‌سایت به‌عنوان محصولی جدا. هر گام "
            "در نقشهٔ راه به‌عنوان کار انجام‌شده آمده، بی‌تاریخ انتشار ساختگی.",
        ),
    ],
}
