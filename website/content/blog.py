"""The Fluentify journal: product updates, decisions and short guides.

This is product communication, not a second learning library. Nothing here is a
lesson, a word list or an exercise — those belong to the application. A post is
structured data so the index, the article page, the feed metadata and the search
all read the same record.

Body blocks are tuples: ("h2", text), ("p", text), ("ul", [text, ...]),
("quote", text), ("callout", text), ("img", {"src", "alt", "caption"}).
"""

from __future__ import annotations

from .site import T

AUTHOR = T("Fluentify editorial", "تحریریهٔ Fluentify")
PUBLISHED = "2026-11-29"

BLOG_CATEGORIES = [
    {"id": "product", "title": T("Product updates", "به‌روزرسانی محصول")},
    {"id": "news", "title": T("Fluentify news", "خبرهای Fluentify")},
    {"id": "kids", "title": T("Kids experience", "تجربهٔ کودکان")},
    {"id": "adults", "title": T("Adults experience", "تجربهٔ بزرگسالان")},
    {"id": "behind", "title": T("Behind Fluentify", "پشت صحنهٔ Fluentify")},
    {"id": "guides", "title": T("Guides and resources", "راهنما و منابع")},
]

POSTS = [
    {
        "slug": "the-website-account-is-separate-on-purpose",
        "category": "news",
        "title": T(
            "The website account is separate on purpose",
            "حساب وب‌سایت آگاهانه جداست",
        ),
        "summary": T(
            "Why signing up here does not sign you in to the app, what each account actually stores, and "
            "what has to be true before one login can serve both.",
            "چرا ثبت‌نام اینجا شما را به برنامه وارد نمی‌کند، هر حساب واقعاً چه نگه می‌دارد، و پیش از آنکه یک "
            "ورود به هر دو خدمت کند چه چیزی باید درست باشد.",
        ),
        "tags": ["accounts", "identity", "privacy"],
        "published": PUBLISHED,
        "updated": None,
        "status": "published",
        "minutes": 3,
        "body": [
            ("p", T(
                "Fluentify has two accounts today, and the fact that they share a name is the only thing they "
                "share. The app keeps a record on the device. This website keeps a different record, in this "
                "browser, under a different key prefix. Neither can read the other.",
                "Fluentify امروز دو حساب دارد و تنها چیزی که شریک‌اند نام است. برنامه سابقی روی دستگاه نگه "
                "می‌دارد. این وب‌سایت سابق دیگری در همین مرورگر و زیر پیشوند کلید دیگری نگه می‌دارد. هیچ‌کدام "
                "دیگری را نمی‌خواند.",
            )),
            ("h2", T("What each one stores", "هر کدام چه نگه می‌دارد")),
            ("ul", [
                T(
                    "The app: your name, email, username, an age band, and the progress the learning produces — "
                    "on the device, readable only there.",
                    "برنامه: نام، ایمیل، نام کاربری، بازهٔ سنی و پیشرفتی که یادگیری تولید می‌کند — روی دستگاه و "
                    "فقط همان‌جا خواندنی.",
                ),
                T(
                    "The website: the same four identity fields, a PBKDF2 hash of the password, and a session "
                    "timestamp — in this browser's local storage.",
                    "وب‌سایت: همان چهار فیلد هویتی، هش PBKDF2 گذرواژه و زمان نشست — در حافظهٔ محلی همین "
                    "مرورگر.",
                ),
                T(
                    "Neither: a server database, an analytics profile, or a copy of the other side's record.",
                    "هیچ‌کدام: پایگاه دادهٔ سروری، نمایهٔ تحلیلی، یا نسخه‌ای از سابق طرف دیگر.",
                ),
            ]),
            ("h2", T("Why not merge them now", "چرا همین حالا ادغام نمی‌شوند")),
            ("p", T(
                "Merging would need something neither product has: a service that both can trust to say who a "
                "person is. Without it, a \"shared login\" would be one side copying the other's storage keys — "
                "which breaks the moment the app is reinstalled, and quietly turns a device record into an "
                "identity claim it cannot support.",
                "ادغام چیزی را لازم دارد که هیچ‌یک از دو محصول ندارد: سرویسی که هر دو بتوانند برای تشخیص هویت "
                "به آن تکیه کنند. بی‌آن، «ورود مشترک» یعنی یک طرف کلیدهای حافظهٔ طرف دیگر را کپی کند — که با "
                "نصب دوبارهٔ برنامه می‌شکند و بی‌صدا یک سابقهٔ دستگاه را به ادعای هویتی تبدیل می‌کند که از "
                "عهده‌اش برنمی‌آید.",
            )),
            ("quote", T(
                "An account that cannot prove who you are is a preference file with a login screen.",
                "حسابی که نتواند ثابت کند شما کیست، یک فایل تنظیمات با صفحهٔ ورود است.",
            )),
            ("p", T(
                "So the roadmap lists shared identity as planned work, not a shipped feature, and the account "
                "page says which of the two accounts you are looking at. When the service exists, the app's "
                "device records migrate on first sign-in; until then, the honest state is two accounts and a "
                "page that says so.",
                "پس نقشهٔ راه هویت مشترک را کار برنامه‌ریزی‌شده می‌داند، نه ویژگی منتشرشده، و صفحهٔ حساب می‌گوید "
                "کدام‌یک از دو حساب را می‌بینید. وقتی سرویس وجود داشته باشد، سوابق دستگاه در نخستین ورود منتقل "
                "می‌شوند؛ تا آن زمان، وضعیت صادقانه دو حساب است و صفحه‌ای که همین را می‌گوید.",
            )),
        ],
    },
    {
        "slug": "what-the-level-check-will-not-claim",
        "category": "adults",
        "title": T(
            "What the level check will not claim",
            "سنجش سطح چه چیزی را ادعا نمی‌کند",
        ),
        "summary": T(
            "Seven skills measured separately, up to 65 questions, and one rule that shaped the whole "
            "design: never print a band the answers do not support.",
            "هفت مهارت جداگانه، حداکثر ۶۵ پرسش، و یک قاعده که تمام طراحی را شکل داد: هرگز سطحی را که پاسخ‌ها "
            "پشتیبانی نمی‌کنند چاپ نکن.",
        ),
        "tags": ["cefr", "assessment", "design"],
        "published": PUBLISHED,
        "updated": None,
        "status": "published",
        "minutes": 4,
        "body": [
            ("p", T(
                "A level test is easy to make encouraging and hard to make true. The tempting version adapts "
                "until the learner feels good, then prints a band. Fluentify's check does the opposite: it "
                "adapts to find the ceiling, and refuses to report a level it did not actually test.",
                "ساخت آزمون سطح آسان است اگر بخواهید دلگرم‌کننده باشد، و سخت اگر بخواهید درست باشد. نسخهٔ "
                "وسوسه‌انگیز آن‌قدر تطبیق می‌دهد تا زبان‌آموز احساس خوبی پیدا کند، بعد یک سطح چاپ می‌کند. "
                "سنجش Fluentify برعکس عمل می‌کند: تطبیق می‌دهد تا سقف را پیدا کند و از گزارش سطحی که واقعاً "
                "نسنجیده خودداری می‌کند.",
            )),
            ("h2", T("Seven skills, not one average", "هفت مهارت، نه یک میانگین")),
            ("p", T(
                "Reading, listening, grammar, vocabulary and the rest are measured separately, because a "
                "learner can read at B2 and listen at A2, and an average would hide both facts. Each skill is "
                "read against its own whole-bank total, so a small bank cannot inflate a band.",
                "خواندن، شنیدن، دستور زبان، واژگان و بقیه جداگانه سنجیده می‌شوند، چون زبان‌آموز می‌تواند در "
                "خواندن B2 باشد و در شنیدن A2، و میانگین هر دو حقیقت را پنهان می‌کند. هر مهارت در برابر کل "
                "بانک خودش خوانده می‌شود، تا بانک کوچک سطح را باد نکند.",
            )),
            ("h2", T("Skipped bands are not claimed", "سطح‌های نادیده ادعا نمی‌شوند")),
            ("p", T(
                "When the adaptive route jumps a band, the result does not print that band as proven. The "
                "certificate says what was measured and what was inferred, and the difference is visible on "
                "the page rather than buried in a footnote.",
                "وقتی مسیر تطبیقی از یک سطح می‌پرد، نتیجه آن سطح را اثبات‌شده چاپ نمی‌کند. گواهی می‌گوید چه "
                "چیزی سنجیده و چه چیزی استنباط شده، و تفاوت روی صفحه دیده می‌شود، نه در پانویس پنهان.",
            )),
            ("callout", T(
                "Speaking is practice here, not an assessed skill. There is no microphone scoring, and the "
                "certificate does not pretend otherwise.",
                "گفتار اینجا تمرین است، نه مهارت سنجیده. هیچ امتیازدهی میکروفونی وجود ندارد و گواهی طور دیگری "
                "وانمود نمی‌کند.",
            )),
            ("p", T(
                "The cost of this discipline is a test that sometimes reports a lower level than a learner "
                "hoped for. The benefit is a number that means something: if it says B1, the answers supported "
                "B1, and the next lesson opens where the evidence points.",
                "هزینهٔ این نظم آزمونی است که گاهی سطحی پایین‌تر از انتظار زبان‌آموز گزارش می‌کند. سودش عددی "
                "است که معنا دارد: اگر B1 می‌گوید، پاسخ‌ها از B1 پشتیبانی کرده‌اند و درس بعدی از همان‌جا باز "
                "می‌شود که شواهد نشان می‌دهد.",
            )),
        ],
    },
    {
        "slug": "designing-kids-mode-without-lowering-the-ceiling",
        "category": "kids",
        "title": T(
            "Designing Kids mode without lowering the ceiling",
            "طراحی حالت کودکان بدون پایین آوردن سقف",
        ),
        "summary": T(
            "Bigger cards, a warmer palette and firmer guardrails — and the same CEFR standard underneath. "
            "What changed for children, and what deliberately did not.",
            "کارت‌های بزرگ‌تر، رنگ گرم‌تر و مرزهای محکم‌تر — و همان استاندارد CEFR در زیر. چه چیزی برای کودکان "
            "عوض شد و چه چیزی آگاهانه نه.",
        ),
        "tags": ["kids", "design", "cefr"],
        "published": PUBLISHED,
        "updated": None,
        "status": "published",
        "minutes": 3,
        "body": [
            ("p", T(
                "The usual way to build a children's mode is subtraction: fewer words, easier questions, a "
                "ceiling a little lower than the adult version. Fluentify Kids subtracts from the interface "
                "and not from the standard. A child who tests at B1 is not sent back to A1 because the screen "
                "is rounder.",
                "راه معمول ساخت حالت کودکان کم‌کردن است: واژه‌های کمتر، پرسش‌های آسان‌تر، سقفی کمی پایین‌تر از "
                "نسخهٔ بزرگسالان. Fluentify Kids از رابط کم می‌کند، نه از استاندارد. کودکی که در سنجش B1 "
                "می‌گیرد به‌خاطر گردتر بودن صفحه به A1 بازگردانده نمی‌شود.",
            )),
            ("h2", T("What is different", "چه چیزی متفاوت است")),
            ("ul", [
                T(
                    "A light, warm palette and larger cards, so the screen is readable at arm's length.",
                    "پوستهٔ روشن و گرم و کارت‌های بزرگ‌تر، تا صفحه از فاصلهٔ یک بازو خوانا باشد.",
                ),
                T(
                    "Six word themes, six short grammar lessons, three stories, three reading passages, four "
                    "listening clips and four phrase sets — each short enough to finish in one sitting.",
                    "شش موضوع واژه، شش درس کوتاه دستور زبان، سه داستان، سه متن خواندن، چهار قطعهٔ شنیداری و "
                    "چهار مجموعه جمله — هر یک به‌قدری کوتاه که در یک نشست تمام شود.",
                ),
                T(
                    "A fox who sets small challenges, and a star for the day instead of a streak to protect.",
                    "روباهی که چالش‌های کوچک می‌گذارد و ستاره‌ای برای روز، به‌جای زنجیره‌ای که باید حفظ شود.",
                ),
            ]),
            ("h2", T("What is deliberately not different", "چه چیزی آگاهانه متفاوت نیست")),
            ("p", T(
                "The level scale, the idea that every screen ends in a task, and the refusal to answer "
                "questions a child's word bank cannot support. The chat declines money, exams, paperwork and "
                "requests for a child's address or phone number — kindly, and without pretending to be a "
                "person.",
                "مقیاس سطح، این ایده که هر صفحه به یک کار می‌رسد، و خودداری از پاسخ به پرسش‌هایی که بانک واژهٔ "
                "کودک پشتیبانی نمی‌کند. گفت‌وگو درخواست‌های مربوط به پول، امتحان، کار اداری و نشانی یا شمارهٔ "
                "تلفن کودک را رد می‌کند — با مهربانی و بدون وانمود کردن به آدم بودن.",
            )),
            ("quote", T(
                "Protection should come from what the product refuses to ask, not from making the material "
                "babysh.",
                "محافظت باید از آنچه محصول نمی‌پرسد بیاید، نه از کودکانه کردن مواد.",
            )),
            ("p", T(
                "That is also why the age question is asked once, at sign-up, and why a wrong answer is fixed "
                "through a report rather than a toggle a child can find. The boundary is part of the design, "
                "not a setting.",
                "به همین دلیل پرسش سن یک‌بار و در ثبت‌نام پرسیده می‌شود و پاسخ اشتباه از راه گزارش اصلاح "
                "می‌شود، نه با کلیدی که کودک پیدا کند. مرز بخشی از طراحی است، نه یک تنظیم.",
            )),
        ],
    },
    {
        "slug": "why-the-dictionary-ships-with-the-app",
        "category": "behind",
        "title": T(
            "Why the dictionary ships with the app",
            "چرا واژه‌نامه همراه برنامه می‌آید",
        ),
        "summary": T(
            "70,392 entries, a few megabytes, and no API key. The engineering trade behind the offline "
            "dictionary — and what it costs.",
            "۷۰٬۳۹۲ مدخل، چند مگابایت و بی‌کلید API. معاملهٔ مهندسی پشت واژه‌نامهٔ آفلاین — و هزینه‌اش.",
        ),
        "tags": ["engineering", "offline", "dictionary"],
        "published": PUBLISHED,
        "updated": None,
        "status": "published",
        "minutes": 4,
        "body": [
            ("p", T(
                "A dictionary lookup is the one interaction a learner repeats most, and the one an API call "
                "ruins fastest: a spinner on a bad connection, a quota, a key that can be revoked. Fluentify "
                "ships the dictionary instead — 70,392 entries, read from a file that travels with the app.",
                "جست‌وجوی واژه‌نامه پرتکرارترین تعامل زبان‌آموز است و همان چیزی که یک درخواست API سریع‌تر از "
                "همه خراب می‌کند: چرخاننده روی اینترنت بد، سهمیه، کلیدی که می‌شود باطلش کرد. Fluentify به‌جای "
                "آن واژه‌نامه را همراه می‌فرستد — ۷۰٬۳۹۲ مدخل، خوانده‌شده از فایلی که با برنامه سفر می‌کند.",
            )),
            ("h2", T("The trade", "معامله")),
            ("p", T(
                "Everything offline costs size. The dictionary, the course, the phrase sets and the chat "
                "knowledge are bundled, which makes the APK larger than a thin client and makes updates "
                "deliberate rather than continuous. That is the price of a lesson on a train with no signal.",
                "هر چیز آفلاین اندازه دارد. واژه‌نامه، دوره، جمله‌ها و دانش گفت‌وگو همراه می‌آیند، که APK را از "
                "یک کلاینت نازک بزرگ‌تر می‌کند و به‌روزرسانی را آگاهانه می‌کند، نه پیوسته. این بهای درس خواندن "
                "در قطاری بی‌آن‌تن است.",
            )),
            ("h2", T("What the bundling does not fix", "بسته‌بندی چه چیزی را درست نمی‌کند")),
            ("ul", [
                T(
                    "A word with no Persian gloss still has no Persian gloss. The entry says so instead of "
                    "printing an English definition under a Persian label.",
                    "واژه‌ای که معنی فارسی ندارد، معنی فارسی ندارد. مدخل همین را می‌گوید، نه اینکه تعریف انگلیسی "
                    "زیر برچسب فارسی چاپ کند.",
                ),
                T(
                    "Inflections are matched, not invented: a form the data does not contain is not guessed.",
                    "شکل‌های صرفی تطبیق داده می‌شوند، نه ساخته: شکلی که داده ندارد حدس زده نمی‌شود.",
                ),
                T(
                    "Speech still depends on the device's own engine. A phone without a voice for English will "
                    "be quiet, and the app says so rather than shipping a 200 MB audio pack.",
                    "گفتار همچنان به موتور خود دستگاه وابسته است. گوشی‌ای که صدای انگلیسی ندارد خاموش می‌ماند و "
                    "برنامه همین را می‌گوید، نه اینکه بستهٔ صوتی ۲۰۰ مگابایتی بفرستد.",
                ),
            ]),
            ("callout", T(
                "The same data file is read by the Python desktop build and by the JavaScript engine in the "
                "APK, and a parity suite compares the two. One source, two runtimes, no drift.",
                "همان فایل داده را نسخهٔ پایتون رایانه و موتور جاوااسکریپت داخل APK می‌خوانند و مجموعهٔ آزمون "
                "هم‌ارزی دو را مقایسه می‌کند. یک منبع، دو زمان‌اجرا، بی‌انحراف.",
            )),
            ("p", T(
                "It is a conservative engineering choice: bigger download, smaller failure surface. For a "
                "learning tool aimed at people with limited data, the trade is worth stating plainly — which "
                "is what the download page does.",
                "این یک انتخاب مهندسی محافظه‌کارانه است: دانلود بزرگ‌تر، سطح خرابی کوچک‌تر. برای ابزار یادگیری "
                "برای کسانی با اینترنت محدود، این معامله ارزش گفتن صریح را دارد — کاری که صفحهٔ دریافت می‌کند.",
            )),
        ],
    },
    {
        "slug": "installing-the-android-build",
        "category": "guides",
        "title": T(
            "Installing the Android build, step by step",
            "نصب نسخهٔ اندروید، قدم به قدم",
        ),
        "summary": T(
            "The APK is built by the project's CI, not downloaded from a store. Where it comes from, how to "
            "install it, and what Android's warning actually means.",
            "APK توسط CI پروژه ساخته می‌شود، نه از فروشگاه. از کجا می‌آید، چگونه نصبش کنیم و هشدار اندروید "
            "واقعاً چه معنایی دارد.",
        ),
        "tags": ["android", "install", "guide"],
        "published": PUBLISHED,
        "updated": None,
        "status": "published",
        "minutes": 2,
        "body": [
            ("p", T(
                "There is no Play Store listing, so installing Fluentify means installing an APK yourself. "
                "Here is the whole route, without a shortcut that does not exist.",
                "هیچ صفحه‌ای در گوگل‌پلی نیست، پس نصب Fluentify یعنی خودتان APK را نصب کنید. این هم تمام مسیر، "
                "بی‌میان‌بری که وجود ندارد.",
            )),
            ("h2", T("Where the file comes from", "فایل از کجا می‌آید")),
            ("p", T(
                "The project's GitHub Actions workflow builds it on every change. Open the latest successful "
                "run, download the Fluentify-apk artifact, and unzip it: the APK inside is app-debug.apk, "
                "version 1.0, build 146 or newer.",
                "گردش‌کار GitHub Actions پروژه با هر تغییر آن را می‌سازد. آخرین اجرای موفق را باز کنید، خروجی "
                "Fluentify-apk را دانلود و باز کنید: APK داخل آن app-debug.apk است، نسخهٔ ۱٫۰، ساخت ۱۴۶ یا "
                "بالاتر.",
            )),
            ("h2", T("Installing", "نصب")),
            ("ul", [
                T(
                    "Android will ask permission to install from your browser or file manager. Approve it for "
                    "that one source.",
                    "اندروید اجازهٔ نصب از مرورگر یا مدیر فایل را می‌پرسد. برای همان منبع تأیید کنید.",
                ),
                T(
                    "Install over the previous version to keep the data on the device; uninstalling first "
                    "removes it.",
                    "روی نسخهٔ قبلی نصب کنید تا داده‌های دستگاه بمانند؛ اول حذف کردن، آن‌ها را پاک می‌کند.",
                ),
                T(
                    "Open the app and answer the five sign-up fields: name, email, username, password and age.",
                    "برنامه را باز کنید و پنج فیلد ثبت‌نام را پر کنید: نام، ایمیل، نام کاربری، گذرواژه و سن.",
                ),
            ]),
            ("callout", T(
                "Android may warn that the file is from an unknown source. That warning is the system's, "
                "because no store signed the package — not a signal that the file is damaged.",
                "اندروید ممکن است هشدار دهد که فایل از منبع ناشناس است. این هشدار از خود سامانه است، چون "
                "فروشگاهی بسته را امضا نکرده — نه نشانهٔ خرابی فایل.",
            )),
            ("p", T(
                "If the install fails or the app crashes on launch, open an issue with the build number and "
                "your Android version. That is enough to reproduce most failures.",
                "اگر نصب شکست خورد یا برنامه هنگام اجرا از کار افتاد، با شمارهٔ ساخت و نسخهٔ اندروید یک ISSUE "
                "باز کنید. همین برای بازتولید بیشتر خرابی‌ها کافی است.",
            )),
        ],
    },
]


def published() -> list[dict]:
    """Only published posts are routed, indexed or linked. A draft stays in the
    file (with status "draft") and never reaches the build."""
    return [p for p in POSTS if p.get("status") == "published"]


def by_slug(slug: str):
    for post in POSTS:
        if post["slug"] == slug:
            return post
    return None


def category_title(cat_id: str):
    for c in BLOG_CATEGORIES:
        if c["id"] == cat_id:
            return c["title"]
    return T("Journal", "ژورنال")


def related(post: dict, limit: int = 2) -> list[dict]:
    live = published()
    pick = [p for p in live if p["slug"] != post["slug"] and p["category"] == post["category"]]
    rest = [p for p in live if p["slug"] != post["slug"] and p not in pick]
    return (pick + rest)[:limit]
