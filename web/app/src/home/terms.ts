/* ---- the Home dictionary, in TypeScript --------------------------------
 * One term, one Persian, in one place. Every card title, glance label, skill
 * name, insight heading, action and study-plan string on the adults Home page
 * comes from here. Copied verbatim from web/home.terms.js; the tier rules are
 * unchanged: full (A1-A2), balanced (B1-B2 and no assessment yet), light (C1-C2).
 */

export type HomeTier = 'full' | 'balanced' | 'light';

export interface HomeTerm {
  en: string;
  fa: string;
  hint?: string;
  always?: boolean;
}

export type HomeTermsTable = Record<string, HomeTerm>;

export const T: HomeTermsTable = {
  /* ---- page and section titles ---------------------------------------- */
  week: {
    en: 'This week', fa: 'این هفته',
    hint: 'فعالیت هفت روز گذشته و هدف هفتگی شما.',
  },
  skills: {
    en: 'Skill map', fa: 'نقشهٔ مهارت‌ها', always: true,
    hint: 'سطح هر مهارت از پاسخ‌های سنجش خودش می‌آید. نوشتن و گفتار تمرین‌اند، نه سطح CEFR.',
  },
  review: {
    en: 'Review queue', fa: 'صف مرور',
    hint: 'واژه‌هایی که ذخیره کرده‌اید. وقتی موعد مرورشان برسد، اینجا می‌آیند.',
  },
  continue: {
    en: 'Continue learning', fa: 'ادامهٔ یادگیری',
    hint: 'درس بعدی مسیر یادگیری شما، از همان‌جایی که مانده‌اید.',
  },
  milestones: {
    en: 'Milestones', fa: 'دستاوردها',
    hint: 'از کارهای واقعی که کامل کرده‌اید ساخته می‌شود، نه از زمان سپری‌شده.',
  },
  plan: {
    en: 'Study plan', fa: 'برنامهٔ مطالعه', always: true,
    hint: 'از نتیجهٔ سنجش سطح ساخته می‌شود و می‌گوید از کدام بخش شروع کنید.',
  },

  /* ---- the glance strip ----------------------------------------------- */
  level: {
    en: 'Level', fa: 'سطح',
    hint: 'آخرین سطح CEFR که سنجش به شما داده است.',
  },
  streak: {
    en: 'Streak', fa: 'روزهای پیاپی', always: true,
    hint: 'روزهایی که پشت سر هم کاری انجام داده‌اید. امروز بدون فعالیت، زنجیره را نمی‌شکند.',
  },

  /* ---- the two insights -------------------------------------------------- */
  'insight.balance': {
    en: 'Balance', fa: 'توازن مهارت‌ها',
    hint: 'آیا این هفته به همهٔ مهارت‌ها پرداخته‌اید یا نه.',
  },
  'insight.evidence': {
    en: 'Evidence', fa: 'شواهد',
    hint: 'آنچه سنجش‌ها و تمرین‌های واقعی دربارهٔ سطح شما نشان می‌دهند.',
  },

  /* ---- the six skills ------------------------------------------------ */
  'skill.grammar': { en: 'Grammar', fa: 'گرامر' },
  'skill.vocabulary': { en: 'Vocabulary', fa: 'واژگان' },
  'skill.reading': { en: 'Reading', fa: 'خواندن' },
  'skill.listening': { en: 'Listening', fa: 'شنیداری' },
  'skill.writing': { en: 'Writing', fa: 'نوشتن' },
  'skill.speaking': { en: 'Speaking', fa: 'گفتاری' },

  /* ---- the study-plan overlay ---------------------------------------- */
  'plan.title': { en: 'Personalized Study Plan', fa: 'برنامهٔ مطالعهٔ اختصاصی' },
  'plan.provisional': { en: 'Provisional Plan', fa: 'برنامهٔ موقت' },
  'plan.from': { en: 'from your level check', fa: 'از نتیجهٔ سنجش سطح' },
  'plan.start': { en: 'Start Learning', fa: 'شروع یادگیری' },
  'plan.resume': { en: 'Continue Assessment', fa: 'ادامهٔ سنجش' },
  'plan.take': { en: 'Take Level Assessment', fa: 'سنجش سطح' },
  'plan.empty': {
    en: 'The level check is what a plan of your own is built from.',
    fa: 'برنامهٔ اختصاصی از نتیجهٔ سنجش سطح ساخته می‌شود.',
  },


  /* ---- long Home notes (Persian counterparts, shown at every tier) ---- */
  'note.weekly': {
    en: 'Weekly review', fa: 'مرور هفتگی: {n} مورد از {m} مورد آموخته‌شده انتخاب شده است. برای شروع مرور، پنج مورد لازم است.', always: true,
  },
  'note.weeklyDone': {
    en: 'Review complete', fa: 'مرور این هفته کامل است: {r} پاسخ درست از {t}.', always: true,
  },
  'note.weeklyOpen': {
    en: 'Review open', fa: 'مرور این هفته باز است.', always: true,
  },
  'note.weeklyFriday': {
    en: 'Weekly review opens Friday', fa: 'مرور هفتگی جمعه ساعت ۹ صبح باز می‌شود.', always: true,
  },
  'note.goalDone': {
    en: 'Goal reached', fa: 'هدف امروز کامل شده است.', always: true,
  },
  'note.goalLeft': {
    en: 'Still to go', fa: '{n} دقیقه تا هدف امروز مانده است.', always: true,
  },
  'note.skillsFooter': {
    en: 'Skill bands', fa: 'سطح هر مهارت از پاسخ‌های همان سنجش می‌آید. نوشتن با معیار سنجیده می‌شود و گفتار تمرین است، نه سطح CEFR.', always: true,
  },
  'note.skillNotAsked': { en: 'Not asked', fa: 'در آخرین سنجش پرسیده نشد.', always: true },
  'note.skillAsked': { en: 'Asked', fa: '{share}% از بانک · {n} پرسش پرسیده شد.', always: true },
  'note.skillUnsettled': { en: 'Band not settled', fa: '{n} پاسخ داده شد · سطح هنوز مشخص نیست.', always: true },
  'note.skillWritten': { en: 'Written tasks', fa: 'با معیار سنجیده شد · {n} تکلیف نوشتاری.', always: true },
  'note.skillNoWritten': { en: 'No written task', fa: 'در آخرین سنجش تکلیف نوشتاری نبود.', always: true },
  'note.skillSpoken': { en: 'Spoken tasks', fa: '{n} تکلیف گفتاری با خودارزیابی انجام شد.', always: true },
  'note.skillNoSpoken': { en: 'Not assessed', fa: 'سنجیده نشد · فقط خودارزیابی.', always: true },
  'note.balanceMissing': {
    en: 'Skills untouched', fa: 'این هفته در {list} درسِ با تاریخ ثبت نشد.', always: true,
  },
  'note.balanceAll': {
    en: 'All skills touched', fa: 'هر پنج مهارت اصلی این هفته دست‌کم یک درس با تاریخ دارد.', always: true,
  },
  'note.evidence': {
    en: 'Assessed points', fa: '{n} مهارت سنجیده شد · {r} پاسخ درست از {t} پاسخِ ماشینی.', always: true,
  },
  'note.recGrammar': {
    en: 'Grammar next', fa: 'در آخرین سنجش، گرامر در سطح {band} بود ({share}% از بانک). این درس هم‌سطح یا پایین‌تر از سطح شماست؛ قدم بعدی است، نه پرش.', always: true,
  },
  'note.recVocab': {
    en: 'Vocabulary next', fa: 'واژگان در آخرین سنجش پایین‌ترین بخش بود. واژه‌ها بر اساس سطح گروه‌بندی می‌شوند و آن‌هایی که ذخیره می‌کنید در مرور می‌مانند.', always: true,
  },
  'note.recReading': {
    en: 'Reading next', fa: 'خواندن در آخرین سنجش {band} بود. این داستان نزدیک‌ترین سطح به شماست و سه مجموعه پرسش دارد.', always: true,
  },
  'note.recListening': {
    en: 'Listening next', fa: 'شنیدن در آخرین سنجش پایین‌ترین بخش بود ({share}% از بانک). این تمرین با مکالمه‌های واقعی در سطح شما شروع می‌شود.', always: true,
  },
  'note.recWriting': {
    en: 'Writing next', fa: 'نوشتن با معیار در سطح {band} سنجیده شد. این درس تمرین نوشتاری دارد؛ تنها تمرینی که شاهد نوشتاری می‌سازد.', always: true,
  },
  'note.recCourse': {
    en: 'Course next', fa: 'هیچ بخشی به‌وضوح عقب نیست. در سطح {band} ادامه بدهید؛ درس بعدیِ ردشده در مسیر شماست.', always: true,
  },
  'note.recStep': {
    en: 'Next step', fa: 'یک درس کوتاه در سطح شما که هنوز کامل نشده است.', always: true,
  },
  'note.recReady': {
    en: 'Ready', fa: 'هنوز درسِ دامنه‌ای آماده نیست. سنجش سطح، شما را در جای درست می‌گذارد و مسیر را باز می‌کند.', always: true,
  },

  /* ---- the hero ------------------------------------------------------- */
  'hero.assessed': { en: 'assessed', fa: 'سنجیده‌شده' },
  'hero.level': { en: 'assessed level', fa: 'سطح سنجیده‌شده' },
};
export const SECTION_FA: Record<string, string> = {
  gpanel: 'گرامر',
  vpanel: 'واژگان',
  rdpanel: 'خواندن',
  lpanel: 'شنیداری',
  dpanel: 'انگلیسی امروز',
  stpanel: 'داستان‌ها',
  fpanel: 'جمله‌ها',
  bpanel: 'کتاب‌ها',
  pathpanel: 'مسیر یادگیری',
  lvlpanel: 'سنجش سطح',
  rpanel: 'مرور',
};
export const WHY_FA: Record<string, string> = {
  grammar: 'این درس در سطح شما یا پایین‌تر از آن است، پس قدم بعدی است نه پرش.',
  vocabulary: 'واژه‌ها پایین‌ترین مهارت شما بودند؛ همین تمرین آن را می‌سازد.',
  reading: 'این داستان نزدیک‌ترین سطح به شما را دارد و پرسش هم دارد.',
  listening: 'شنیدن ضعیف‌ترین مهارت شما بود؛ این تمرین از همان سطح شروع می‌کند.',
  writing: 'نوشتن با معیار سنجیده شده است؛ این درس تمرین نوشتن دارد.',
  'starting point': 'برای شروع، اول سطح خودتان را بسنجید؛ پنج دقیقه وقت می‌برد.',
  'your course': 'هیچ مهارتی عقب نیست؛ درس بعدی مسیر را ادامه بدهید.',
  'next step': 'یک درس کوتاه در سطح شما که هنوز کامل نشده است.',
};
const ORDER: Record<string, number> = {PRE: 0, A1: 1, A2: 2, B1: 3, B2: 4, C1: 5, C2: 6};

/** How much Persian this learner needs. Not a language test: a lookup. */
export function tierFor(band: string | null | undefined): HomeTier {
  const b = String(band == null ? '' : band).toUpperCase();
  if (!(b in ORDER)) return 'balanced';
  if ((ORDER[b] ?? 99) <= (ORDER['A2'] ?? 2)) return 'full';
  if ((ORDER[b] ?? 99) <= (ORDER['B2'] ?? 4)) return 'balanced';
  return 'light';
}

export function getTerm(key: string): HomeTerm {
  return T[key] || {en: String(key || ''), fa: ''};
}

/** The Persian equivalent to print under this term, or '' for none. */
export function faFor(key: string, tier: HomeTier): string {
  const term = getTerm(key);
  if (!term.fa) return '';
  if (tier === 'light') return term.always ? term.fa : '';
  return term.fa;
}

/** The one-line explanation the ? control shows, or '' for none. */
export function hintFor(key: string, tier: HomeTier): string {
  const term = getTerm(key);
  if (!term.hint) return '';
  if (tier === 'light') return term.always ? term.hint : '';
  return term.hint;
}

/** The Persian for a section id the study plan lists. */
export function sectionFa(id: string): string {
  return SECTION_FA[id] || '';
}

/** The Persian for a recommendation's skill label. */
export function whyFa(skill: string | null | undefined): string {
  return WHY_FA[String(skill || '').toLowerCase()] || '';
}

export const HomeTerms = {get: getTerm, faFor, hintFor, tierFor, sectionFa, whyFa, SECTION_FA, WHY_FA, T};
