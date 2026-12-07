"""Landing-page copy — the marketing surface only.

Every claim here is a restatement of something already shipped and recorded in
site.py / product.py. Screenshot names refer to the real captures in
assets/img/screens; there is no invented statistic, testimonial, rating or date
anywhere in this file.
"""

from __future__ import annotations

from .site import T

# ----------------------------------------------------------------------- hero
HERO = {
    "eyebrow": T("Fluentify · English for Persian speakers", "Fluentify · انگلیسی برای فارسی‌زبانان"),
    "title_before": T("English you", "انگلیسی‌ای که"),
    "title_accent": T("can actually use", "واقعاً به کارتان می‌آید"),
    "title_after": T(".", "."),
    "sub": T(
        "A structured English-learning app with a separate journey for children and adults: a CEFR path, "
        "a real level check, vocabulary, grammar and practice — on the phone, and offline.",
        "برنامه‌ای ساختاریافته برای یادگیری انگلیسی، با مسیری جدا برای کودکان و بزرگسالان: مسیر CEFR، "
        "سنجش سطح واقعی، واژگان، دستور زبان و تمرین — روی گوشی و بدون اینترنت.",
    ),
    "cta_primary": T("Get Fluentify", "دریافت برنامه"),
    "cta_secondary": T("Explore the app", "کاوش برنامه"),
    "fox_note": T("Small steps, every day.", "قدم‌های کوچک، هر روز."),
    "notes": [
        T("Works offline", "آفلاین کار می‌کند"),
        T("No tracking", "بی‌ردیابی"),
        T("English & Persian", "انگلیسی و فارسی"),
        T("Free today", "امروز رایگان"),
    ],
    "hero_alt": T(
        "The Fluentify Adults home screen: today's word, expression and conversation, with Persian under each line.",
        "صفحهٔ خانهٔ Fluentify Adults: واژه، عبارت و گفت‌وگوی امروز، با فارسی زیر هر خط.",
    ),
    "kids_alt": T(
        "The Fluentify Kids home screen: a star for the day, a word to flip and a challenge from the fox.",
        "صفحهٔ خانهٔ Fluentify Kids: ستارهٔ روز، واژهٔ برگردان و چالشی از روباه.",
    ),
}

# ------------------------------------------------------- choose your experience
AUDIENCES = {
    "eyebrow": T("Two experiences", "دو تجربه"),
    "heading": T("Choose your Fluentify", "Fluentify خود را انتخاب کنید"),
    "lede": T(
        "The app asks one question at sign-up — the learner's age — and opens one of two experiences. They "
        "share an account and a brand, not their content.",
        "برنامه در ثبت‌نام یک پرسش می‌پرسد — سن زبان‌آموز — و یکی از دو تجربه را باز می‌کند. این دو حساب و "
        "برند را شریک‌اند، نه محتوا را.",
    ),
    "items": [
        {
            "id": "adults",
            "tab": T("Adults", "بزرگسالان"),
            "icon": "user",
            "tag": T("15 and over", "۱۵ سال و بالاتر"),
            "title": T("Practical English, with the whole course behind it", "انگلیسی کاربردی، با تمام دوره پشت آن"),
            "body": T(
                "For work, travel, study and the everyday. Seven CEFR levels from Pre-A1 to C2, a one-time level "
                "check, 2,314 curated words, 48 grammar lessons, reading, listening and 50 graded stories.",
                "برای کار، سفر، تحصیل و زندگی روزمره. هفت سطح CEFR از Pre-A1 تا C2، سنجش یک‌بارهٔ سطح، ۲٬۳۱۴ "
                "واژهٔ گزیده، ۴۸ درس دستور زبان، خواندن، شنیدن و ۵۰ داستان سطح‌بندی‌شده.",
            ),
            "points": [
                T("Learning path with a final paper for every level", "مسیر یادگیری با آزمون پایان برای هر سطح"),
                T("Level check and a printable certificate", "سنجش سطح و گواهی چاپ‌شدنی"),
                T("Light and dark themes", "پوستهٔ روشن و تاریک"),
            ],
            "shot": "today.png",
            "shot_alt": T("The Adults home screen", "صفحهٔ خانهٔ بزرگسالان"),
            "small_shot": "level.png",
            "small_alt": T("The level check screen", "صفحهٔ سنجش سطح"),
            "cta": T("See the adults' features", "امکانات بزرگسالان را ببینید"),
            "href": "features",
            "anchor": "adults",
            "tone": "adults",
        },
        {
            "id": "kids",
            "tab": T("Kids", "کودکان"),
            "icon": "spark",
            "tag": T("Under 15", "زیر ۱۵ سال"),
            "title": T("A gentler first English, with a fox alongside", "نخستین انگلیسیِ مهربان‌تر، با روباهی در کنار"),
            "body": T(
                "A separate experience on the same account: its own light palette, bigger cards, a star for the "
                "day and a fox who sets small challenges. Words, mini grammar lessons, stories and listening "
                "made short and bilingual.",
                "تجربه‌ای جدا روی همان حساب: پوستهٔ روشن خودش، کارت‌های بزرگ‌تر، ستارهٔ روز و روباهی که چالش‌های "
                "کوچک می‌گذارد. واژه‌ها، درس‌های کوچک دستور زبان، داستان و شنیدن — کوتاه و دوزبانه.",
            ),
            "points": [
                T("Answers from a beginner's own word bank", "پاسخ از بانک واژهٔ ویژهٔ مبتدی"),
                T("Money, exams and paperwork turned away kindly", "پول، امتحان و کارهای اداری با مهربانی رد می‌شود"),
                T("CEFR is untouched — an advanced child stays advanced", "CEFR دست‌نخورده می‌ماند — کودک پیشرفته پیشرفته می‌ماند"),
            ],
            "shot": "kids-today.png",
            "shot_alt": T("The Kids home screen", "صفحهٔ خانهٔ کودکان"),
            "small_shot": "kids-stories.png",
            "small_alt": T("The Kids story shelf", "قفسهٔ داستان‌های کودکان"),
            "cta": T("See what is different for kids", "ببینید برای کودکان چه فرق می‌کند"),
            "href": "features",
            "anchor": "kids",
            "tone": "kids",
        },
    ],
}

# ------------------------------------------------------------- inside showcase
INSIDE = {
    "eyebrow": T("Inside Fluentify", "درون Fluentify"),
    "heading": T("The screens, exactly as they ship", "همان صفحه‌ها که منتشر می‌شوند"),
    "lede": T(
        "Five screens captured from the running app. Choose one to see it larger — these are pictures of the "
        "interface, not a working lesson.",
        "پنج صفحه که از برنامهٔ در حال اجرا گرفته شده‌اند. یکی را انتخاب کنید تا بزرگ‌تر ببینید — این‌ها "
        "تصویر رابط‌اند، نه درس قابل استفاده.",
    ),
    "items": [
        {
            "id": "today",
            "title": T("Today's English", "انگلیسی امروز"),
            "text": T(
                "One word, one expression and one conversation a day, with the Persian under every line.",
                "روزی یک واژه، یک عبارت و یک گفت‌وگو، با فارسی زیر هر خط.",
            ),
            "src": "today.png",
            "alt": T(
                "The home screen with today's word, expression and conversation.",
                "صفحهٔ خانه با واژه، عبارت و گفت‌وگوی امروز.",
            ),
        },
        {
            "id": "level",
            "title": T("Level check", "سنجش سطح"),
            "text": T(
                "Seven skills measured separately, up to 65 questions, and a printable certificate at the end.",
                "هفت مهارت جداگانه، حداکثر ۶۵ پرسش و گواهی چاپ‌شدنی در پایان.",
            ),
            "src": "level.png",
            "alt": T(
                "The level check explaining seven measured skills and up to 65 questions.",
                "صفحهٔ سنجش سطح با توضیح هفت مهارت و حداکثر ۶۵ پرسش.",
            ),
        },
        {
            "id": "vocabulary",
            "title": T("Vocabulary", "واژگان"),
            "text": T(
                "Ten collections over 64 domains, each opening with its own dialogue and question.",
                "ده مجموعه در ۶۴ حوزه، هر یک با گفت‌وگو و پرسش خودش.",
            ),
            "src": "vocabulary.png",
            "alt": T(
                "The vocabulary collections, from everyday life to technology.",
                "مجموعه‌های واژگان، از زندگی روزمره تا فناوری.",
            ),
        },
        {
            "id": "grammar",
            "title": T("Grammar", "دستور زبان"),
            "text": T(
                "48 lessons: structure, explanation, six practice questions, then a 20-question exam.",
                "۴۸ درس: ساختار، توضیح، شش پرسش تمرینی، سپس آزمون ۲۰ پرسشی.",
            ),
            "src": "grammar.png",
            "alt": T(
                "The grammar section listing A1 lessons with practice and exam counts.",
                "بخش دستور زبان با درس‌های A1 و شمار تمرین و آزمون.",
            ),
        },
        {
            "id": "reading",
            "title": T("Reading", "خواندن"),
            "text": T(
                "Ten reading strategies over 30 passages, with 340 questions in all.",
                "ده راهبرد خواندن روی ۳۰ متن، در کل ۳۴۰ پرسش.",
            ),
            "src": "reading.png",
            "alt": T(
                "The reading section with strategies and progress through the passages.",
                "بخش خواندن با راهبردها و پیشرفت در متن‌ها.",
            ),
        },
    ],
}

# ---------------------------------------------------------------- progress path
JOURNEY = {
    "eyebrow": T("How progress is built", "پیشرفت چگونه ساخته می‌شود"),
    "heading": T("Four moves, repeated", "چهار حرکت، به‌تکرار"),
    "lede": T(
        "Not a feed to scroll. A sequence that starts where you are, gives you one thing at a time, and brings "
        "it back before it fades.",
        "جریانی برای رد کردن نیست. توالی‌ای است که از جای خودتان شروع می‌شود، هر بار یک چیز می‌دهد و پیش از "
        "فراموش شدن آن را بازمی‌گرداند.",
    ),
    "steps": [
        {
            "title": T("Start where you are", "از جای خودتان شروع کنید"),
            "text": T(
                "The level check measures seven skills separately and opens the path at the band your answers "
                "support — no skipped band is ever claimed.",
                "سنجش سطح هفت مهارت را جداگانه می‌سنجد و مسیر را در سطحی باز می‌کند که پاسخ‌های شما پشتیبانی "
                "می‌کند — هیچ سطح نادیده‌ای ادعا نمی‌شود.",
            ),
            "src": "level.png",
            "alt": T("The level check screen", "صفحهٔ سنجش سطح"),
        },
        {
            "title": T("Follow one path", "یک مسیر را پیش ببرید"),
            "text": T(
                "216 lessons and 749 exercises from Pre-A1 to C2, in order, with a final paper closing each level.",
                "۲۱۶ درس و ۷۴۹ تمرین از Pre-A1 تا C2، به‌ترتیب، با آزمون پایانی برای هر سطح.",
            ),
            "src": "today.png",
            "alt": T("The learning home screen", "صفحهٔ خانهٔ یادگیری"),
        },
        {
            "title": T("Practise the skill", "مهارت را تمرین کنید"),
            "text": T(
                "Grammar, reading, listening and five drills — every one of them ends in something you do, not "
                "something you scroll past.",
                "دستور زبان، خواندن، شنیدن و پنج تمرین — هر یک به کاری می‌رسد که انجام می‌دهید، نه چیزی که از "
                "کنارش رد می‌شوید.",
            ),
            "src": "grammar.png",
            "alt": T("The grammar lessons screen", "صفحهٔ درس‌های دستور زبان"),
        },
        {
            "title": T("Let it come back", "بگذارید بازگردد"),
            "text": T(
                "What you meet returns on a spaced schedule, and the Friday quiz reviews the week that closed.",
                "آنچه می‌بینید بر پایهٔ فاصله بازمی‌گردد و آزمون جمعه هفتهٔ گذشته را مرور می‌کند.",
            ),
            "src": "vocabulary.png",
            "alt": T("The vocabulary collections screen", "صفحهٔ مجموعه‌های واژگان"),
        },
    ],
}

# ------------------------------------------------------------------- bento grid
BENTO = {
    "eyebrow": T("Capabilities", "توانمندی‌ها"),
    "heading": T("What is inside, today", "آنچه امروز درون برنامه است"),
    "lede": T(
        "Named as they are implemented — nothing here waits on a future release.",
        "همان‌گونه که پیاده شده‌اند — هیچ‌چیز اینجا منتظر نسخهٔ آینده نیست.",
    ),
    "cards": [
        {
            "id": "path",
            "span": "7",
            "icon": "route",
            "tone": "steel",
            "title": T("One path, seven levels", "یک مسیر، هفت سطح"),
            "text": T(
                "216 lessons and 749 exercises from Pre-A1 to C2, each level closed by a final paper.",
                "۲۱۶ درس و ۷۴۹ تمرین از Pre-A1 تا C2، هر سطح با یک آزمون پایانی.",
            ),
            "shot": "today.png",
            "alt": T("The learning home screen", "صفحهٔ خانهٔ یادگیری"),
            "href": "features",
            "anchor": "structure",
            "link": T("See the structure", "ساختار را ببینید"),
        },
        {
            "id": "kids",
            "span": "5",
            "icon": "spark",
            "tone": "rose",
            "title": T("Fluentify Kids", "Fluentify Kids"),
            "text": T(
                "Words, short stories and listening for a first English, on the same account and with its own "
                "warmer interface.",
                "واژه، داستان کوتاه و شنیدن برای نخستین انگلیسی، با همان حساب و رابط گرم‌تر خودش.",
            ),
            "shot": "kids-today.png",
            "alt": T("The Kids home screen", "صفحهٔ خانهٔ کودکان"),
            "href": "features",
            "anchor": "kids",
            "link": T("What changes for kids", "برای کودکان چه فرق می‌کند"),
        },
        {
            "id": "words",
            "span": "3",
            "icon": "book",
            "tone": "",
            "title": T("2,314 chosen words", "۲٬۳۱۴ واژهٔ گزیده"),
            "text": T(
                "In 64 domains, each with a Persian meaning and an example — not a list to scroll.",
                "در ۶۴ حوزه، هر یک با معنی فارسی و یک مثال — نه فهرستی برای رد کردن.",
            ),
        },
        {
            "id": "dictionary",
            "span": "3",
            "icon": "layers",
            "tone": "steel",
            "title": T("70,392 entries", "۷۰٬۳۹۲ مدخل"),
            "text": T(
                "Definitions, Persian meanings, IPA, inflections, synonyms and examples, offline.",
                "تعریف، معنی فارسی، آوانگاری، شکل‌های صرفی، مترادف و مثال، آفلاین.",
            ),
        },
        {
            "id": "grammar",
            "span": "3",
            "icon": "target",
            "tone": "mint",
            "title": T("48 grammar lessons", "۴۸ درس دستور زبان"),
            "text": T(
                "A1 to C2, six practice questions each, then a 20-question exam as the gate.",
                "از A1 تا C2، شش پرسش تمرینی در هر درس و سپس آزمون ۲۰ پرسشی به‌عنوان دروازه.",
            ),
        },
        {
            "id": "offline",
            "span": "3",
            "icon": "offline",
            "tone": "",
            "title": T("No connection needed", "بی‌نیاز از اینترنت"),
            "text": T(
                "Lessons, dictionary and chat knowledge ship with the app; speech uses the device's own engine.",
                "درس‌ها، واژه‌نامه و دانش گفت‌وگو همراه برنامه می‌آیند؛ گفتار با موتور خود دستگاه اجرا می‌شود.",
            ),
        },
    ],
}

# --------------------------------------------------------------------- evidence
EVIDENCE = {
    "eyebrow": T("Transparency", "شفافیت"),
    "heading": T("What this page can prove", "این صفحه چه چیزی را می‌تواند اثبات کند"),
    "lede": T(
        "Fluentify is an emerging product. There are no user counts or ratings to quote, so this page shows "
        "what can be checked instead.",
        "Fluentify محصولی در آغاز راه است. شمار کاربر یا امتیازی برای نقل کردن وجود ندارد، پس این صفحه "
        "همان چیزی را نشان می‌دهد که می‌توان بررسی کرد.",
    ),
    "items": [
        {
            "icon": "grid",
            "title": T("Real screens, not mockups", "تصویر واقعی، نه ماکت"),
            "text": T(
                "Every screenshot was captured from the running app on 28 November 2026.",
                "هر تصویر در ۲۸ نوامبر ۲۰۲۶ از برنامهٔ در حال اجرا گرفته شده است.",
            ),
        },
        {
            "icon": "route",
            "title": T("An open roadmap", "نقشهٔ راه آشکار"),
            "text": T(
                "Completed, in-progress and planned work is published together, with no launch dates attached.",
                "کارهای انجام‌شده، در جریان و برنامه‌ریزی‌شده با هم منتشر می‌شوند، بدون تاریخ انتشار.",
            ),
        },
        {
            "icon": "phone",
            "title": T("Platforms stated exactly", "پلتفرم‌ها، دقیق"),
            "text": T(
                "Android 7 and newer as a sideloaded APK; the desktop build runs on Python 3.9 or newer.",
                "اندروید ۷ و بالاتر به‌صورت APK نصب دستی؛ نسخهٔ رایانه با پایتون ۳٫۹ یا بالاتر.",
            ),
        },
        {
            "icon": "measure",
            "title": T("No invented prices", "بی‌قیمت ساختگی"),
            "text": T(
                "Free today, with no paid tier approved — and nothing on this site can take a payment.",
                "امروز رایگان، بی‌طرح پولی تصویب‌شده — و هیچ‌جای این سایت پرداختی نمی‌گیرد.",
            ),
        },
    ],
}
