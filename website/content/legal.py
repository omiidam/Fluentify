"""Privacy policy and terms — written from what this website actually does.

Both documents are drafts: the sections that need an owner decision (a contact
mailbox, a jurisdiction, a payment provider) say so in the text rather than
being filled with a plausible invention. Update `REVIEWED` when the text is
approved.
"""

from __future__ import annotations

from .site import T

REVIEWED = T("November 2026 · draft for review", "نوامبر ۲۰۲۶ · پیش‌نویس برای بازبینی")

PRIVACY_INTRO = T(
    "This policy covers the Fluentify website. The Fluentify application is a separate product and keeps its "
    "data on the device it runs on; this page explains both, because they are often confused.",
    "این سیاست وب‌سایت Fluentify را پوشش می‌دهد. برنامهٔ Fluentify محصولی جداست و داده‌هایش را روی همان "
    "دستگاهی نگه می‌دارد که اجرا می‌شود؛ این صفحه هر دو را توضیح می‌دهد، چون اغلب با هم اشتباه می‌شوند.",
)

PRIVACY = [
    {
        "id": "short",
        "title": T("The short version", "خلاصه"),
        "body": [
            T(
                "This website has no server database and no analytics. It sets no tracking cookies and loads no "
                "third-party scripts or fonts. A website account you create is stored in this browser's local "
                "storage, on your device, and is not transmitted anywhere.",
                "این وب‌سایت پایگاه دادهٔ سروری و تحلیل ندارد. هیچ کوکی ردیابی نمی‌گذارد و هیچ اسکریپت یا فونت "
                "شخص ثالثی بارگذاری نمی‌کند. حسابی که در وب‌سایت می‌سازید در حافظهٔ محلی همین مرورگر روی دستگاه "
                "شما نگه داشته می‌شود و جایی فرستاده نمی‌شود.",
            ),
            T(
                "The application stores its own account and all learning progress on the device, under "
                "fluentify.* keys, and never uploads it.",
                "برنامه حساب خودش و تمام پیشرفت یادگیری را روی دستگاه، زیر کلیدهای fluentify.*، نگه می‌دارد و "
                "هرگز آن را بارگذاری نمی‌کند.",
            ),
        ],
    },
    {
        "id": "website-data",
        "title": T("What the website stores, and where", "وب‌سایت چه چیزی و کجا نگه می‌دارد"),
        "body": [
            T(
                "Creating an account stores these fields in your browser's local storage: the full name you type, "
                "your username, your email address, your age (used only to choose the Kids or Adults experience), "
                "a random salt, and a PBKDF2-SHA256 hash of your password at 150,000 iterations. The password "
                "itself is never stored, here or anywhere else.",
                "ساخت حساب این فیلدها را در حافظهٔ محلی مرورگر شما نگه می‌دارد: نامی که می‌نویسید، نام کاربری، "
                "نشانی ایمیل، سن (فقط برای انتخاب تجربهٔ کودکان یا بزرگسالان)، یک salt تصادفی، و هش PBKDF2-SHA256 "
                "از گذرواژه با ۱۵۰٬۰۰۰ دور. خود گذرواژه هرگز ذخیره نمی‌شود، نه اینجا و نه جای دیگر.",
            ),
            T(
                "A signed-in session records the username and the last time the session was used, and expires seven "
                "days after that time — the same rule the app uses. The language you pick is remembered in one "
                "storage key. That is the whole list.",
                "نشستِ واردشده نام کاربری و آخرین زمان استفاده را ثبت می‌کند و هفت روز پس از آن منقضی می‌شود — همان "
                "قاعدهٔ برنامه. زبانی که انتخاب می‌کنید در یک کلید ذخیره می‌شود. فهرست همین است.",
            ),
        ],
    },
    {
        "id": "no-server",
        "title": T("What leaves your device", "چه چیزی از دستگاه شما خارج می‌شود"),
        "body": [
            T(
                "Nothing that this website's own code sends. There is no account API, no analytics endpoint, no "
                "error reporter and no advertising pixel. The site's pages, stylesheet, fonts and screenshots are "
                "served from the same origin as the page you are reading.",
                "هیچ چیز از سوی کد خود این وب‌سایت. هیچ API حساب، هیچ نقطهٔ تحلیل، هیچ گزارش خطا و هیچ پیکسل "
                "تبلیغاتی وجود ندارد. صفحه‌ها، شیوه‌نامه، فونت‌ها و تصاویر از همان مبدأیی می‌آیند که صفحهٔ در حال "
                "خواندن از آن آمده است.",
            ),
            T(
                "If you follow a link to another site — the project's GitHub repository, for example — that site's "
                "own policy applies from the moment you arrive.",
                "اگر پیوندی به سایت دیگری را دنبال کنید — مثلاً مخزن GitHub پروژه — از لحظهٔ ورود، سیاست خود آن "
                "سایت اعمال می‌شود.",
            ),
        ],
    },
    {
        "id": "children",
        "title": T("Children", "کودکان"),
        "body": [
            T(
                "Fluentify Kids is part of the application. The website applies the same age rule as the app — "
                "under 15 is the Kids experience — and asks for a guardian's confirmation before it creates an "
                "account for a child. A child's account stores the same fields as any other; no additional "
                "information is collected, and no child's data is sent anywhere.",
                "Fluentify Kids بخشی از برنامه است. وب‌سایت همان قاعدهٔ سنی برنامه را دارد — زیر ۱۵ سال تجربهٔ "
                "کودکان — و پیش از ساخت حساب برای کودک، تأیید سرپرست را می‌خواهد. حساب کودک همان فیلدهای هر حساب "
                "دیگری را نگه می‌دارد؛ اطلاعات بیشتری جمع نمی‌شود و دادهٔ هیچ کودکی جایی فرستاده نمی‌شود.",
            ),
            T(
                "A guardian can delete a child's website account from the account area at any time, which removes "
                "the stored record from that browser.",
                "سرپرست هر زمان می‌تواند حساب کودک را از بخش حساب حذف کند؛ این کار سابقهٔ ذخیره‌شده را از آن "
                "مرورگر پاک می‌کند.",
            ),
        ],
    },
    {
        "id": "payments",
        "title": T("Payments", "پرداخت‌ها"),
        "body": [
            T(
                "There are no paid plans and no checkout on this site today, so no payment information is requested "
                "or processed. No card details are ever stored by Fluentify, and the website is not built to "
                "accept them. If a payment provider is integrated later, this policy will be updated before any "
                "payment can be taken, and card data will be handled entirely by that provider.",
                "امروز هیچ طرح پولی و هیچ پرداختی در این سایت وجود ندارد، پس هیچ اطلاعات پرداختی درخواست یا پردازش "
                "نمی‌شود. Fluentify هرگز اطلاعات کارت را ذخیره نمی‌کند و این وب‌سایت برای پذیرش آن ساخته نشده است. "
                "اگر بعداً درگاه پرداختی افزوده شود، این سیاست پیش از هر پرداختی به‌روزرسانی می‌شود و دادهٔ کارت "
                "به‌طور کامل توسط همان درگاه مدیریت خواهد شد.",
            )
        ],
    },
    {
        "id": "security",
        "title": T("How the account is protected", "حساب چگونه محافظت می‌شود"),
        "body": [
            T(
                "Passwords are stretched with PBKDF2-SHA256 and a fresh 16-byte salt, using the browser's own "
                "cryptography. Because the record lives in your browser, anyone with access to this browser "
                "profile can reach it — treat a shared computer as shared. Signing out ends the session; deleting "
                "the account removes the record.",
                "گذرواژه‌ها با PBKDF2-SHA256 و یک salt تازهٔ ۱۶ بایتی و با رمزنگاری خود مرورگر کشیده می‌شوند. چون "
                "سابقه در مرورگر شما زندگی می‌کند، هر کسی که به این نمایهٔ مرورگر دسترسی داشته باشد می‌تواند به آن "
                "برسد — رایانهٔ مشترک را مشترک بدانید. خروج نشست را می‌بندد؛ حذف حساب سابقه را پاک می‌کند.",
            ),
            T(
                "The website is served over HTTPS in deployment. It does not load third-party code, so there is no "
                "third-party script with access to the stored record.",
                "وب‌سایت در استقرار روی HTTPS سرو می‌شود. کد شخص ثالث بارگذاری نمی‌کند، پس هیچ اسکریپت بیگانه‌ای به "
                "سابقهٔ ذخیره‌شده دسترسی ندارد.",
            ),
        ],
    },
    {
        "id": "rights",
        "title": T("Your choices", "انتخاب‌های شما"),
        "body": [
            T(
                "You can edit your profile, change your password, sign out or delete your account from the account "
                "area. Clearing this site's data in your browser has the same effect as deleting the account.",
                "می‌توانید از بخش حساب نمایه را ویرایش کنید، گذرواژه را عوض کنید، خارج شوید یا حساب را حذف کنید. "
                "پاک کردن داده‌های این سایت در مرورگر همان اثر حذف حساب را دارد.",
            ),
            T(
                "There is no mailing address for this project yet — the owner must supply one before the site is "
                "used commercially. Until then, questions about this policy can be raised on the project's issue "
                "tracker.",
                "هنوز نشانی ایمیلی برای این پروژه وجود ندارد — مالک باید پیش از استفادهٔ تجاری از سایت آن را تعیین "
                "کند. تا آن زمان، پرسش‌های مربوط به این سیاست را می‌توان در بخش ISSUE پروژه مطرح کرد.",
            ),
        ],
    },
    {
        "id": "changes",
        "title": T("Changes to this policy", "تغییرات این سیاست"),
        "body": [
            T(
                "When the site starts doing something new — sending email, taking a payment, storing data on a "
                "server — this page will be updated first, with a new review date, and the change will be "
                "described plainly rather than buried.",
                "وقتی سایت کار تازه‌ای آغاز کند — ارسال ایمیل، دریافت پرداخت، ذخیرهٔ داده روی سرور — این صفحه نخست "
                "به‌روزرسانی می‌شود، با تاریخ بازبینی تازه، و تغییر روشن گفته می‌شود، نه پنهان.",
            )
        ],
    },
    {
        "id": "responsible",
        "title": T("Who is responsible", "چه کسی مسئول است"),
        "body": [
            T(
                "Fluentify is an independent project, not a registered company, and no postal address or "
                "data-protection officer has been appointed or published. That is stated here rather than "
                "replaced with a plausible-looking entity. Until a legal entity exists, questions about this "
                "policy go through the project's public issue tracker.",
                "Fluentify پروژه‌ای مستقل است، نه شرکتی ثبت‌شده، و هیچ نشانی پستی یا مسئول حفاظت از داده‌ای "
                "تعیین یا منتشر نشده. این را همین‌جا می‌گوییم، نه اینکه با نهادی شبیه‌به‌واقع جایگزینش کنیم. "
                "تا وجود یک نهاد حقوقی، پرسش‌های این سیاست از بخش ISSUE عمومی پروژه پیگیری می‌شود.",
            ),
        ],
    },
    {
        "id": "retention",
        "title": T("How long information is kept", "اطلاعات چه مدت نگه داشته می‌شود"),
        "body": [
            T(
                "A website account stays in this browser until you delete it from the account page, clear the "
                "site's data, or the browser removes it. A recovery ticket lasts fifteen minutes and is then "
                "discarded. There is no server copy with a separate retention period, because there is no "
                "server copy.",
                "حساب وب‌سایت تا زمانی در همین مرورگر می‌ماند که آن را از صفحهٔ حساب پاک کنید، دادهٔ سایت را "
                "پاک کنید، یا مرورگر آن را بردارد. بلیت بازیابی پانزده دقیقه می‌ماند و سپس دور ریخته می‌شود. "
                "هیچ نسخهٔ سروری با دورهٔ نگهداری جداگانه وجود ندارد، چون نسخهٔ سروری وجود ندارد.",
            ),
        ],
    },
    {
        "id": "processors",
        "title": T("Third parties and transfers", "شخص ثالث و انتقال داده"),
        "body": [
            T(
                "This site embeds no third-party scripts, fonts, analytics or payment SDKs, so no processor "
                "receives data from it. Links to GitHub open a different service under its own policy, and "
                "following one is a choice made outside this site.",
                "این سایت هیچ اسکریپت، فونت، تحلیل یا کیت پرداخت شخص ثالثی را جاسازی نمی‌کند، پس هیچ "
                "پردازشگری از آن داده دریافت نمی‌کند. پیوندهای GitHub سرویس دیگری را با سیاست خودش باز "
                "می‌کنند و دنبال کردن آن انتخابی بیرون از این سایت است.",
            ),
            T(
                "Because no personal data leaves the device, there is no international transfer to describe.",
                "چون هیچ دادهٔ شخصی از دستگاه خارج نمی‌شود، انتقال بین‌المللی وجود ندارد که توصیف شود.",
            ),
        ],
    },
]

TERMS_INTRO = T(
    "These terms cover the Fluentify website. The Fluentify application is distributed separately and has its "
    "own behaviour: it runs offline, keeps its data on the device, and is not operated through this site.",
    "این شرایط وب‌سایت Fluentify را پوشش می‌دهد. برنامهٔ Fluentify جداگانه توزیع می‌شود و رفتار خودش را دارد: "
    "آفلاین کار می‌کند، داده‌هایش را روی دستگاه نگه می‌دارد و از طریق این سایت اداره نمی‌شود.",
)

TERMS = [
    {
        "id": "service",
        "title": T("What this website is", "این وب‌سایت چیست"),
        "body": [
            T(
                "The website describes Fluentify, publishes its development roadmap, explains its plans, and "
                "provides a website account area. It is not a learning product: no lesson, vocabulary list, "
                "exercise or other learning material is delivered through this site. Lessons live in the app.",
                "وب‌سایت Fluentify را معرفی می‌کند، نقشهٔ راه توسعه را منتشر می‌کند، طرح‌ها را توضیح می‌دهد و بخش "
                "حساب وب‌سایت را فراهم می‌کند. این یک محصول یادگیری نیست: هیچ درس، فهرست واژه، تمرین یا محتوای "
                "آموزشی دیگری از این سایت ارائه نمی‌شود. درس‌ها در برنامه هستند.",
            )
        ],
    },
    {
        "id": "accounts",
        "title": T("Accounts", "حساب‌ها"),
        "body": [
            T(
                "A website account is created in your browser and belongs to whoever can use that browser profile. "
                "You are responsible for keeping your password to yourself and for signing out on a shared "
                "computer. One account per person; do not create an account on someone else's behalf without "
                "their permission.",
                "حساب وب‌سایت در مرورگر شما ساخته می‌شود و متعلق به کسی است که می‌تواند از آن نمایهٔ مرورگر استفاده "
                "کند. مسئول نگه‌داشتن گذرواژه نزد خودتان و خروج از حساب در رایانهٔ مشترک، خودتان هستید. هر شخص یک "
                "حساب؛ بدون اجازهٔ دیگری برای او حساب نسازید.",
            ),
            T(
                "Children under 15 use the Kids experience, and an account created for a child requires a "
                "guardian's confirmation. The guardian is responsible for that account.",
                "کودکان زیر ۱۵ سال از تجربهٔ کودکان استفاده می‌کنند و حسابی که برای کودک ساخته می‌شود تأیید سرپرست "
                "می‌خواهد. مسئولیت آن حساب با سرپرست است.",
            ),
        ],
    },
    {
        "id": "acceptable",
        "title": T("Acceptable use", "استفادهٔ مجاز"),
        "body": [
            T(
                "Do not attempt to break, overload or probe the site or anyone else's account, do not scrape it, "
                "and do not misrepresent Fluentify or its development status to others. The roadmap and feature "
                "pages state what is finished and what is not; quoting them as a promise of something else is "
                "not permitted.",
                "نکوشید سایت یا حساب دیگری را بشکنید، تحت فشار بگذارید یا بسنجید؛ آن را به‌صورت انبوه استخراج "
                "نکنید؛ و Fluentify یا وضعیت توسعهٔ آن را برای دیگران وارونه نشان ندهید. نقشهٔ راه و صفحه‌های "
                "امکانات می‌گویند چه چیزی تمام شده و چه چیزی نه؛ نقل آن‌ها به‌عنوان وعدهٔ چیز دیگری مجاز نیست.",
            )
        ],
    },
    {
        "id": "plans",
        "title": T("Plans and payment", "طرح‌ها و پرداخت"),
        "body": [
            T(
                "No paid plan is offered and no payment can be made through this site. The pricing page presents "
                "the free product and, separately and clearly labelled, plans that are not for sale. If paid "
                "plans are introduced, the prices, billing period, renewal and cancellation terms will be "
                "published before checkout opens, and no payment will be taken without them.",
                "هیچ طرح پولی ارائه نمی‌شود و هیچ پرداختی از این سایت انجام نمی‌شود. صفحهٔ قیمت‌ها محصول رایگان و، "
                "جدا و با برچسب روشن، طرح‌هایی که فروشی نیستند را نشان می‌دهد. اگر طرح‌های پولی معرفی شوند، قیمت، "
                "دورهٔ صورت‌حساب، تمدید و شرایط لغو پیش از باز شدن پرداخت منتشر می‌شود و بدون آن‌ها هیچ پرداختی "
                "گرفته نمی‌شود.",
            )
        ],
    },
    {
        "id": "availability",
        "title": T("Availability and changes", "دسترس‌پذیری و تغییرات"),
        "body": [
            T(
                "The site is provided as it is. Pages, features and the account area may change while the product "
                "is in development, and a development build may be replaced. The roadmap is a statement of intent, "
                "not a schedule.",
                "سایت همان‌گونه که هست ارائه می‌شود. صفحه‌ها، امکانات و بخش حساب ممکن است در جریان توسعه تغییر کنند و "
                "نسخهٔ در حال توسعه جایگزین شود. نقشهٔ راه بیان نیت است، نه تقویم.",
            )
        ],
    },
    {
        "id": "content",
        "title": T("Content and ownership", "محتوا و مالکیت"),
        "body": [
            T(
                "The Fluentify name, mascot and interface belong to the project. The dictionary data used inside "
                "the app comes from sources with their own licences (OpenJam, MIT; Princeton WordNet, "
                "WordNet licence), recorded in the project's repository. This website does not reproduce the "
                "app's learning content.",
                "نام، شخصیت و رابط Fluentify متعلق به پروژه است. دادهٔ واژه‌نامه که در برنامه به کار می‌رود از "
                "منابعی با پروانهٔ خودشان آمده (OpenJam با MIT؛ WordNet پرینستون با پروانهٔ WordNet) که در مخزن "
                "پروژه ثبت شده‌اند. این وب‌سایت محتوای آموزشی برنامه را بازتولید نمی‌کند.",
            )
        ],
    },
    {
        "id": "liability",
        "title": T("Limitation", "محدودیت مسئولیت"),
        "body": [
            T(
                "The site is provided without warranties of any kind. To the extent the applicable law allows, "
                "the project is not liable for loss arising from use of the website, including loss of a "
                "website account stored in a browser. The app's own data is not affected by anything that "
                "happens to this site.",
                "سایت بدون هیچ‌گونه ضمانتی ارائه می‌شود. تا آنجا که قانون قابل اجرا اجازه دهد، پروژه در برابر زیان "
                "ناشی از استفاده از وب‌سایت، از جمله از دست رفتن حساب ذخیره‌شده در مرورگر، مسئول نیست. دادهٔ خود "
                "برنامه از هر اتفاقی که برای این سایت بیفتد آسیب نمی‌بیند.",
            )
        ],
    },
    {
        "id": "draft",
        "title": T("Before commercial launch", "پیش از آغاز تجاری"),
        "body": [
            T(
                "This is a working draft. A contact mailbox, a governing jurisdiction and a payment provider have "
                "to be chosen by the owner and written into these terms before the site is used commercially. "
                "Until then the terms describe exactly how the site behaves, and nothing more.",
                "این یک پیش‌نویس کاری است. نشانی ایمیل تماس، حوزهٔ قضایی حاکم و درگاه پرداخت باید پیش از استفادهٔ "
                "تجاری از سایت توسط مالک انتخاب و در این شرایط نوشته شوند. تا آن زمان، شرایط دقیقاً رفتار سایت را "
                "توصیف می‌کند و نه بیشتر.",
            )
        ],
    },

    {
        "id": "definitions",
        "title": T("Definitions", "تعاریف"),
        "body": [
            T(
                "\"The website\" means the pages served from this domain, including the account area. \"The "
                "application\" means the Fluentify Android and desktop builds, a separate product. \"Your "
                "account\" means the record this website stores in your browser. \"Content\" means text, "
                "images, screenshots and code published here.",
                "«وب‌سایت» یعنی صفحه‌هایی که از این دامنه ارائه می‌شوند، از جمله بخش حساب. «برنامه» یعنی نسخهٔ "
                "اندروید و رایانهٔ Fluentify، محصولی جدا. «حساب شما» یعنی سابقی که این وب‌سایت در مرورگر شما "
                "نگه می‌دارد. «محتوا» یعنی متن، تصویر، تصاویر برنامه و کدی که اینجا منتشر می‌شود.",
            ),
        ],
    },
    {
        "id": "eligibility",
        "title": T("Eligibility and children", "شرایط و کودکان"),
        "body": [
            T(
                "The website is intended for people who can enter into these terms themselves. Accounts "
                "created by or for a child must be created with a parent or guardian, who accepts these terms "
                "on the child's behalf and is responsible for the account and for what the child does with it.",
                "این وب‌سایت برای کسانی است که خودشان می‌توانند این شرایط را بپذیرند. حسابی که کودک می‌سازد یا "
                "برای کودک ساخته می‌شود باید با حضور والد یا سرپرست ساخته شود؛ او این شرایط را از سوی کودک "
                "می‌پذیرد و مسئول حساب و کارهایی است که کودک با آن می‌کند.",
            ),
            T(
                "The application asks for an age at sign-up and opens Fluentify Kids for under-15s. That is a "
                "product-design boundary, not a verified age check: nothing in an offline app can verify a "
                "document, and this text does not claim otherwise.",
                "برنامه هنگام ثبت‌نام سن می‌پرسد و برای زیر ۱۵ سال Fluentify Kids را باز می‌کند. این یک مرز "
                "طراحی محصول است، نه احراز سن تأییدشده: هیچ برنامهٔ آفلاینی نمی‌تواند مدرک را بررسی کند و این "
                "متن طور دیگری ادعا نمی‌کند.",
            ),
        ],
    },
    {
        "id": "security",
        "title": T("Account security", "امنیت حساب"),
        "body": [
            T(
                "You choose your password and keep it to yourself. The site stores only a salted PBKDF2 hash, "
                "so it cannot tell you what your password is; recovery requires the username and email on the "
                "account, in the same browser. If the browser's storage is cleared, the account is gone, and "
                "no one — including the project — can restore it.",
                "گذرواژه را خودتان انتخاب و نگه می‌دارید. سایت فقط هش PBKDF2 نمک‌دار را ذخیره می‌کند، پس "
                "نمی‌تواند بگوید گذرواژهٔ شما چیست؛ بازیابی به نام کاربری و ایمیل حساب در همان مرورگر نیاز "
                "دارد. اگر حافظهٔ مرورگر پاک شود، حساب از بین می‌رود و هیچ‌کس — از جمله خود پروژه — نمی‌تواند "
                "آن را بازگرداند.",
            ),
        ],
    },
    {
        "id": "termination",
        "title": T("Ending the agreement", "پایان توافق"),
        "body": [
            T(
                "You may stop using the website at any time and delete your account from the account page, "
                "which removes the record from this browser immediately. The project may stop publishing the "
                "website or change it; because accounts are local, no one else needs to close your account "
                "for you.",
                "هر زمان می‌توانید استفاده از وب‌سایت را کنار بگذارید و حساب را از صفحهٔ حساب حذف کنید؛ این کار "
                "سابق را بی‌درنگ از همین مرورگر پاک می‌کند. پروژه می‌تواند انتشار وب‌سایت را متوقف یا آن را "
                "تغییر دهد؛ چون حساب‌ها محلی‌اند، لازم نیست کسی حساب شما را ببندد.",
            ),
        ],
    },
    {
        "id": "law",
        "title": T("Governing law", "قانون حاکم"),
        "body": [
            T(
                "No jurisdiction has been chosen, no operating company has been registered and no dispute "
                "process has been established, so this document does not name one. Naming a court or a country "
                "here would create an obligation the project cannot currently honour. Before any commercial "
                "launch, this section must be completed with advice from a qualified lawyer.",
                "هیچ صلاحیت قضایی انتخاب نشده، هیچ شرکت عملیاتی ثبت نشده و هیچ فرایند حل اختلافی برپا نشده، "
                "پس این سند هیچ‌کدام را نام نمی‌برد. نام بردن یک دادگاه یا کشور در اینجا تعهدی می‌سازد که پروژه "
                "امروز نمی‌تواند به آن عمل کند. پیش از هر آغاز تجاری، این بخش باید با مشورت وکیل واجد شرایط "
                "کامل شود.",
            ),
        ],
    },
    {
        "id": "contact-law",
        "title": T("Contact", "تماس"),
        "body": [
            T(
                "Questions about these terms go to the project's public issue tracker, which is linked from "
                "the contact page. There is no legal notice address yet; when one exists it will be published "
                "here and on the contact page together.",
                "پرسش‌های مربوط به این شرایط به بخش ISSUE عمومی پروژه می‌رود که از صفحهٔ تماس پیوند دارد. هنوز "
                "نشانی ابلاغ رسمی وجود ندارد؛ وقتی وجود داشته باشد، هم‌زمان اینجا و در صفحهٔ تماس منتشر می‌شود.",
            ),
        ],
    },
]
