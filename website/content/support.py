"""Contact details and the help centre's knowledge base.

Everything a support page says lives here once. The FAQ renderer, the search
index and the structured data all read these entries, so an answer cannot be
updated in one place and left stale in another.

Each entry carries the metadata the help centre needs: a stable id (used as the
URL fragment), a category, search tags, a review date, a status and related
entries. `status` is "published" or "draft"; only published entries are rendered
or indexed, which is the editorial gate for this section.
"""

from __future__ import annotations

from .site import T

REVIEWED = "2026-11-28"

# --------------------------------------------------------------------- contact
# The project has no support mailbox and no ticketing system. Rather than print
# an address nobody reads, the contact page is explicit about that and routes
# messages to the one channel that is real: the public issue tracker.
#
# Two configuration points, both intentionally empty:
#   CONTACT_EMAIL    - a verified support address, once one exists.
#   CONTACT_ENDPOINT - a form backend (any service that accepts a JSON POST),
#                      once one exists. When set, support.js submits the form
#                      for real and only then shows a success state.
CONTACT_EMAIL = ""
CONTACT_ENDPOINT = ""

CONTACT = {
    "channels": [
        {
            "icon": "warning",
            "tone": "steel",
            "title": T("Bug reports and corrections", "گزارش خطا و اصلاح"),
            "body": T(
                "The public issue tracker is the fastest route. Include the build number, the platform and "
                "what you expected to happen — that is enough for most reports to be reproduced.",
                "بخش ISSUE عمومی سریع‌ترین راه است. شمارهٔ ساخت، پلتفرم و آنچه انتظار داشتید اتفاق بیفتد را "
                "بنویسید — همین برای بازتولید بیشتر گزارش‌ها کافی است.",
            ),
        },
        {
            "icon": "user",
            "tone": "",
            "title": T("Account help", "کمک دربارهٔ حساب"),
            "body": T(
                "Account questions are usually answered by the help centre: password changes, recovery and "
                "what this browser actually stores. Start there before opening a report.",
                "پرسش‌های حساب معمولاً در مرکز راهنما پاسخ داده می‌شوند: تغییر گذرواژه، بازیابی و آنچه این "
                "مرورگر واقعاً نگه می‌دارد. پیش از ثبت گزارش از همان‌جا شروع کنید.",
            ),
        },
        {
            "icon": "shield",
            "tone": "mint",
            "title": T("Privacy and data requests", "درخواست‌های حریم خصوصی و داده"),
            "body": T(
                "This site stores account records in your own browser, so you can inspect and delete them "
                "yourself from the account page. Nothing is held on a server to request a copy of.",
                "این سایت سوابق حساب را در مرورگر خودتان نگه می‌دارد، پس خودتان می‌توانید از صفحهٔ حساب آن‌ها "
                "را ببینید و پاک کنید. چیزی روی سرور نگه داشته نمی‌شود که نسخه‌ای از آن بخواهید.",
            ),
        },
    ],
    "categories": [
        ("general", T("General inquiry", "پرسش عمومی")),
        ("support", T("Technical support", "پشتیبانی فنی")),
        ("billing", T("Subscription and billing", "اشتراک و صورت‌حساب")),
        ("account", T("Account problem", "مشکل حساب")),
        ("partnership", T("Partnership", "همکاری")),
        ("business", T("Business inquiry", "پرسش تجاری")),
        ("feedback", T("Feedback and suggestions", "بازخورد و پیشنهاد")),
        ("other", T("Something else", "موضوعی دیگر")),
    ],
    "note": T(
        "This page cannot send mail by itself: the project has no mail service and no support mailbox yet. "
        "The form checks your message, then gives you two honest ways to deliver it — copy it, or open a "
        "prefilled public issue. Nothing is transmitted until you do one of those two things.",
        "این صفحه خودش نمی‌تواند ایمیل بفرستد: پروژه هنوز سرویس ایمیل و صندوق پشتیبانی ندارد. فرم پیام شما "
        "را بررسی می‌کند و سپس دو راه صادقانه برای رساندن آن می‌دهد — رونوشت بگیرید، یا یک ISSUE عمومی "
        "از پیش پرشده باز کنید. تا یکی از این دو را انجام ندهید، چیزی فرستاده نمی‌شود.",
    ),
    "privacy": T(
        "Write only what is needed to answer you. Do not paste passwords, card numbers or identity documents "
        "into a public issue — issues are visible to everyone.",
        "فقط چیزی را بنویسید که برای پاسخ دادن لازم است. گذرواژه، شمارهٔ کارت یا مدارک هویتی را در ISSUE "
        "عمومی نگذارید — ISSUE‌ها برای همه قابل دیدن‌اند.",
    ),
    "delivery": T(
        "Best effort, by the project's maintainer. There is no support SLA and no guaranteed response time, "
        "and this page will not pretend otherwise.",
        "به‌صورت بهترین تلاش، توسط نگه‌دارندهٔ پروژه. هیچ SLA پشتیبانی و هیچ زمان پاسخ تضمین‌شده‌ای نیست و "
        "این صفحه وانمود نمی‌کند که هست.",
    ),
}

# ------------------------------------------------------------------------ FAQ
FAQ_CATEGORIES = [
    {"id": "about", "title": T("About Fluentify", "دربارهٔ Fluentify")},
    {"id": "start", "title": T("Getting started", "شروع کار")},
    {"id": "experiences", "title": T("Kids and Adults", "کودکان و بزرگسالان")},
    {"id": "app", "title": T("The application", "برنامه")},
    {"id": "learning", "title": T("Learning and progress", "یادگیری و پیشرفت")},
    {"id": "accounts", "title": T("Accounts and security", "حساب و امنیت")},
    {"id": "billing", "title": T("Subscriptions and payments", "اشتراک و پرداخت")},
]

FAQ_ENTRIES = [
    # ---------------------------------------------------------------- about
    {
        "id": "what-is-fluentify",
        "category": "about",
        "q": T("What is Fluentify?", "Fluentify چیست؟"),
        "a": T(
            "A bilingual English tutor for Persian speakers: a CEFR learning path, vocabulary, grammar, "
            "reading, listening, graded stories, practice drills and a level check, running on Android and on "
            "a computer. The learning works offline because the content ships with the app.",
            "آموزگار انگلیسی دوزبانه برای فارسی‌زبانان: مسیر یادگیری CEFR، واژگان، دستور زبان، خواندن، شنیدن، "
            "داستان‌های سطح‌بندی‌شده، تمرین و سنجش سطح، روی اندروید و رایانه. یادگیری آفلاین کار می‌کند چون "
            "محتوا همراه برنامه می‌آید.",
        ),
        "tags": [T("what", "چیست"), T("product", "محصول")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["website-vs-app", "who-is-it-for", "free"],
    },
    {
        "id": "website-vs-app",
        "category": "about",
        "q": T("Is this website the same product as the app?", "این وب‌سایت همان محصول برنامه است؟"),
        "a": T(
            "No. The app teaches. This website presents the product, publishes the roadmap, explains plans and "
            "holds website accounts. They share a name and a palette; they do not share an account, and no "
            "lesson exists on this site.",
            "نه. برنامه درس می‌دهد. این وب‌سایت محصول را معرفی می‌کند، نقشهٔ راه را منتشر می‌کند، طرح‌ها را "
            "توضیح می‌دهد و حساب‌های وب‌سایت را نگه می‌دارد. نام و رنگ را شریک‌اند؛ حساب را نه، و هیچ درسی "
            "در این سایت نیست.",
        ),
        "tags": [T("website", "وب‌سایت"), T("application", "برنامه"), T("difference", "تفاوت")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["what-is-fluentify", "website-account", "no-account"],
    },
    {
        "id": "who-is-it-for",
        "category": "about",
        "q": T("Who is Fluentify for?", "Fluentify برای چه کسی است؟"),
        "a": T(
            "Adults who study alone and want an order to follow, learners preparing for work, travel or study, "
            "parents who want a first English experience for a child, and anyone on a phone with limited data "
            "who cannot rely on a network-dependent app.",
            "بزرگسالانی که تنها درس می‌خوانند و ترتیبی برای پیش رفتن می‌خواهند، زبان‌آموزانی که برای کار، سفر یا "
            "تحصیل آماده می‌شوند، والدینی که نخستین تجربهٔ انگلیسی کودک را می‌خواهند، و هر کسی با تلفن و "
            "اینترنت محدود که نمی‌تواند به برنامهٔ وابسته به شبکه تکیه کند.",
        ),
        "tags": [T("audience", "مخاطب"), T("who", "چه کسی")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["kids-difference", "offline"],
    },
    {
        "id": "free",
        "category": "about",
        "q": T("Does Fluentify cost anything?", "Fluentify هزینه‌ای دارد؟"),
        "a": T(
            "No. The app is free, has no billing and no ads, and no price has been approved for a paid tier. "
            "The Pricing page shows a paid column only to document what would have to be decided before one "
            "could exist; nothing there is for sale.",
            "نه. برنامه رایگان است، صورت‌حساب و تبلیغ ندارد و هیچ قیمتی برای طرح پولی تصویب نشده. صفحهٔ "
            "قیمت‌ها ستون پولی را فقط برای نشان دادن چیزهایی دارد که پیش از وجود چنین طرحی باید تصمیم‌گیری "
            "شود؛ هیچ‌چیز آنجا فروشی نیست.",
        ),
        "tags": [T("price", "قیمت"), T("free", "رایگان")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["plans", "renewals"],
    },
    # ---------------------------------------------------------------- start
    {
        "id": "download",
        "category": "start",
        "q": T("How do I download Fluentify?", "چگونه Fluentify را دریافت کنم؟"),
        "a": T(
            "The Android build is an APK produced by the project's GitHub Actions workflow; the download page "
            "links to the workflow and explains the steps. On a computer, clone the repository and run "
            "python3 webapp.py. There is no store listing yet, and this site does not pretend there is one.",
            "نسخهٔ اندروید یک APK است که گردش‌کار GitHub Actions پروژه می‌سازد؛ صفحهٔ دریافت به همان گردش‌کار "
            "پیوند می‌دهد و مراحل را توضیح می‌دهد. روی رایانه، مخزن را کلون کنید و python3 webapp.py را اجرا "
            "کنید. هنوز صفحه‌ای در فروشگاه نیست و این سایت وانمود نمی‌کند که هست.",
        ),
        "tags": [T("download", "دانلود"), T("install", "نصب"), T("apk", "APK")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["platforms", "updates", "app-signup"],
    },
    {
        "id": "app-signup",
        "category": "start",
        "q": T("How do I create an account in the app?", "چگونه در برنامه حساب بسازم؟"),
        "a": T(
            "On first launch the app asks for your name, email, a username, a password and your age. The "
            "account is stored on the device, and the age is what selects Fluentify Kids or the adult app — it "
            "is asked once.",
            "در نخستین اجرا برنامه نام، ایمیل، نام کاربری، گذرواژه و سن شما را می‌پرسد. حساب روی دستگاه "
            "نگه داشته می‌شود و سن است که Fluentify Kids یا برنامهٔ بزرگسالان را انتخاب می‌کند — یک‌بار "
            "پرسیده می‌شود.",
        ),
        "tags": [T("sign up", "ثبت‌نام"), T("age", "سن")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["age-choice", "website-account"],
    },
    {
        "id": "website-account",
        "category": "start",
        "q": T("How do I create a website account?", "چگونه حساب وب‌سایت بسازم؟"),
        "a": T(
            "Use the sign-up page. The account lives in this browser's local storage, not on a server, and it "
            "is free. A website account does not unlock anything in the app and does not replace the app's own "
            "account.",
            "از صفحهٔ ثبت‌نام استفاده کنید. حساب در حافظهٔ محلی همین مرورگر زندگی می‌کند، نه روی سرور، و "
            "رایگان است. حساب وب‌سایت چیزی در برنامه باز نمی‌کند و جای حساب خود برنامه را نمی‌گیرد.",
        ),
        "tags": [T("sign up", "ثبت‌نام"), T("account", "حساب")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["website-signin", "no-account", "protect-data"],
    },
    {
        "id": "website-signin",
        "category": "start",
        "q": T("How do I sign in to the website?", "چگونه به وب‌سایت وارد شوم؟"),
        "a": T(
            "Enter your username or your email address and your password. A session lasts seven days and slides "
            "while you use the site. After five failed attempts sign-in pauses for five minutes; the message "
            "never says whether the username or the password was wrong.",
            "نام کاربری یا نشانی ایمیل و گذرواژه را وارد کنید. نشست هفت روز طول می‌کشد و با استفاده از سایت "
            "تمدید می‌شود. پس از پنج تلاش ناموفق، ورود پنج دقیقه متوقف می‌شود؛ پیام هرگز نمی‌گوید نام کاربری "
            "غلط بود یا گذرواژه.",
        ),
        "tags": [T("sign in", "ورود"), T("session", "نشست"), T("throttle", "محدودیت")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["recover", "change-password"],
    },
    {
        "id": "no-account",
        "category": "start",
        "q": T("Do I need a website account to use the app?", "برای استفاده از برنامه به حساب وب‌سایت نیاز دارم؟"),
        "a": T(
            "No. The app keeps its own account on the device and runs with no website account at all. The "
            "website account is for the website's own account area.",
            "نه. برنامه حساب خودش را روی دستگاه نگه می‌دارد و بی‌نیاز از حساب وب‌سایت کار می‌کند. حساب "
            "وب‌سایت برای بخش حساب خود وب‌سایت است.",
        ),
        "tags": [T("account", "حساب"), T("optional", "اختیاری")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["website-account", "website-vs-app"],
    },
    # ----------------------------------------------------------- experiences
    {
        "id": "age-choice",
        "category": "experiences",
        "q": T("How is the Kids or Adults experience chosen?", "تجربهٔ کودکان یا بزرگسالان چگونه انتخاب می‌شود؟"),
        "a": T(
            "By the age given at sign-up: under 15 opens Fluentify Kids, 15 and over opens the adult app. The "
            "same rule applies to website accounts, where a guardian's confirmation is required for a child.",
            "بر پایهٔ سنی که در ثبت‌نام گفته می‌شود: زیر ۱۵ سال Fluentify Kids و ۱۵ سال و بالاتر برنامهٔ "
            "بزرگسالان را باز می‌کند. همین قاعده برای حساب‌های وب‌سایت هم هست، جایی که برای کودک تأیید سرپرست "
            "لازم است.",
        ),
        "tags": [T("age", "سن"), T("kids", "کودکان"), T("adults", "بزرگسالان")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["kids-difference", "change-experience"],
    },
    {
        "id": "kids-difference",
        "category": "experiences",
        "q": T("What is different in Fluentify Kids?", "در Fluentify Kids چه چیزی متفاوت است؟"),
        "a": T(
            "Its own light palette, larger cards, six word themes, six short grammar lessons, three stories, "
            "three reading passages, four listening clips and four phrase sets. Answers come from a beginner's "
            "own word bank, and requests about money, exams, paperwork or a child's address are declined. The "
            "CEFR standard is unchanged, so an advanced child stays advanced.",
            "پوستهٔ روشن خودش، کارت‌های بزرگ‌تر، شش موضوع واژه، شش درس کوتاه دستور زبان، سه داستان، سه متن "
            "خواندن، چهار قطعهٔ شنیداری و چهار مجموعه جمله. پاسخ‌ها از بانک واژهٔ ویژهٔ مبتدی می‌آید و "
            "درخواست‌های مربوط به پول، امتحان، کار اداری یا نشانی کودک رد می‌شود. استاندارد CEFR تغییر "
            "نمی‌کند، پس کودک پیشرفته پیشرفته می‌ماند.",
        ),
        "tags": [T("kids", "کودکان"), T("content", "محتوا"), T("palette", "رنگ")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["age-choice", "same-account"],
    },
    {
        "id": "change-experience",
        "category": "experiences",
        "q": T("Can I switch between Kids and Adults?", "می‌توانم بین کودکان و بزرگسالان جابه‌جا شوم؟"),
        "a": T(
            "There is no self-serve switch: the age is asked once and the experience follows it. If the age was "
            "entered incorrectly, open an issue with the build number rather than creating a second account.",
            "هیچ کلید خودکاری برای جابه‌جایی نیست: سن یک‌بار پرسیده می‌شود و تجربه از آن پیروی می‌کند. اگر سن "
            "اشتباه وارد شده، به‌جای ساختن حساب دوم، با شمارهٔ ساخت یک ISSUE باز کنید.",
        ),
        "tags": [T("switch", "تغییر"), T("age", "سن")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["age-choice", "recover"],
    },
    {
        "id": "same-account",
        "category": "experiences",
        "q": T("Do Kids and Adults use the same account?", "کودکان و بزرگسالان از یک حساب استفاده می‌کنند؟"),
        "a": T(
            "Yes — one account on the device holds both experiences' progress, and the age chooses which one "
            "opens. Kids is a separate interface and content set, not a second login.",
            "بله — یک حساب روی دستگاه پیشرفت هر دو تجربه را نگه می‌دارد و سن تعیین می‌کند کدام باز شود. "
            "کودکان رابط و محتوای جداست، نه ورود دوم.",
        ),
        "tags": [T("account", "حساب"), T("kids", "کودکان")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["kids-difference", "progress-storage"],
    },
    # ---------------------------------------------------------------- app
    {
        "id": "platforms",
        "category": "app",
        "q": T("Which platforms are supported?", "کدام پلتفرم‌ها پشتیبانی می‌شوند؟"),
        "a": T(
            "Android 7 and above with the APK, and a desktop build that runs on Python 3.9 or newer. There is "
            "no iOS app and no Google Play listing; both are stated on the download page rather than promised.",
            "اندروید ۷ و بالاتر با APK، و نسخهٔ رایانه که با پایتون ۳٫۹ یا بالاتر اجرا می‌شود. نسخهٔ iOS و "
            "صفحهٔ گوگل‌پلی وجود ندارد؛ هر دو در صفحهٔ دریافت گفته شده‌اند، نه وعده داده شده.",
        ),
        "tags": [T("android", "اندروید"), T("desktop", "رایانه"), T("python", "پایتون")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["download", "offline"],
    },
    {
        "id": "offline",
        "category": "app",
        "q": T("Does Fluentify work offline?", "Fluentify آفلاین کار می‌کند؟"),
        "a": T(
            "Yes. The course, the 70,392-entry dictionary, the phrase sets and the chat knowledge are bundled "
            "with the app, and speech uses the device's own engine. There is no API key and no network request "
            "in the learning path.",
            "بله. دوره، واژه‌نامهٔ ۷۰٬۳۹۲ مدخلی، جمله‌ها و دانش گفت‌وگو همراه برنامه‌اند و گفتار با موتور خود "
            "دستگاه اجرا می‌شود. هیچ کلید API و هیچ درخواست شبکه‌ای در مسیر یادگیری نیست.",
        ),
        "tags": [T("offline", "آفلاین"), T("internet", "اینترنت")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["platforms", "progress-storage"],
    },
    {
        "id": "updates",
        "category": "app",
        "q": T("How are app updates delivered?", "به‌روزرسانی برنامه چگونه می‌رسد؟"),
        "a": T(
            "The APK is rebuilt by CI on every change and installed over the previous one, keeping the data on "
            "the device. The desktop build updates with a git pull. There is no silent auto-update channel, so "
            "a version only changes when you install one.",
            "APK با هر تغییر توسط CI دوباره ساخته می‌شود و روی نسخهٔ قبلی نصب می‌شود، با نگه داشتن داده‌های "
            "دستگاه. نسخهٔ رایانه با git pull به‌روز می‌شود. هیچ کانال به‌روزرسانی خودکار بی‌صدایی نیست، پس "
            "نسخه تنها وقتی عوض می‌شود که خودتان نصب کنید.",
        ),
        "tags": [T("update", "به‌روزرسانی"), T("version", "نسخه")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["download", "crash"],
    },
    {
        "id": "crash",
        "category": "app",
        "q": T("What should I do if the app crashes?", "اگر برنامه از کار بیفتد چه کنم؟"),
        "a": T(
            "Open an issue with the build number, the Android version and what you were doing. Progress is "
            "stored on the device, so a restart normally loses nothing; clearing app data would.",
            "با شمارهٔ ساخت، نسخهٔ اندروید و کاری که می‌کردید یک ISSUE باز کنید. پیشرفت روی دستگاه ذخیره "
            "می‌شود، پس راه‌اندازی دوباره معمولاً چیزی از دست نمی‌دهد؛ پاک کردن داده‌های برنامه این کار را "
            "می‌کند.",
        ),
        "tags": [T("crash", "خطا"), T("bug", "باگ")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["updates", "progress-storage"],
    },
    # ------------------------------------------------------------ learning
    {
        "id": "path",
        "category": "learning",
        "q": T("How does the learning path progress?", "مسیر یادگیری چگونه پیش می‌رود؟"),
        "a": T(
            "Seven CEFR levels from Pre-A1 to C2, 216 lessons and 749 exercises, each level closed by a final "
            "paper. A level opens where the level check places you, and the path is ordered rather than "
            "recommended.",
            "هفت سطح CEFR از Pre-A1 تا C2، ۲۱۶ درس و ۷۴۹ تمرین، هر سطح با یک آزمون پایانی. سطح از همان‌جا "
            "باز می‌شود که سنجش سطح شما را می‌گذارد، و مسیر مرتب است، نه پیشنهادی.",
        ),
        "tags": [T("path", "مسیر"), T("cefr", "CEFR"), T("lessons", "درس")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["level-check", "vocabulary-progress"],
    },
    {
        "id": "level-check",
        "category": "learning",
        "q": T("How does the level check work?", "سنجش سطح چگونه کار می‌کند؟"),
        "a": T(
            "It measures seven skills separately with up to 65 questions adapted from A1, takes 25 to 45 "
            "minutes, and produces a printable certificate. It never claims a band the answers do not "
            "support: each skill is read against its own whole-bank total.",
            "هفت مهارت را جداگانه با حداکثر ۶۵ پرسش تطبیقی از A1 می‌سنجد، ۲۵ تا ۴۵ دقیقه طول می‌کشد و گواهی "
            "چاپ‌شدنی می‌دهد. هرگز سطحی را که پاسخ‌ها پشتیبانی نمی‌کنند ادعا نمی‌کند: هر مهارت در برابر کل "
            "بانک خودش خوانده می‌شود.",
        ),
        "tags": [T("level", "سطح"), T("test", "آزمون"), T("certificate", "گواهی")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["path", "progress-storage"],
    },
    {
        "id": "vocabulary-progress",
        "category": "learning",
        "q": T("How is vocabulary progress tracked?", "پیشرفت واژگان چگونه ثبت می‌شود؟"),
        "a": T(
            "Every word you meet gets a review interval and comes back when it is due; an error log keeps the "
            "class and explanation of each miss so the panel can rank what repeats. The loops are discover, "
            "review, practice and progress, over 2,314 curated words.",
            "هر واژه‌ای که می‌بینید فاصلهٔ مرور می‌گیرد و سر رسید بازمی‌گردد؛ دفتر خطاها دسته و توضیح هر خطا "
            "را نگه می‌دارد تا پنل تکرارها را رتبه بدهد. چرخه‌ها کشف، مرور، تمرین و پیشرفت‌اند، روی ۲٬۳۱۴ "
            "واژهٔ گزیده.",
        ),
        "tags": [T("vocabulary", "واژگان"), T("review", "مرور")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["path", "progress-storage"],
    },
    {
        "id": "progress-storage",
        "category": "learning",
        "q": T("Can I reach my progress from another device?", "می‌توانم از دستگاه دیگری به پیشرفتم برسم؟"),
        "a": T(
            "Not today. Progress is stored on the device that produced it, with no cloud sync and no account "
            "server, which is also why the app works offline. Moving to a new phone does not carry progress "
            "across.",
            "امروز نه. پیشرفت روی همان دستگاهی ذخیره می‌شود که تولیدش کرده، بی‌همگام‌سازی ابری و بی‌سرور "
            "حساب — که دلیل کارکرد آفلاین برنامه هم هست. رفتن به گوشی تازه پیشرفت را منتقل نمی‌کند.",
        ),
        "tags": [T("sync", "همگام‌سازی"), T("device", "دستگاه")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["offline", "protect-data"],
    },
    # ------------------------------------------------------------ accounts
    {
        "id": "change-password",
        "category": "accounts",
        "q": T("How do I change my password?", "گذرواژه‌ام را چگونه عوض کنم؟"),
        "a": T(
            "On the website, sign in and open the account page: the change-password form asks for the current "
            "password, then re-hashes the new one with a fresh salt. The app's account lives on the device and "
            "is managed inside the app; this website cannot change it.",
            "در وب‌سایت وارد شوید و صفحهٔ حساب را باز کنید: فرم تغییر گذرواژه ابتدا گذرواژهٔ کنونی را می‌خواهد "
            "و سپس گذرواژهٔ تازه را با نمک تازه دوباره هش می‌کند. حساب برنامه روی دستگاه است و در خود برنامه "
            "مدیریت می‌شود؛ این وب‌سایت نمی‌تواند آن را عوض کند.",
        ),
        "tags": [T("password", "گذرواژه"), T("security", "امنیت")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["recover", "protect-data"],
    },
    {
        "id": "email-verification",
        "category": "accounts",
        "q": T("Why has no verification email arrived?", "چرا ایمیل تأیید نیامده است؟"),
        "a": T(
            "Because none is sent. The project has no transactional mail service, so the account page marks "
            "the address as unverified and the site does not offer a resend button that could not work. The "
            "account functions without verification.",
            "چون هیچ ایمیلی فرستاده نمی‌شود. پروژه سرویس ایمیل تراکنشی ندارد، پس صفحهٔ حساب نشانی را "
            "تأییدنشده نشان می‌دهد و سایت دکمهٔ «ارسال دوباره» که کار نمی‌کند نمی‌گذارد. حساب بدون تأیید کار "
            "می‌کند.",
        ),
        "tags": [T("email", "ایمیل"), T("verification", "تأیید")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["recover", "protect-data"],
    },
    {
        "id": "recover",
        "category": "accounts",
        "q": T("How do I recover my account?", "حسابم را چگونه بازیابی کنم؟"),
        "a": T(
            "On the recovery page, enter the username and the email address on the account, in the same browser "
            "that holds it. A matching pair opens a 15-minute reset window. Without that pair there is nothing "
            "to recover from, because the account exists only in this browser.",
            "در صفحهٔ بازیابی، نام کاربری و نشانی ایمیل حساب را در همان مرورگری که حساب را دارد وارد کنید. جفت "
            "درست پنجرهٔ بازیابی ۱۵ دقیقه‌ای باز می‌کند. بی‌آن جفت چیزی برای بازیابی نیست، چون حساب فقط در "
            "همین مرورگر وجود دارد.",
        ),
        "tags": [T("recover", "بازیابی"), T("forgot", "فراموشی")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["change-password", "protect-data"],
    },
    {
        "id": "protect-data",
        "category": "accounts",
        "q": T("How is my account information protected?", "اطلاعات حسابم چگونه محافظت می‌شود؟"),
        "a": T(
            "The password is stored as a PBKDF2-SHA256 hash with 150,000 iterations and a random salt, in this "
            "browser's local storage. No password, hash or email leaves the device: the site has no server "
            "database and sends no analytics. Local storage is not a security boundary against someone who "
            "controls the browser.",
            "گذرواژه به‌صورت هش PBKDF2-SHA256 با ۱۵۰٬۰۰۰ تکرار و نمک تصادفی در حافظهٔ محلی همین مرورگر "
            "ذخیره می‌شود. هیچ گذرواژه، هش یا ایمیلی از دستگاه خارج نمی‌شود: سایت پایگاه دادهٔ سروری ندارد و "
            "تحلیلی نمی‌فرستد. حافظهٔ محلی در برابر کسی که کنترل مرورگر را دارد مرز امنیتی نیست.",
        ),
        "tags": [T("security", "امنیت"), T("pbkdf2", "PBKDF2"), T("privacy", "حریم خصوصی")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["progress-storage", "email-verification"],
    },
    # ------------------------------------------------------------- billing
    {
        "id": "plans",
        "category": "billing",
        "q": T("What plans are available?", "چه طرح‌هایی در دسترس است؟"),
        "a": T(
            "One: Fluentify, free, with the whole app on Android and desktop. A website account is also free "
            "while it is in development. No paid plan exists, and the paid column on the Pricing page is a "
            "statement of what is not for sale.",
            "یکی: Fluentify، رایگان، با تمام برنامه روی اندروید و رایانه. حساب وب‌سایت هم تا پایان توسعه "
            "رایگان است. هیچ طرح پولی وجود ندارد و ستون پولی صفحهٔ قیمت‌ها بیان آن است که چه چیزی فروشی "
            "نیست.",
        ),
        "tags": [T("plans", "طرح"), T("pricing", "قیمت")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["free", "included", "renewals"],
    },
    {
        "id": "included",
        "category": "billing",
        "q": T("What is included, and does paying unlock the app?", "چه چیزی شامل است و پرداخت برنامه را باز می‌کند؟"),
        "a": T(
            "Everything the app does is included today at no cost: seven levels, the dictionary, grammar, "
            "reading, listening, stories, practice and the level check. There is no paid version to unlock, "
            "so no payment can add features.",
            "همهٔ کارهایی که برنامه انجام می‌دهد امروز بی‌هزینه شامل است: هفت سطح، واژه‌نامه، دستور زبان، "
            "خواندن، شنیدن، داستان، تمرین و سنجش سطح. نسخهٔ پولی برای باز کردن وجود ندارد، پس هیچ پرداختی "
            "ویژگی اضافه نمی‌کند.",
        ),
        "tags": [T("features", "ویژگی"), T("included", "شامل")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["plans", "free"],
    },
    {
        "id": "renewals",
        "category": "billing",
        "q": T("How do renewals and cancellation work?", "تمدید و لغو چگونه کار می‌کند؟"),
        "a": T(
            "There is nothing to renew or cancel: no subscription, no billing period, no stored payment "
            "method. If a paid plan is ever approved, its renewal and cancellation terms have to be published "
            "with it, before it goes on sale.",
            "چیزی برای تمدید یا لغو نیست: بی‌اشتراک، بی‌دورهٔ صورت‌حساب، بی‌روش پرداخت ذخیره‌شده. اگر روزی "
            "طرح پولی تصویب شود، شرایط تمدید و لغو آن باید همراه خودش و پیش از عرضه منتشر شود.",
        ),
        "tags": [T("renewal", "تمدید"), T("cancel", "لغو")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["plans", "payment-problem"],
    },
    {
        "id": "payment-problem",
        "category": "billing",
        "q": T("A payment failed — what now?", "پرداختی ناموفق بود — حالا چه؟"),
        "a": T(
            "This website cannot take a payment, so a charge cannot have come from it. Check the statement "
            "against the store or service it names, and open an issue if Fluentify is mentioned; nobody here "
            "can see card data, because none is collected.",
            "این وب‌سایت نمی‌تواند پرداخت بگیرد، پس هیچ مبلغی از آن صادر نشده است. صورت‌حساب را با فروشگاه یا "
            "سرویسی که نام برده بررسی کنید و اگر نام Fluentify آمده ISSUE باز کنید؛ هیچ‌کس اینجا اطلاعات کارت "
            "را نمی‌بیند، چون هیچ کارتی گرفته نمی‌شود.",
        ),
        "tags": [T("payment", "پرداخت"), T("refund", "بازگشت پول")],
        "reviewed": REVIEWED,
        "status": "published",
        "related": ["renewals", "plans"],
    },
    # A draft is kept in the file on purpose: it proves the pipeline honours the
    # status field, and it is neither rendered nor indexed.
    {
        "id": "planned-shared-login",
        "category": "accounts",
        "q": T("Will one login work in both the app and the website?", "یک ورود برای برنامه و وب‌سایت کار می‌کند؟"),
        "a": T(
            "Planned, not shipped. A shared identity service is on the roadmap; until it exists the two "
            "accounts are deliberately separate.",
            "برنامه‌ریزی‌شده، نه منتشرشده. سرویس هویت مشترک در نقشهٔ راه است؛ تا وجود نداشته باشد دو حساب "
            "آگاهانه جدا می‌مانند.",
        ),
        "tags": [T("login", "ورود"), T("identity", "هویت")],
        "reviewed": REVIEWED,
        "status": "draft",
        "related": ["website-vs-app"],
    },
]


def published() -> list[dict]:
    return [e for e in FAQ_ENTRIES if e["status"] == "published"]


def category_title(cat_id: str):
    for c in FAQ_CATEGORIES:
        if c["id"] == cat_id:
            return c["title"]
    return T("Help", "راهنما")
