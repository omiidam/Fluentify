"""Public website content — the one place these facts are written down.

Everything in this file is checked against the shipped product (README.md,
version.properties, the FAQ the app answers from). If a fact changes in the app
it should change here, and nowhere else: the page templates read these values
and never restate them.

A string is either plain, or a 2-tuple (English, Persian).
"""

from __future__ import annotations


def T(en: str, fa: str) -> tuple[str, str]:
    return (en, fa)


SITE = {
    "name": "Fluentify",
    "tagline": T("English that sticks, one day at a time", "انگلیسی که می‌ماند؛ روزی یک قدم"),
    "description": T(
        "Fluentify is a bilingual English-learning app for Persian speakers: a CEFR learning path, "
        "vocabulary, grammar, reading, listening, stories and a level check — all on the device, "
        "all offline, with a separate experience for children.",
        "Fluentify یک برنامهٔ یادگیری انگلیسی دوزبانه برای فارسی‌زبانان است: مسیر یادگیری CEFR، واژه، "
        "دستور زبان، خواندن، شنیدن، داستان و سنجش سطح — همه روی دستگاه، همه آفلاین، با تجربه‌ای جدا برای کودکان.",
    ),
    "repo": "https://github.com/omiidam/Fluentify",
    "issues": "https://github.com/omiidam/Fluentify/issues",
    "apk_workflow": "https://github.com/omiidam/Fluentify/actions/workflows/build-apk.yml",
    "copyright_holder": "Fluentify",
}

# Stands in the header, the footer and the sitemap. Slugs are the same in both
# languages; the Persian tree lives under /fa/.
NAV = [
    ("", T("Home", "خانه")),
    ("features", T("Features", "امکانات")),
    ("pricing", T("Pricing", "قیمت‌ها")),
    ("blog", T("Journal", "ژورنال")),
    ("faq", T("Help", "راهنما")),
    ("about", T("About", "درباره")),
]

FOOTER_LINKS = [
    ("features", T("Features", "امکانات")),
    ("showcase", T("App screenshots", "تصاویر برنامه")),
    ("download", T("Download", "دانلود")),
    ("pricing", T("Pricing & plans", "قیمت‌ها و طرح‌ها")),
    ("roadmap", T("Development roadmap", "نقشهٔ راه توسعه")),
    ("blog", T("Journal & news", "ژورنال و خبرها")),
    ("faq", T("Help centre", "مرکز راهنما")),
    ("resources", T("Resources", "منابع")),
    ("about", T("About Fluentify", "دربارهٔ Fluentify")),
    ("contact", T("Contact", "تماس")),
]

FOOTER_ACCOUNT = [
    ("signup", T("Create an account", "ساخت حساب")),
    ("signin", T("Sign in", "ورود")),
    ("account", T("Your account", "حساب شما")),
    ("forgot-password", T("Password recovery", "بازیابی گذرواژه")),
]

FOOTER_LEGAL = [
    ("privacy", T("Privacy policy", "سیاست حفظ حریم خصوصی")),
    ("terms", T("Terms of service", "شرایط استفاده")),
]

# ---------------------------------------------------------------- downloads
# The Android app is built by the project's own GitHub Actions workflow. There
# is no store listing and no public download URL of this project's own, so the
# site sends people to the real build page and says exactly what they will find
# there. `available` drives the button state across the whole site: flip it when
# an approved release URL exists, and every CTA follows.
DOWNLOADS = {
    "android": {
        "available": True,
        "version": "1.0",
        "version_code": 146,
        "url": SITE["apk_workflow"],
        "host": "GitHub Actions",
    },
    "play_store": {"available": False},
    "app_store": {"available": False},
    "desktop": T(
        "The same app runs on a computer with Python 3.9 or newer: python3 webapp.py, "
        "then open http://localhost:8765.",
        "همان برنامه روی رایانه با پایتون ۳٫۹ یا بالاتر اجرا می‌شود: python3 webapp.py، "
        "سپس http://localhost:8765 را باز کنید.",
    ),
}

# ---------------------------------------------------------------- screenshots
# Captured from the running app with website/tools/capture.py (headless Chrome,
# signed in to the app's own demo account) — never recreated or mocked.
SCREENS = [
    {
        "group": "adults",
        "src": "today.png",
        "w": 720,
        "h": 1507,
        "title": T("Today's English", "انگلیسی امروز"),
        "caption": T(
            "One word, one expression and one conversation a day, with the Persian under every line.",
            "روزی یک واژه، یک عبارت و یک گفت‌وگو، با فارسی زیر هر خط.",
        ),
        "alt": T(
            "The Adults home screen showing Today's English with a word, an expression and a conversation for the day.",
            "صفحهٔ اصلی بزرگسالان با کارت «انگلیسی امروز»: یک واژه، یک عبارت و یک گفت‌وگو برای امروز.",
        ),
    },
    {
        "group": "adults",
        "src": "vocabulary.png",
        "w": 720,
        "h": 1507,
        "title": T("Vocabulary A1 → C2", "واژگان A1 تا C2"),
        "caption": T(
            "Ten collections open into 64 domains, and every domain has its own dialogue and question first.",
            "ده مجموعه به ۶۴ حوزه باز می‌شود و هر حوزه اول گفت‌وگو و پرسش خودش را دارد.",
        ),
        "alt": T(
            "The Vocabulary section showing its ten collections, from Everyday Life to Technology & Innovation.",
            "بخش واژگان با ده مجموعه، از زندگی روزمره تا فناوری و نوآوری.",
        ),
    },
    {
        "group": "adults",
        "src": "grammar.png",
        "w": 720,
        "h": 1507,
        "title": T("Grammar, all 48 lessons", "دستور زبان، هر ۴۸ درس"),
        "caption": T(
            "Every lesson runs structure → explanation → six practice questions → a 20-question exam.",
            "هر درس: ساختار → توضیح → شش پرسش تمرینی → آزمون ۲۰ پرسشی.",
        ),
        "alt": T(
            "The Grammar section listing A1 lessons such as Simple Present and Verb to be, each with practice and exam counts.",
            "بخش دستور زبان با درس‌های A1 مانند حال ساده و فعل to be، هر یک با شمار تمرین و آزمون.",
        ),
    },
    {
        "group": "adults",
        "src": "reading.png",
        "w": 720,
        "h": 1507,
        "title": T("Reading strategies", "راهبردهای خواندن"),
        "caption": T(
            "10 strategies, each with three passages and questions — 340 questions in all.",
            "۱۰ راهبرد، هر یک با سه متن و پرسش — در کل ۳۴۰ پرسش.",
        ),
        "alt": T(
            "The Reading section, listing reading strategies and the learner's progress through 30 passages.",
            "بخش خواندن با فهرست راهبردها و پیشرفت زبان‌آموز در ۳۰ متن.",
        ),
    },
    {
        "group": "adults",
        "src": "level.png",
        "w": 720,
        "h": 1507,
        "title": T("Level check", "سنجش سطح"),
        "caption": T(
            "Seven skills measured separately, 65 questions at most, 25–45 minutes, then a printable certificate.",
            "هفت مهارت جداگانه سنجیده می‌شود، حداکثر ۶۵ پرسش، ۲۵ تا ۴۵ دقیقه، سپس گواهی چاپ‌شدنی.",
        ),
        "alt": T(
            "The Level check page describing seven measured skills, up to 65 questions and the adaptive route from A1.",
            "صفحهٔ سنجش سطح: هفت مهارت، حداکثر ۶۵ پرسش و مسیر تطبیقی از A1.",
        ),
    },
    {
        "group": "adults",
        "src": "desktop.png",
        "w": 1000,
        "h": 625,
        "wide": True,
        "title": T("The same app on a computer", "همان برنامه روی رایانه"),
        "caption": T(
            "The desktop build is the same page and the same engine — no account needed, no network used.",
            "نسخهٔ رایانه همان صفحه و همان موتور است — بی‌نیاز از حساب، بی‌استفاده از شبکه.",
        ),
        "alt": T(
            "The Fluentify desktop build at a wide window size.",
            "نسخهٔ رایانهٔ Fluentify در پنجره‌ای عریض.",
        ),
    },
    {
        "group": "kids",
        "src": "kids-today.png",
        "w": 720,
        "h": 1507,
        "title": T("Fluentify Kids home", "خانهٔ Fluentify Kids"),
        "caption": T(
            "A warm palette, a star for the day, a word to flip and a small challenge from the fox.",
            "رنگ‌های گرم، ستارهٔ روز، واژهٔ برگردان و یک چالش کوچک از روباه.",
        ),
        "alt": T(
            "The Kids home screen: greeting, star progress, a word to flip and a fox challenge.",
            "صفحهٔ خانهٔ کودکان: خوش‌آمد، پیشرفت ستاره‌ای، واژهٔ برگردان و چالش روباه.",
        ),
    },
    {
        "group": "kids",
        "src": "kids-words.png",
        "w": 720,
        "h": 1507,
        "title": T("Words for children", "واژه‌های کودکان"),
        "caption": T(
            "Nine themes of six words each — school, family, animals, food, games and more.",
            "نه موضوع با شش واژه در هر یک — مدرسه، خانواده، حیوانات، خوراکی، بازی و بیشتر.",
        ),
        "alt": T(
            "The Kids words screen listing themes such as At school, My family and Animals.",
            "صفحهٔ واژه‌های کودکان با موضوع‌هایی مانند مدرسه، خانوادهٔ من و حیوانات.",
        ),
    },
    {
        "group": "kids",
        "src": "kids-stories.png",
        "w": 720,
        "h": 1507,
        "title": T("Story books", "کتاب‌های داستان"),
        "caption": T(
            "Short illustrated stories, bilingual line by line, each with four questions.",
            "داستان‌های کوتاه تصویری، خط‌به‌خط دوزبانه، هر یک با چهار پرسش.",
        ),
        "alt": T(
            "The Kids story shelf with illustrated story books and their question counts.",
            "قفسهٔ داستان‌های کودکان با کتاب‌های تصویری و شمار پرسش‌ها.",
        ),
    },
    {
        "group": "kids",
        "src": "kids-desktop.png",
        "w": 1000,
        "h": 625,
        "wide": True,
        "title": T("Kids on a larger screen", "کودکان روی صفحهٔ بزرگ‌تر"),
        "caption": T(
            "The same Kids experience, laid out for a wider window.",
            "همان تجربهٔ کودکان، چیده‌شده برای پنجرهٔ عریض‌تر.",
        ),
        "alt": T(
            "The Fluentify Kids interface at a wide window size.",
            "رابط کودکان Fluentify در پنجره‌ای عریض.",
        ),
    },
]

# -------------------------------------------------------------- product facts
# Counts quoted across the site. Each one is in the repository today.
FACTS = [
    {"value": "7", "label": T("CEFR levels", "سطح CEFR"), "note": T("Pre-A1 to C2", "از Pre-A1 تا C2")},
    {"value": "216", "label": T("path lessons", "درس مسیر"), "note": T("749 exercises", "۷۴۹ تمرین")},
    {"value": "70,392", "label": T("dictionary entries", "مدخل واژه‌نامه"), "note": T("offline", "آفلاین")},
    {"value": "48", "label": T("grammar lessons", "درس دستور زبان"), "note": T("A1 to C2", "A1 تا C2")},
    {"value": "50", "label": T("graded stories", "داستان سطح‌بندی‌شده"), "note": T("5 question types each", "۵ نوع پرسش برای هر یک")},
]

FAQ = [
    {
        "q": T("What exactly is Fluentify?", "Fluentify دقیقاً چیست؟"),
        "a": T(
            "Fluentify is a bilingual English tutor for Persian speakers. It is a full application — "
            "a CEFR learning path, vocabulary, grammar, reading, listening, stories, practice drills "
            "and a level check — that runs on Android and on a computer, offline. This website is a "
            "separate product: it introduces the app, explains what is finished, and holds accounts.",
            "Fluentify یک آموزگار انگلیسی دوزبانه برای فارسی‌زبانان است: برنامه‌ای کامل با مسیر یادگیری "
            "CEFR، واژگان، دستور زبان، خواندن، شنیدن، داستان، تمرین و سنجش سطح که روی اندروید و رایانه و "
            "بدون اینترنت کار می‌کند. این وب‌سایت محصولی جداست: برنامه را معرفی می‌کند، می‌گوید چه چیزی "
            "آماده است و حساب‌ها را نگه می‌دارد.",
        ),
    },
    {
        "q": T("Does it work without an internet connection?", "بدون اینترنت کار می‌کند؟"),
        "a": T(
            "Yes. Lessons, the dictionary, the phrase sets and the chat knowledge are bundled with the app. "
            "There is no API key, no server call in the learning path and no tracking. Speech uses the "
            "device's own voice engine.",
            "بله. درس‌ها، واژه‌نامه، جمله‌ها و دانش گفت‌وگو همراه برنامه هستند. هیچ کلید API، هیچ درخواست به "
            "سرور در مسیر یادگیری و هیچ ردیابی وجود ندارد. گفتار با موتور صدای خود دستگاه اجرا می‌شود.",
        ),
    },
    {
        "q": T("How much does it cost?", "چقدر هزینه دارد؟"),
        "a": T(
            "Nothing today. Fluentify has no paid tier and no billing, and no price has been approved for "
            "one. The website can show and manage a subscription only once the owner has chosen a payment "
            "provider and approved prices; until then the Pricing page says so plainly.",
            "امروز هیچ. Fluentify طرح پولی و صورت‌حساب ندارد و هیچ قیمتی برای آن تصویب نشده است. وب‌سایت "
            "تنها وقتی می‌تواند اشتراک را نشان دهد و مدیریت کند که مالک برنامه درگاه پرداخت را انتخاب و "
            "قیمت‌ها را تصویب کند؛ تا آن زمان صفحهٔ قیمت‌ها همین را روشن می‌گوید.",
        ),
    },
    {
        "q": T("Do I need a website account to use the app?", "برای استفاده از برنامه به حساب وب‌سایت نیاز دارم؟"),
        "a": T(
            "No. The app keeps its own account on the device, and it works with no website account at all. "
            "A website account is for the website's own features — the account area and, later, "
            "subscription management.",
            "نه. برنامه حساب خودش را روی دستگاه نگه می‌دارد و بی‌نیاز از حساب وب‌سایت کار می‌کند. حساب "
            "وب‌سایت برای امکانات خود وب‌سایت است — بخش حساب و بعدها مدیریت اشتراک.",
        ),
    },
    {
        "q": T("How is the children's experience chosen?", "تجربهٔ کودکان چگونه انتخاب می‌شود؟"),
        "a": T(
            "By age, asked once at sign-up inside the app: under 15 opens Fluentify Kids, 15 and over opens "
            "the adult app on the same account. The website follows the same rule for its own accounts and "
            "asks a guardian to confirm any account created for a child.",
            "بر پایهٔ سن، که یک‌بار در ثبت‌نام برنامه پرسیده می‌شود: زیر ۱۵ سال Fluentify Kids و ۱۵ سال "
            "به بالا برنامهٔ بزرگسالان را با همان حساب باز می‌کند. وب‌سایت نیز همین قاعده را برای حساب‌های "
            "خودش دارد و برای هر حساب کودک، تأیید سرپرست را می‌خواهد.",
        ),
    },
    {
        "q": T("Where is my data kept?", "داده‌های من کجا نگه داشته می‌شود؟"),
        "a": T(
            "In the app: in this device's storage, under fluentify.* keys. On the website: in this browser's "
            "local storage, and nowhere else — this site has no server database and sends no analytics. "
            "Clearing site data deletes your website account.",
            "در برنامه: در حافظهٔ همین دستگاه، زیر کلیدهای fluentify.*. در وب‌سایت: در حافظهٔ محلی همین "
            "مرورگر و جای دیگری نه — این سایت پایگاه دادهٔ سروری ندارد و هیچ تحلیلی نمی‌فرستد. پاک کردن "
            "داده‌های سایت، حساب وب‌سایت را حذف می‌کند.",
        ),
    },
    {
        "q": T("Is there a Google Play version?", "نسخهٔ گوگل‌پلی وجود دارد؟"),
        "a": T(
            "Not yet. The Android build is produced by the project's GitHub Actions workflow as an APK you "
            "sideload. There is no store listing to link to, so this site does not pretend there is one.",
            "هنوز نه. نسخهٔ اندروید توسط گردش‌کار GitHub Actions پروژه به‌صورت APK ساخته می‌شود که خودتان "
            "نصب می‌کنید. هیچ صفحه‌ای در فروشگاه وجود ندارد که به آن پیوند بدهیم، پس این سایت وانمود نمی‌کند "
            "که وجود دارد.",
        ),
    },
    {
        "q": T("Which languages does the website support?", "وب‌سایت از چه زبان‌هایی پشتیبانی می‌کند؟"),
        "a": T(
            "English and Persian. The Persian pages are a full right-to-left layout, not translated text in a "
            "left-to-right frame, and the language switch keeps you on the same page.",
            "انگلیسی و فارسی. صفحه‌های فارسی چیدمان کاملِ راست‌به‌چپ دارند، نه متن ترجمه‌شده در قابی چپ‌به‌راست، "
            "و تغییر زبان شما را در همان صفحه نگه می‌دارد.",
        ),
    },
]
