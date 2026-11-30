"""Product resources: the short directory of everything a person needs to
operate Fluentify.

Every entry points at a page that exists on this site, or at a section of one.
Nothing here is a lesson, a worksheet or downloadable study material: those live
in the application, and a resource that duplicated them would be a second
product. `href` is "<slug>#<fragment>" or just a slug.
"""

from __future__ import annotations

from .site import T

REVIEWED = "2026-11-28"

RESOURCE_CATEGORIES = [
    {"id": "start", "title": T("Getting started", "شروع کار")},
    {"id": "install", "title": T("Installation and updates", "نصب و به‌روزرسانی")},
    {"id": "account", "title": T("Account and security", "حساب و امنیت")},
    {"id": "kids", "title": T("Kids experience", "تجربهٔ کودکان")},
    {"id": "adults", "title": T("Adults experience", "تجربهٔ بزرگسالان")},
    {"id": "billing", "title": T("Subscription and billing", "اشتراک و صورت‌حساب")},
    {"id": "trouble", "title": T("Troubleshooting", "عیب‌یابی")},
    {"id": "docs", "title": T("Product documentation", "مستندات محصول")},
    {"id": "releases", "title": T("Release notes", "یادداشت انتشار")},
]

RESOURCES = [
    {
        "id": "what-is",
        "title": T("What Fluentify is", "Fluentify چیست"),
        "desc": T(
            "The product in one page: a CEFR path, a dictionary, practice and a level check, on Android and "
            "desktop, offline.",
            "محصول در یک صفحه: مسیر CEFR، واژه‌نامه، تمرین و سنجش سطح، روی اندروید و رایانه، آفلاین.",
        ),
        "category": "start",
        "type": T("Overview", "معرفی"),
        "icon": "spark",
        "href": "features",
        "updated": REVIEWED,
        "tags": [T("overview", "معرفی"), T("features", "امکانات")],
    },
    {
        "id": "compare-experiences",
        "title": T("Kids or Adults?", "کودکان یا بزرگسالان؟"),
        "desc": T(
            "How the age given at sign-up chooses the experience, and what each one contains.",
            "سن گفته‌شده در ثبت‌نام چگونه تجربه را انتخاب می‌کند و هر یک چه دارد.",
        ),
        "category": "start",
        "type": T("Guide", "راهنما"),
        "icon": "bilingual",
        "href": "faq#kids-difference",
        "updated": REVIEWED,
        "tags": [T("kids", "کودکان"), T("adults", "بزرگسالان"), T("age", "سن")],
    },
    {
        "id": "download-android",
        "title": T("Download the Android APK", "دریافت APK اندروید"),
        "desc": T(
            "Where the build comes from, how to install it, and why Android shows a warning.",
            "ساخت از کجا می‌آید، چگونه نصب شود و چرا اندروید هشدار می‌دهد.",
        ),
        "category": "install",
        "type": T("Guide", "راهنما"),
        "icon": "phone",
        "href": "download#android",
        "updated": REVIEWED,
        "tags": [T("android", "اندروید"), T("apk", "APK"), T("install", "نصب")],
    },
    {
        "id": "download-desktop",
        "title": T("Run it on a computer", "اجرا روی رایانه"),
        "desc": T(
            "Python 3.9 or newer, two commands, and http://localhost:8765.",
            "پایتون ۳٫۹ یا بالاتر، دو فرمان، و http://localhost:8765.",
        ),
        "category": "install",
        "type": T("Guide", "راهنما"),
        "icon": "grid",
        "href": "download#desktop",
        "updated": REVIEWED,
        "tags": [T("desktop", "رایانه"), T("python", "پایتون")],
    },
    {
        "id": "updates",
        "title": T("How updates arrive", "به‌روزرسانی‌ها چگونه می‌رسند"),
        "desc": T(
            "CI rebuilds the APK on every change; the desktop build updates with a git pull. No silent channel.",
            "CI با هر تغییر APK را دوباره می‌سازد؛ نسخهٔ رایانه با git pull به‌روز می‌شود. بی‌کانال بی‌صدا.",
        ),
        "category": "install",
        "type": T("Reference", "مرجع"),
        "icon": "layers",
        "href": "faq#updates",
        "updated": REVIEWED,
        "tags": [T("update", "به‌روزرسانی"), T("version", "نسخه")],
    },
    {
        "id": "install-guide",
        "title": T("Installing the Android build, step by step", "نصب نسخهٔ اندروید، قدم به قدم"),
        "desc": T(
            "The full route from the CI run to the first launch, including the unknown-source warning.",
            "تمام مسیر از اجرای CI تا نخستین اجرا، همراه با هشدار منبع ناشناس.",
        ),
        "category": "install",
        "type": T("Article", "مقاله"),
        "icon": "book",
        "href": "blog/installing-the-android-build",
        "updated": REVIEWED,
        "tags": [T("android", "اندروید"), T("install", "نصب")],
    },
    {
        "id": "website-account",
        "title": T("Create and use a website account", "ساخت و استفاده از حساب وب‌سایت"),
        "desc": T(
            "The account lives in this browser, needs no email confirmation, and does not unlock the app.",
            "حساب در همین مرورگر است، تأیید ایمیل نمی‌خواهد و برنامه را باز نمی‌کند.",
        ),
        "category": "account",
        "type": T("Guide", "راهنما"),
        "icon": "user",
        "href": "faq#website-account",
        "updated": REVIEWED,
        "tags": [T("account", "حساب"), T("signup", "ثبت‌نام")],
    },
    {
        "id": "password",
        "title": T("Change your password", "تغییر گذرواژه"),
        "desc": T(
            "The account page form: current password, new password, a fresh salt and re-hash.",
            "فرم صفحهٔ حساب: گذرواژهٔ کنونی، گذرواژهٔ تازه، نمک تازه و هش دوباره.",
        ),
        "category": "account",
        "type": T("Guide", "راهنما"),
        "icon": "lock",
        "href": "faq#change-password",
        "updated": REVIEWED,
        "tags": [T("password", "گذرواژه"), T("security", "امنیت")],
    },
    {
        "id": "recovery",
        "title": T("Recover a forgotten password", "بازیابی گذرواژهٔ فراموش‌شده"),
        "desc": T(
            "Username plus email, in the same browser, opens a 15-minute reset window. No email is sent.",
            "نام کاربری به‌همراه ایمیل، در همان مرورگر، پنجرهٔ بازیابی ۱۵ دقیقه‌ای باز می‌کند. ایمیلی فرستاده نمی‌شود.",
        ),
        "category": "account",
        "type": T("Guide", "راهنما"),
        "icon": "shield",
        "href": "faq#recover",
        "updated": REVIEWED,
        "tags": [T("recover", "بازیابی"), T("password", "گذرواژه")],
    },
    {
        "id": "kids",
        "title": T("Fluentify Kids, explained", "Fluentify Kids، با توضیح"),
        "desc": T(
            "What is different for under-15s, what is guarded, and why the CEFR ceiling is unchanged.",
            "برای زیر ۱۵ سال چه متفاوت است، چه چیزی مراقبت می‌شود و چرا سقف CEFR تغییر نمی‌کند.",
        ),
        "category": "kids",
        "type": T("Overview", "معرفی"),
        "icon": "spark",
        "href": "features#kids-detail",
        "updated": REVIEWED,
        "tags": [T("kids", "کودکان"), T("content", "محتوا")],
    },
    {
        "id": "kids-design",
        "title": T("Designing Kids mode", "طراحی حالت کودکان"),
        "desc": T(
            "The decisions behind the warmer palette, the shorter content set and the firmer guardrails.",
            "تصمیم‌های پشت رنگ گرم‌تر، محتوای کوتاه‌تر و مرزهای محکم‌تر.",
        ),
        "category": "kids",
        "type": T("Article", "مقاله"),
        "icon": "book",
        "href": "blog/designing-kids-mode-without-lowering-the-ceiling",
        "updated": REVIEWED,
        "tags": [T("kids", "کودکان"), T("design", "طراحی")],
    },
    {
        "id": "adults",
        "title": T("What the adult app contains", "برنامهٔ بزرگسالان چه دارد"),
        "desc": T(
            "Seven levels, 216 lessons, the dictionary, grammar, reading, listening and stories.",
            "هفت سطح، ۲۱۶ درس، واژه‌نامه، دستور زبان، خواندن، شنیدن و داستان.",
        ),
        "category": "adults",
        "type": T("Overview", "معرفی"),
        "icon": "route",
        "href": "features#adults-detail",
        "updated": REVIEWED,
        "tags": [T("adults", "بزرگسالان"), T("features", "امکانات")],
    },
    {
        "id": "level-check",
        "title": T("How the level check is scored", "سنجش سطح چگونه نمره می‌گیرد"),
        "desc": T(
            "Seven skills, up to 65 questions, and the rule against claiming a band the answers do not support.",
            "هفت مهارت، حداکثر ۶۵ پرسش، و قاعدهٔ ادعا نکردن سطحی که پاسخ‌ها پشتیبانی نمی‌کنند.",
        ),
        "category": "adults",
        "type": T("Article", "مقاله"),
        "icon": "measure",
        "href": "blog/what-the-level-check-will-not-claim",
        "updated": REVIEWED,
        "tags": [T("level", "سطح"), T("cefr", "CEFR")],
    },
    {
        "id": "plans",
        "title": T("Plans and what they cost", "طرح‌ها و هزینه‌شان"),
        "desc": T(
            "One free plan today; the paid column documents what is not for sale.",
            "امروز یک طرح رایگان؛ ستون پولی نشان می‌دهد چه چیزی فروشی نیست.",
        ),
        "category": "billing",
        "type": T("Reference", "مرجع"),
        "icon": "chart",
        "href": "pricing",
        "updated": REVIEWED,
        "tags": [T("pricing", "قیمت"), T("plans", "طرح")],
    },
    {
        "id": "checkout",
        "title": T("Why checkout is closed", "چرا پرداخت بسته است"),
        "desc": T(
            "The dependency list a real payment integration has to satisfy before a button can exist.",
            "فهرست پیش‌نیازهایی که یکپارچه‌سازی واقعی پرداخت پیش از وجود دکمه باید برآورده کند.",
        ),
        "category": "billing",
        "type": T("Reference", "مرجع"),
        "icon": "lock",
        "href": "checkout",
        "updated": REVIEWED,
        "tags": [T("payment", "پرداخت"), T("checkout", "پرداخت")],
    },
    {
        "id": "crash",
        "title": T("The app crashed — what to do", "برنامه از کار افتاد — چه کنم"),
        "desc": T(
            "What to include in a report, and why a restart usually keeps your progress.",
            "در گزارش چه بنویسید و چرا راه‌اندازی دوباره معمولاً پیشرفت را نگه می‌دارد.",
        ),
        "category": "trouble",
        "type": T("Guide", "راهنما"),
        "icon": "warning",
        "href": "faq#crash",
        "updated": REVIEWED,
        "tags": [T("crash", "خطا"), T("bug", "باگ")],
    },
    {
        "id": "no-signal",
        "title": T("Using it without a connection", "استفاده بدون اینترنت"),
        "desc": T(
            "What is bundled, what speech needs from the device, and what never leaves it.",
            "چه چیزی همراه است، گفتار چه چیزی از دستگاه می‌خواهد و چه چیزی هرگز بیرون نمی‌رود.",
        ),
        "category": "trouble",
        "type": T("Reference", "مرجع"),
        "icon": "offline",
        "href": "faq#offline",
        "updated": REVIEWED,
        "tags": [T("offline", "آفلاین"), T("internet", "اینترنت")],
    },
    {
        "id": "roadmap",
        "title": T("Development roadmap", "نقشهٔ راه توسعه"),
        "desc": T(
            "Completed, in progress and planned work, with no promised launch dates.",
            "کارهای انجام‌شده، در جریان و برنامه‌ریزی‌شده، بی‌وعدهٔ تاریخ انتشار.",
        ),
        "category": "releases",
        "type": T("Release note", "یادداشت انتشار"),
        "icon": "route",
        "href": "roadmap",
        "updated": REVIEWED,
        "tags": [T("roadmap", "نقشهٔ راه"), T("status", "وضعیت")],
    },
    {
        "id": "privacy",
        "title": T("Privacy policy", "سیاست حفظ حریم خصوصی"),
        "desc": T(
            "What this site stores in your browser, what it never collects, and how a child's account is handled.",
            "این سایت چه چیزی در مرورگر شما نگه می‌دارد، چه چیزی هرگز جمع نمی‌کند و حساب کودک چگونه اداره می‌شود.",
        ),
        "category": "docs",
        "type": T("Policy", "سیاست"),
        "icon": "shield",
        "href": "privacy",
        "updated": REVIEWED,
        "tags": [T("privacy", "حریم خصوصی"), T("data", "داده")],
    },
    {
        "id": "terms",
        "title": T("Terms of service", "شرایط استفاده"),
        "desc": T(
            "Accounts, acceptable use, plans, availability and ownership, in plain language.",
            "حساب‌ها، استفادهٔ مجاز، طرح‌ها، دسترس‌پذیری و مالکیت، به زبان روشن.",
        ),
        "category": "docs",
        "type": T("Policy", "سیاست"),
        "icon": "book",
        "href": "terms",
        "updated": REVIEWED,
        "tags": [T("terms", "شرایط")],
    },
    {
        "id": "help",
        "title": T("Help centre", "مرکز راهنما"),
        "desc": T(
            "Every published answer, searchable by keyword and grouped by topic.",
            "همهٔ پاسخ‌های منتشرشده، قابل جست‌وجو با کلیدواژه و گروه‌بندی‌شده بر پایهٔ موضوع.",
        ),
        "category": "docs",
        "type": T("Reference", "مرجع"),
        "icon": "target",
        "href": "faq",
        "updated": REVIEWED,
        "tags": [T("help", "راهنما"), T("faq", "پرسش‌ها")],
    },
    {
        "id": "contact",
        "title": T("Contact the project", "تماس با پروژه"),
        "desc": T(
            "The public issue tracker, what to include, and what this site cannot send.",
            "بخش ISSUE عمومی، چه چیزی بنویسید، و این سایت چه چیزی نمی‌تواند بفرستد.",
        ),
        "category": "docs",
        "type": T("Reference", "مرجع"),
        "icon": "mail",
        "href": "contact",
        "updated": REVIEWED,
        "tags": [T("contact", "تماس"), T("support", "پشتیبانی")],
    },
]


def category_title(cat_id: str):
    for c in RESOURCE_CATEGORIES:
        if c["id"] == cat_id:
            return c["title"]
    return T("Resources", "منابع")
