"""What Fluentify does, what it is building, and what it sells.

Every claim here is traceable to the shipped app (README.md, the data files it
bundles, the FAQ the app answers from). Nothing is on this list because it is
planned: completed and planned work is kept apart below, and the pricing page
reads its availability from `PLANS` so a plan cannot be advertised before it is
approved.
"""

from __future__ import annotations

from .site import T

# ------------------------------------------------------------------ positioning
WHAT_IS = {
    "heading": T("What is Fluentify?", "Fluentify چیست؟"),
    "body": [
        T(
            "Fluentify is a complete English tutor for Persian speakers, built around one idea: a learner "
            "should be able to do something with the language on the day they meet it. Every screen ends "
            "in a small, real task — read the sentence, say it, use the word, answer the question — instead "
            "of a list to scroll past.",
            "Fluentify آموزگاری کامل برای فارسی‌زبانان است، ساخته‌شده بر یک ایده: زبان‌آموز باید همان روزی که "
            "با چیزی روبه‌رو می‌شود بتواند از آن استفاده کند. هر صفحه به یک کار کوچک و واقعی می‌رسد — جمله را "
            "بخوان، بگو، واژه را به کار ببر، به پرسش پاسخ بده — نه فهرستی که فقط رد شود.",
        ),
        T(
            "It is built for people who study alone. The app brings its own structure — seven CEFR levels, "
            "a one-time assessment, spaced review of what you have already met, and a record of the mistakes "
            "worth repeating — so nobody has to invent a study plan before starting.",
            "برای کسانی ساخته شده که تنها درس می‌خوانند. برنامه ساختار خودش را می‌آورد — هفت سطح CEFR، سنجش "
            "یک‌باره، مرور فاصله‌دار آنچه پیش‌تر دیده‌اید، و ثبت خطاهایی که ارزش تکرار دارند — تا کسی مجبور "
            "نباشد پیش از شروع، برنامهٔ مطالعه بسازد.",
        ),
        T(
            "And it is built to work. The desktop build is pure Python with no dependencies; the Android "
            "build packs the same page and the same engine into an APK. No API keys, no network calls in "
            "the learning path, no tracking.",
            "و برای کار کردن ساخته شده. نسخهٔ رایانه پایتون خالص و بی‌وابستگی است؛ نسخهٔ اندروید همان صفحه و "
            "همان موتور را در یک APK جای می‌دهد. بی‌کلید API، بی‌درخواست شبکه در مسیر یادگیری، بی‌ردیابی.",
        ),
    ],
}

PROBLEM = {
    "heading": T("The problem it answers", "مسئله‌ای که پاسخ می‌دهد"),
    "body": T(
        "Most learners do not lack material; they lack an order to go through it in, in a language they can "
        "understand, on a device that works when the internet does not. Fluentify keeps the order, the "
        "translation and the practice in one place, and keeps all three on the device.",
        "بیشتر زبان‌آموزان کمبود محتوا ندارند؛ کمبود ترتیب دارند، به زبانی که می‌فهمند، روی دستگاهی که وقتی "
        "اینترنت نیست هم کار کند. Fluentify ترتیب، ترجمه و تمرین را یک‌جا نگه می‌دارد و هر سه را روی دستگاه.",
    ),
}

EXPERIENCES = [
    {
        "id": "adults",
        "tag": T("15 and over", "۱۵ سال و بالاتر"),
        "title": T("Fluentify Adults", "Fluentify Adults"),
        "body": T(
            "The full app: seven CEFR levels from Pre-A1 to C2, the one-time level check, 2,314 curated words "
            "in 64 domains, 48 grammar lessons with exams, reading strategies, 50 graded stories, listening "
            "graded A1–C2, five practice drills and an offline grammar analyser.",
            "برنامهٔ کامل: هفت سطح CEFR از Pre-A1 تا C2، سنجش یک‌بارهٔ سطح، ۲٬۳۱۴ واژهٔ گزیده در ۶۴ حوزه، "
            "۴۸ درس دستور زبان با آزمون، راهبردهای خواندن، ۵۰ داستان سطح‌بندی‌شده، شنیدن از A1 تا C2، پنج "
            "تمرین و یک تحلیل‌گر دستور زبان آفلاین.",
        ),
        "points": [
            T("Learning path with a final paper for every level", "مسیر یادگیری با آزمون پایان برای هر سطح"),
            T("Work, travel, study and everyday English", "انگلیسی کار، سفر، تحصیل و زندگی روزمره"),
            T("Level check and a printable certificate", "سنجش سطح و گواهی چاپ‌شدنی"),
            T("Light and dark themes", "پوستهٔ روشن و تاریک"),
        ],
        "shot": "today.png",
        "alt": T("The Adult app's home screen", "صفحهٔ خانهٔ برنامهٔ بزرگسالان"),
    },
    {
        "id": "kids",
        "tag": T("Under 15", "زیر ۱۵ سال"),
        "title": T("Fluentify Kids", "Fluentify Kids"),
        "body": T(
            "A separate experience on the same account: its own light palette, bigger cards, a star for the "
            "day and a fox who sets small challenges. Six word themes, six mini grammar lessons, three "
            "stories, three reading passages, four listening clips and four phrase sets — all short, all "
            "bilingual, all from school, family, animals, games, sport and food.",
            "تجربه‌ای جدا روی همان حساب: پوستهٔ روشن خودش، کارت‌های بزرگ‌تر، ستارهٔ روز و روباهی که چالش‌های "
            "کوچک می‌گذارد. شش موضوع واژه، شش درس کوچک دستور زبان، سه داستان، سه متن خواندن، چهار قطعهٔ شنیداری "
            "و چهار مجموعه جمله — همه کوتاه، همه دوزبانه، همه از مدرسه، خانواده، حیوانات، بازی، ورزش و خوراکی.",
        ),
        "points": [
            T("Answers from a beginner's own word bank", "پاسخ از بانک واژهٔ ویژهٔ مبتدی"),
            T("Money, exams and paperwork are turned away kindly", "پول، امتحان و کارهای اداری با مهربانی رد می‌شود"),
            T("A child's address or phone number is refused", "نشانی و شمارهٔ تلفن کودک پذیرفته نمی‌شود"),
            T("CEFR is untouched — an advanced child stays advanced", "CEFR دست‌نخورده می‌ماند — کودک پیشرفته پیشرفته می‌ماند"),
        ],
        "shot": "kids-today.png",
        "alt": T("The Kids app's home screen", "صفحهٔ خانهٔ برنامهٔ کودکان"),
    },
]

# ------------------------------------------------------------------- features
FEATURE_GROUPS = [
    {
        "id": "structure",
        "title": T("Learning structure", "ساختار یادگیری"),
        "icon": "route",
        "tone": "",
        "body": T(
            "A written course for every level, a one-time assessment that places you, and a path that opens "
            "where the assessment says you are.",
            "دوره‌ای نوشته‌شده برای هر سطح، سنجشی یک‌باره که سطح شما را تعیین می‌کند، و مسیری که از همان‌جا "
            "باز می‌شود که سنجش می‌گوید.",
        ),
        "items": [
            {
                "name": T("Learning path, seven levels", "مسیر یادگیری، هفت سطح"),
                "text": T(
                    "216 lessons and 749 exercises across Pre-A1 to C2, each level with a final paper.",
                    "۲۱۶ درس و ۷۴۹ تمرین از Pre-A1 تا C2، هر سطح با آزمون پایانی.",
                ),
            },
            {
                "name": T("Level check", "سنجش سطح"),
                "text": T(
                    "Seven skills measured separately, up to 65 questions, adaptive from A1 — and a certificate.",
                    "هفت مهارت جداگانه، حداکثر ۶۵ پرسش، تطبیقی از A1 — و یک گواهی.",
                ),
            },
            {
                "name": T("CEFR, honestly applied", "CEFR، به‌درستی به کار رفته"),
                "text": T(
                    "Skipped bands are never claimed; every skill is read against its own whole-bank total.",
                    "سطح‌های نادیده هرگز ادعا نمی‌شوند؛ هر مهارت در برابر کل بانک خودش خوانده می‌شود.",
                ),
            },
        ],
    },
    {
        "id": "language",
        "title": T("Language learning", "یادگیری زبان"),
        "icon": "book",
        "tone": "steel",
        "body": T(
            "Words, grammar, reading, listening and stories — each with the Persian under the English, and "
            "each ending in something the learner does.",
            "واژه، دستور زبان، خواندن، شنیدن و داستان — هر یک با فارسی زیر انگلیسی، و هر یک با کاری که "
            "زبان‌آموز انجام می‌دهد.",
        ),
        "items": [
            {
                "name": T("Vocabulary that is a loop", "واژگانی که یک چرخه است"),
                "text": T(
                    "Discover → Review → Practice → Progress, over 2,314 curated words in 64 domains.",
                    "کشف → مرور → تمرین → پیشرفت، روی ۲٬۳۱۴ واژهٔ گزیده در ۶۴ حوزه.",
                ),
            },
            {
                "name": T("A 70,392-entry dictionary", "واژه‌نامه‌ای با ۷۰٬۳۹۲ مدخل"),
                "text": T(
                    "Definitions, Persian meanings, IPA, inflected forms, synonyms and examples — offline.",
                    "تعریف، معنی فارسی، آوانگاری، شکل‌های صرفی، مترادف و مثال — آفلاین.",
                ),
            },
            {
                "name": T("Grammar with a gate", "دستور زبان با دروازه"),
                "text": T(
                    "48 lessons, A1 to C2: structure, explanation, six practice questions, then a 20-question exam.",
                    "۴۸ درس از A1 تا C2: ساختار، توضیح، شش پرسش تمرینی، سپس آزمون ۲۰ پرسشی.",
                ),
            },
            {
                "name": T("Reading and listening", "خواندن و شنیدن"),
                "text": T(
                    "10 reading strategies, each with one passage, and 48 spoken sentences graded A1 to C2.",
                    "۱۰ راهبرد خواندن با ۳۰ متن، و ۴۸ جملهٔ گفتاری از A1 تا C2.",
                ),
            },
            {
                "name": T("50 graded stories", "۵۰ داستان سطح‌بندی‌شده"),
                "text": T(
                    "From very easy to very hard, the whole story with the Persian under every sentence.",
                    "از بسیار ساده تا بسیار سخت، تمام داستان با فارسی زیر هر جمله.",
                ),
            },
            {
                "name": T("517 sentences in 45 situations", "۵۱۷ جمله در ۴۵ موقعیت"),
                "text": T(
                    "Ready-to-use English for hotels, clinics, shops, offices and the rest of a real week.",
                    "انگلیسی آمادهٔ استفاده برای هتل، درمانگاه، فروشگاه، اداره و بقیهٔ یک هفتهٔ واقعی.",
                ),
            },
        ],
    },
    {
        "id": "practice",
        "title": T("Practice and interaction", "تمرین و تعامل"),
        "icon": "target",
        "tone": "mint",
        "body": T(
            "The part that makes the learning stick: drills, a chat that answers from its own knowledge, "
            "and an analyser that takes a sentence apart on the device.",
            "بخشی که یادگیری را ماندگار می‌کند: تمرین‌ها، گفت‌وگویی که از دانش خودش پاسخ می‌دهد، و تحلیل‌گری "
            "که جمله را روی دستگاه تجزیه می‌کند.",
        ),
        "items": [
            {
                "name": T("Five practice drills", "پنج تمرین"),
                "text": T(
                    "Word partners, register, an ear test, dictation and say-it — all offline.",
                    "هم‌نشینی واژه‌ها، رسمیت، آزمون شنیداری، دیکته و بگو — همه آفلاین.",
                ),
            },
            {
                "name": T("A chat that knows the app", "گفت‌وگویی که برنامه را می‌شناسد"),
                "text": T(
                    "42 small-talk intents, the dictionary behind them and 36 fox stickers — no model, no network.",
                    "۴۲ نیت گفت‌وگوی روزمره، واژه‌نامه پشت آن‌ها و ۳۶ استیکر روباه — بی‌مدل، بی‌شبکه.",
                ),
            },
            {
                "name": T("Offline grammar analyser", "تحلیل‌گر دستور زبان آفلاین"),
                "text": T(
                    "Parts of speech, lemmas and the tense a sentence carries, marked as inferred and never faked.",
                    "نقش واژه‌ها، ریشه و زمان جمله، با برچسب استنباطی و بدون ادعای بیش از اندازه.",
                ),
            },
            {
                "name": T("Speech without files", "گفتار بدون فایل صوتی"),
                "text": T(
                    "Android's own text-to-speech and recogniser, so nothing is downloaded and nothing is uploaded.",
                    "موتور خواندن و بازشناسی خود اندروید؛ نه چیزی دانلود می‌شود نه چیزی فرستاده.",
                ),
            },
        ],
    },
    {
        "id": "management",
        "title": T("Learning management", "مدیریت یادگیری"),
        "icon": "chart",
        "tone": "rose",
        "body": T(
            "A learner's own record, kept on the device: what is due, what keeps slipping, and what the "
            "week actually produced.",
            "ثبت خود زبان‌آموز، روی دستگاه: چه چیزی سر رسیده، چه چیزی تکرار می‌شود، و هفته در واقع چه آورد.",
        ),
        "items": [
            {
                "name": T("Spaced review", "مرور فاصله‌دار"),
                "text": T(
                    "Everything you have met gets an interval and comes back due; recall after a week is measured, not promised.",
                    "هر چه دیده‌اید فاصله و تاریخ بازگشت می‌گیرد؛ یادآوری پس از یک هفته سنجیده می‌شود، نه وعده.",
                ),
            },
            {
                "name": T("Daily English and the weekly quiz", "انگلیسی روزانه و آزمون هفتگی"),
                "text": T(
                    "A word, an expression and a conversation each day; on Friday, a review of the week that closed.",
                    "هر روز یک واژه، یک عبارت و یک گفت‌وگو؛ جمعه‌ها مروری بر هفتهٔ گذشته.",
                ),
            },
            {
                "name": T("An error log", "دفتر خطاها"),
                "text": T(
                    "Every miss keeps its class and its explanation, so the panel can rank what repeats.",
                    "هر خطا دسته و توضیح خودش را نگه می‌دارد تا پنل بتواند تکرارها را رتبه بدهد.",
                ),
            },
            {
                "name": T("Offline by design", "آفلاین از پایه"),
                "text": T(
                    "No account server, no ads, no analytics — progress stays with the learner's device.",
                    "بی‌سرور حساب، بی‌تبلیغ، بی‌تحلیل — پیشرفت نزد دستگاه زبان‌آموز می‌ماند.",
                ),
            },
        ],
    },
]

# -------------------------------------------------------------- how it works
STEPS = [
    {
        "title": T("Get the app", "برنامه را بگیرید"),
        "text": T(
            "Download the Android build, or run the desktop build with Python. No account on a server is needed to start.",
            "نسخهٔ اندروید را دانلود کنید، یا نسخهٔ رایانه را با پایتون اجرا کنید. برای شروع به حساب روی سرور نیازی نیست.",
        ),
    },
    {
        "title": T("Make it yours", "مال خودش کنید"),
        "text": T(
            "The app asks your name, email, username, a password and your age; the age picks Kids or Adults, once.",
            "برنامه نام، ایمیل، نام کاربری، گذرواژه و سن شما را می‌پرسد؛ سن یک‌بار بین کودکان و بزرگسالان تعیین می‌کند.",
        ),
    },
    {
        "title": T("Learn on the path", "روی مسیر یاد بگیرید"),
        "text": T(
            "A level check places you. Follow your level's course, and use vocabulary, grammar, reading and listening alongside it.",
            "سنجش سطح جای شما را تعیین می‌کند. دورهٔ سطح خود را پیش ببرید و در کنارش واژگان، دستور زبان، خواندن و شنیدن را به کار ببرید.",
        ),
    },
    {
        "title": T("Keep what you meet", "آنچه دیدید نگه دارید"),
        "text": T(
            "Daily English, the weekly quiz and spaced review feed one ledger, so the app knows what to bring back.",
            "انگلیسی روزانه، آزمون هفتگی و مرور فاصله‌دار همه در یک دفتر جمع می‌شوند تا برنامه بداند چه را بازگرداند.",
        ),
    },
]

ADVANTAGES = [
    {
        "icon": "offline",
        "title": T("Works with no connection", "بدون اینترنت کار می‌کند"),
        "text": T(
            "The course, the dictionary and the chat knowledge ship with the app. A commute with no signal is still a lesson.",
            "دوره، واژه‌نامه و دانش گفت‌وگو همراه برنامه می‌آیند. سفر بی‌آن‌تن هم درس است.",
        ),
    },
    {
        "icon": "layers",
        "title": T("Two experiences, one account", "دو تجربه، یک حساب"),
        "text": T(
            "Age decides Kids or Adults at sign-up, with a child's content, palette and guardrails kept separate.",
            "سن در ثبت‌نام بین کودکان و بزرگسالان تعیین می‌کند، با محتوا، رنگ و مرزهای جداگانه برای کودک.",
        ),
    },
    {
        "icon": "bilingual",
        "title": T("Bilingual at the line", "دوزبانه در هر خط"),
        "text": T(
            "English first with the Persian directly under it, so the two languages reinforce each other.",
            "انگلیسی اول و فارسی بی‌واسطه زیر آن، تا دو زبان یکدیگر را تقویت کنند.",
        ),
    },
    {
        "icon": "measure",
        "title": T("Measured, not promised", "سنجیده، نه وعده"),
        "text": T(
            "Calls the app cannot make are said out loud: speaking is practice, not an assessed skill.",
            "کارهایی که برنامه نمی‌تواند انجام دهد صریح گفته می‌شود: گفتار تمرین است، نه مهارت سنجیده.",
        ),
    },
]

# -------------------------------------------------------------------- roadmap
# status: done | now | next. `when` is a development period that is documented
# in the repository (git history / the release this work belongs to), never a
# promised launch date.
ROADMAP = [
    {
        "group": "done",
        "title": T("Completed", "انجام‌شده"),
        "status": "done",
        "items": [
            {
                "title": T("Bilingual offline engine", "موتور دوزبانهٔ آفلاین"),
                "text": T(
                    "Desktop build in pure Python and the same engine ported to JavaScript for the APK, with a parity suite over both.",
                    "نسخهٔ رایانه با پایتون خالص و همان موتور پورت‌شده به جاوااسکریپت برای APK، با مجموعهٔ آزمون هم‌ارزی.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("CEFR learning path", "مسیر یادگیری CEFR"),
                "text": T(
                    "Seven levels, 216 lessons and 749 exercises, each level closed by a final paper.",
                    "هفت سطح، ۲۱۶ درس و ۷۴۹ تمرین، هر سطح با یک آزمون پایانی.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("Level check and certificate", "سنجش سطح و گواهی"),
                "text": T(
                    "An adaptive paper across seven skills, sat once, with a printable certificate carrying the level.",
                    "برگهٔ تطبیقی در هفت مهارت که یک بار انجام می‌شود، با گواهی چاپ‌شدنی که سطح را نشان می‌دهد.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("Vocabulary, dictionary, reading, stories", "واژگان، واژه‌نامه، خواندن، داستان"),
                "text": T(
                    "2,314 curated words, a 70,392-entry dictionary, 30 reading passages and 50 graded stories.",
                    "۲٬۳۱۴ واژهٔ گزیده، واژه‌نامه‌ای با ۷۰٬۳۹۲ مدخل، ۳۰ متن خواندن و ۵۰ داستان سطح‌بندی‌شده.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("Grammar, practice and the analyser", "دستور زبان، تمرین و تحلیل‌گر"),
                "text": T(
                    "48 gated lessons, five drills, the offline grammar analyser and the daily/weekly review loop.",
                    "۴۸ درس دروازه‌دار، پنج تمرین، تحلیل‌گر دستور زبان آفلاین و چرخهٔ مرور روزانه و هفتگی.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("Fluentify Kids", "Fluentify Kids"),
                "text": T(
                    "A second experience chosen by age, with its own content, palette and safeguards.",
                    "تجربهٔ دوم که با سن انتخاب می‌شود، با محتوا، رنگ و مراقبت‌های خودش.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
            {
                "title": T("Android APK pipeline", "خط تولید APK اندروید"),
                "text": T(
                    "Built by GitHub Actions on every change, installable by sideloading, versioned for in-place updates.",
                    "با هر تغییر در GitHub Actions ساخته می‌شود، با نصب دستی نصب می‌شود و برای به‌روزرسانی درجا نسخه می‌گیرد.",
                ),
                "when": T("Shipped", "منتشرشده"),
            },
        ],
    },
    {
        "group": "now",
        "title": T("In progress", "در جریان"),
        "status": "now",
        "items": [
            {
                "title": T("The Fluentify website", "وب‌سایت Fluentify"),
                "text": T(
                    "This site: product pages, screenshot gallery, roadmap, pricing presentation and account area, as a separate product from the app.",
                    "همین سایت: صفحه‌های معرفی، گالری تصاویر، نقشهٔ راه، معرفی قیمت‌ها و بخش حساب، جدا از برنامه.",
                ),
                "when": T("This release", "همین نسخه"),
            },
            {
                "title": T("Website accounts", "حساب‌های وب‌سایت"),
                "text": T(
                    "Sign-up and sign-in work in the browser today, using the app's own password rules. A shared identity service is the next step, so one login can serve both products.",
                    "ثبت‌نام و ورود همین حالا در مرورگر با قواعد گذرواژهٔ خود برنامه کار می‌کند. گام بعدی سرویس هویت مشترک است تا یک ورود به هر دو محصول خدمت کند.",
                ),
                "when": T("Design agreed, build starting", "طراحی توافق‌شده، ساخت در آغاز"),
            },
            {
                "title": T("Payments and subscription", "پرداخت و اشتراک"),
                "text": T(
                    "The pricing model, checkout contract and entitlement rules are written down; a provider has not been chosen and no price has been approved, so nothing can be bought yet.",
                    "مدل قیمت‌گذاری، قرارداد پرداخت و قواعد دسترسی نوشته شده‌اند؛ درگاه انتخاب نشده و قیمتی تصویب نشده، پس هنوز چیزی خریدنی نیست.",
                ),
                "when": T("Waiting on owner decisions", "در انتظار تصمیم مالک"),
            },
            {
                "title": T("Email delivery", "ارسال ایمیل"),
                "text": T(
                    "Verification and recovery by email need a transactional mail service; until then the website recovers a password the way the app does, from the username and email on the account.",
                    "تأیید و بازیابی با ایمیل به سرویس ایمیل تراکنشی نیاز دارد؛ تا آن زمان وب‌سایت گذرواژه را مانند برنامه با نام کاربری و ایمیل حساب بازیابی می‌کند.",
                ),
                "when": T("Not started", "آغاز نشده"),
            },
        ],
    },
    {
        "group": "next",
        "title": T("Planned", "برنامه‌ریزی‌شده"),
        "status": "next",
        "items": [
            {
                "title": T("One identity for both products", "یک هویت برای هر دو محصول"),
                "text": T(
                    "Accounts created on the website and in the app resolving to the same person, with the app's device-local records migrating on first sign-in.",
                    "حساب‌های ساخته‌شده در وب‌سایت و برنامه به یک شخص برسند و سوابق محلی برنامه در نخستین ورود منتقل شوند.",
                ),
                "when": T("Planned", "برنامه‌ریزی‌شده"),
            },
            {
                "title": T("Entitlements shared with the app", "دسترسی مشترک با برنامه"),
                "text": T(
                    "The website updates a subscription; the app reads the same entitlement, offline, from a signed local copy.",
                    "وب‌سایت اشتراک را به‌روز می‌کند؛ برنامه همان دسترسی را آفلاین از نسخه‌ای امضاشده می‌خواند.",
                ),
                "when": T("Planned", "برنامه‌ریزی‌شده"),
            },
            {
                "title": T("Paid plans, if approved", "طرح‌های پولی، در صورت تصویب"),
                "text": T(
                    "Only after the owner sets prices and chooses a provider. The free app stays free.",
                    "تنها پس از آنکه مالک قیمت‌ها را تعیین و درگاه را انتخاب کند. برنامهٔ رایگان رایگان می‌ماند.",
                ),
                "when": T("Planned", "برنامه‌ریزی‌شده"),
            },
            {
                "title": T("A store listing", "صفحه در فروشگاه"),
                "text": T(
                    "A Play Store listing when the APK is ready for store distribution; there is none today, and the site says so.",
                    "صفحه‌ای در گوگل‌پلی وقتی APK برای توزیع در فروشگاه آماده شود؛ امروز وجود ندارد و سایت همین را می‌گوید.",
                ),
                "when": T("Planned", "برنامه‌ریزی‌شده"),
            },
        ],
    },
]

ROADMAP_NOTE = T(
    "This roadmap is a statement of what is being built, not a release schedule. Dates appear only where the "
    "work is already in the repository; nothing here promises a launch day.",
    "این نقشهٔ راه بیان آن است که چه ساخته می‌شود، نه تقویم انتشار. تاریخ تنها جایی آمده که کار پیش‌تر در "
    "مخزن انجام شده؛ هیچ‌چیز اینجا روز انتشار را وعده نمی‌دهد.",
)

# --------------------------------------------------------------------- pricing
# One plan exists and it is free. The other two are presentation only: their
# availability, price and billing period are deliberately unset, and the pages
# render that as "not available" instead of inventing a number.
PLANS = [
    {
        "id": "free",
        "name": T("Fluentify", "Fluentify"),
        "price": T("Free", "رایگان"),
        "period": T("no billing, ever", "بدون صورت‌حساب، همیشه"),
        "available": True,
        "featured": True,
        "flag": T("Available now", "اکنون در دسترس"),
        "summary": T(
            "The whole learning app, on Android and on a computer, with no account server, no ads and no analytics.",
            "تمام برنامهٔ یادگیری، روی اندروید و رایانه، بی‌سرور حساب، بی‌تبلیغ و بی‌تحلیل.",
        ),
        "features": [
            T("Seven CEFR levels, 216 lessons, 749 exercises", "هفت سطح CEFR، ۲۱۶ درس، ۷۴۹ تمرین"),
            T("Monthly level check and printable certificate", "سنجش ماهانهٔ سطح و گواهی چاپ‌شدنی"),
            T("2,314 curated words and a 70,392-entry dictionary", "۲٬۳۱۴ واژهٔ گزیده و واژه‌نامه‌ای با ۷۰٬۳۹۲ مدخل"),
            T("48 grammar lessons, reading, listening, 50 stories", "۴۸ درس دستور زبان، خواندن، شنیدن، ۵۰ داستان"),
            T("Fluentify Kids for under-15s on the same account", "Fluentify Kids برای زیر ۱۵ سال با همان حساب"),
            T("Offline, with speech from the device itself", "آفلاین، با گفتار از خود دستگاه"),
        ],
        "cta": T("Get Fluentify", "دریافت برنامه"),
        "cta_href": "download",
    },
    {
        "id": "website",
        "name": T("Fluentify account", "حساب Fluentify"),
        "price": T("Free", "رایگان"),
        "period": T("while in development", "تا پایان توسعه"),
        "available": True,
        "featured": False,
        "flag": T("In development", "در حال توسعه"),
        "summary": T(
            "A website account for this site's own account area. It does not replace the account inside the app.",
            "حسابی برای بخش حساب همین سایت. جای حساب درون برنامه را نمی‌گیرد.",
        ),
        "features": [
            T("Sign in on this website", "ورود به همین وب‌سایت"),
            T("Profile, plan and security in one place", "نمایه، طرح و امنیت در یک جا"),
            T("Password recovery without email delivery", "بازیابی گذرواژه بدون ارسال ایمیل"),
            T("A guardian's confirmation for a child's account", "تأیید سرپرست برای حساب کودک"),
            T("No shared identity with the app yet", "هنوز هویت مشترک با برنامه ندارد"),
        ],
        "cta": T("Create an account", "ساخت حساب"),
        "cta_href": "signup",
    },
    {
        "id": "paid",
        "name": T("Paid plans", "طرح‌های پولی"),
        "price": T("Not set", "تعیین نشده"),
        "period": T("pricing not approved", "قیمت تصویب نشده"),
        "available": False,
        "featured": False,
        "flag": T("Not for sale", "قابل خرید نیست"),
        "summary": T(
            "No paid tier exists. Prices, currency, billing period and benefits have to be approved by the owner before anything is offered here.",
            "هیچ طرح پولی وجود ندارد. قیمت، واحد پول، دورهٔ صورت‌حساب و مزایا باید پیش از هر پیشنهادی تصویب شود.",
        ),
        "features": [
            T("No price has been set", "هیچ قیمتی تعیین نشده"),
            T("No payment provider has been chosen", "هیچ درگاه پرداختی انتخاب نشده"),
            T("Nothing can be purchased today", "امروز چیزی خریدنی نیست"),
            T("The free app stays complete and free", "برنامهٔ رایگان کامل و رایگان می‌ماند"),
        ],
        "cta": T("Read the plan comparison", "مقایسهٔ طرح‌ها را بخوانید"),
        "cta_href": "pricing",
    },
]

PLAN_COMPARISON = {
    "columns": [
        T("What you get", "چه چیزی می‌گیرید"),
        T("Fluentify app", "برنامهٔ Fluentify"),
        T("Website account", "حساب وب‌سایت"),
        T("Paid plans", "طرح‌های پولی"),
    ],
    "rows": [
        (T("Price", "قیمت"), T("Free", "رایگان"), T("Free", "رایگان"), T("Not set", "تعیین نشده")),
        (T("Billing period", "دورهٔ صورت‌حساب"), T("None", "ندارد"), T("None", "ندارد"), T("Not decided", "تصمیم‌گیری نشده")),
        (T("Works offline", "آفلاین کار می‌کند"), "yes", "no", T("Not applicable", "موضوعیت ندارد")),
        (T("Learning path, dictionary, stories", "مسیر یادگیری، واژه‌نامه، داستان"), "yes", "no", T("Not decided", "تصمیم‌گیری نشده")),
        (T("Fluentify Kids", "Fluentify Kids"), "yes", "no", T("Not decided", "تصمیم‌گیری نشده")),
        (T("Website profile and security", "نمایه و امنیت وب‌سایت"), "no", "yes", T("Not decided", "تصمیم‌گیری نشده")),
        (T("Subscription management", "مدیریت اشتراک"), "no", T("In development", "در حال توسعه"), T("Not available", "در دسترس نیست")),
        (T("Checkout", "پرداخت"), "no", "no", T("Not available", "در دسترس نیست")),
    ],
}

PRICING_NOTE = T(
    "Fluentify is free today and has no billing anywhere in the app. The paid column exists so the website can "
    "present an approved plan later without being rewritten — it is not an offer, and nothing on this site can "
    "take a payment.",
    "Fluentify امروز رایگان است و هیچ صورت‌حسابی در برنامه وجود ندارد. ستون پولی تنها برای این است که وب‌سایت "
    "بتواند بعداً طرحی تصویب‌شده را بدون بازنویسی نشان دهد — این یک پیشنهاد نیست و هیچ‌جای این سایت پرداختی "
    "نمی‌گیرد.",
)

# ------------------------------------------------------------------ about page
MISSION = {
    "heading": T("Why Fluentify exists", "چرا Fluentify هست"),
    "body": [
        T(
            "Fluentify started from a practical complaint: there is no shortage of English material for Persian "
            "speakers, and there is a shortage of material that is ordered, bilingual, honest about level, and "
            "available when the internet is not. Everything in the product follows from that.",
            "Fluentify از یک گلایهٔ عملی آغاز شد: کمبود محتوای انگلیسی برای فارسی‌زبانان نیست؛ کمبود محتوایی است "
            "که مرتب باشد، دوزبانه باشد، دربارهٔ سطح صادق باشد و وقتی اینترنت نیست در دسترس باشد. هر چیزی در "
            "محصول از همین نتیجه می‌آید.",
        ),
        T(
            "So the order is an explicit curriculum, not an endless feed. The translation sits under the English "
            "rather than in a second tab. The level check refuses to claim a band the answers do not support. "
            "And the whole thing runs from the device.",
            "پس ترتیب یک برنامهٔ درسی صریح است، نه جریانی بی‌پایان. ترجمه زیر انگلیسی می‌آید، نه در زبانه‌ای دوم. "
            "سنجش سطح از ادعای سطحی که پاسخ‌ها پشتیبانی نمی‌کنند خودداری می‌کند. و همهٔ این‌ها از خود دستگاه اجرا می‌شود.",
        ),
    ],
}

PRINCIPLES = [
    {
        "icon": "measure",
        "title": T("Say only what is true", "فقط آنچه درست است بگو"),
        "text": T(
            "The app names what it cannot do. Speaking is practice, not an assessed skill; a word WordNet has no "
            "Persian for says so instead of printing an English gloss under a Persian label.",
            "برنامه می‌گوید چه کاری را نمی‌تواند انجام دهد. گفتار تمرین است، نه مهارت سنجیده؛ واژه‌ای که واژه‌نامه "
            "معنی فارسی ندارد همین را می‌گوید، نه اینکه زیر برچسب فارسی توضیح انگلیسی چاپ کند.",
        ),
    },
    {
        "icon": "offline",
        "title": T("The device is the product", "دستگاه، خودِ محصول است"),
        "text": T(
            "No server in the learning path means no outage, no subscription gate on a lesson, and progress that "
            "belongs to the learner.",
            "نبود سرور در مسیر یادگیری یعنی بی‌قطعی، بی‌دروازهٔ اشتراک روی درس، و پیشرفتی که به زبان‌آموز تعلق دارد.",
        ),
    },
    {
        "icon": "layers",
        "title": T("Two ages, one standard", "دو سن، یک استاندارد"),
        "text": T(
            "Kids gets simpler words, a warmer palette and firmer guardrails — not a lower ceiling. A child who "
            "is advanced is not pushed back to A1.",
            "کودکان واژه‌های ساده‌تر، رنگ گرم‌تر و مرزهای محکم‌تر می‌گیرد — نه سقف پایین‌تر. کودکی که پیشرفته است "
            "به A1 بازگردانده نمی‌شود.",
        ),
    },
    {
        "icon": "bilingual",
        "title": T("Bilingual means both sides", "دوزبانه یعنی هر دو سو"),
        "text": T(
            "Persian is not a caption. The interface, the transcripts, the questions and the errors are written in "
            "both languages, and Persian text gets Persian typography.",
            "فارسی زیرنویس نیست. رابط، متن‌ها، پرسش‌ها و خطاها به هر دو زبان نوشته می‌شوند و متن فارسی "
            "تایپوگرافی فارسی می‌گیرد.",
        ),
    },
]

AUDIENCE = {
    "heading": T("Who it is for", "برای چه کسی است"),
    "items": [
        T(
            "Adults who study alone and want a sequence instead of a search box.",
            "بزرگسالانی که تنها درس می‌خوانند و به‌جای جست‌وجو، ترتیب می‌خواهند.",
        ),
        T(
            "Learners preparing for work, travel or study abroad who need everyday English they can use this week.",
            "زبان‌آموزانی که برای کار، سفر یا تحصیل آماده می‌شوند و انگلیسی روزمره‌ای می‌خواهند که همین هفته به کار بیاید.",
        ),
        T(
            "Parents who want a first English experience for a child, with content and words chosen for that age.",
            "والدینی که نخستین تجربهٔ انگلیسی برای کودک می‌خواهند، با محتوا و واژه‌های مناسب آن سن.",
        ),
        T(
            "Learners on a phone with limited data, where a network-dependent app is not an option.",
            "زبان‌آموزانی با تلفن و اینترنت محدود، که در آن برنامهٔ وابسته به شبکه گزینه نیست.",
        ),
    ],
}

PLATFORM = {
    "heading": T("Platforms and technology", "پلتفرم و فناوری"),
    "body": T(
        "Android 7 and newer, as a sideloaded APK built by the project's own GitHub Actions workflow. On a "
        "computer: Python 3.9 or newer and no other dependency. The app is a WebView page over a JavaScript "
        "port of the same engine the desktop build runs, with a parity suite that compares the two, and speech "
        "handled by Android's own text-to-speech.",
        "اندروید ۷ و بالاتر، به‌صورت APK نصب‌شده با گردش‌کار GitHub Actions خود پروژه. روی رایانه: پایتون ۳٫۹ یا "
        "بالاتر و بی‌وابستگی دیگر. برنامه یک صفحهٔ WebView روی نسخهٔ جاوااسکریپتی همان موتوری است که نسخهٔ رایانه "
        "اجرا می‌کند، با مجموعهٔ آزمون هم‌ارزی میان این دو، و گفتار بر عهدهٔ موتور خواندن خود اندروید است.",
    ),
    "note": T(
        "The Android version is 1.0 (build 146 and newer). It is not in a store yet.",
        "نسخهٔ اندروید ۱٫۰ است (ساخت ۱۴۶ و بالاتر). هنوز در فروشگاهی نیست.",
    ),
}
