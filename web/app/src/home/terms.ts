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
  dashboard: {
    en: 'your dashboard', fa: 'داشبورد شما',
  },
  today: {
    en: 'Today’s English', fa: 'انگلیسی امروز',
    hint: 'واژه، عبارت و گفت‌وگوی امروز. هر تیک هم در فهرست مرور ثبت می‌شود.',
  },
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

  /* ---- the three insights --------------------------------------------- */
  'insight.week': {
    en: 'This week', fa: 'این هفته',
    hint: 'کاری که این هفته بیشتر از همه انجام داده‌اید.',
  },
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
  'skill.pronunciation': { en: 'Pronunciation', fa: 'تلفظ' },

  /* ---- the quick actions --------------------------------------------- */
  'quick.grammar': { en: 'Grammar', fa: 'گرامر' },
  'quick.vocabulary': { en: 'Vocabulary', fa: 'واژگان' },
  'quick.listening': { en: 'Listening', fa: 'شنیداری' },
  'quick.stories': { en: 'Stories', fa: 'داستان‌ها' },
  'quick.sounds': { en: 'Sounds', fa: 'تلفظ' },
  'quick.sentences': { en: 'Say it', fa: 'جمله‌های کاربردی' },
  'quick.path': { en: 'Learning path', fa: 'مسیر یادگیری' },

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

  /* ---- the hero ------------------------------------------------------- */
  'hero.assessed': { en: 'assessed', fa: 'سنجیده‌شده' },
  'hero.level': { en: 'assessed level', fa: 'سطح سنجیده‌شده' },
  'hero.noLevel': { en: 'No level yet', fa: 'هنوز سطحی ثبت نشده' },
};
export const SECTION_FA: Record<string, string> = {
  gpanel: 'گرامر',
  vpanel: 'واژگان',
  rdpanel: 'خواندن',
  lpanel: 'شنیداری',
  dpanel: 'انگلیسی امروز',
  stpanel: 'داستان‌ها',
  fpanel: 'جمله‌ها',
  phpanel: 'تلفظ',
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
  pronunciation: 'این درس تمرین تلفظ است و سطح CEFR نمی‌دهد.',
  'starting point': 'برای شروع، اول سطح خودتان را بسنجید؛ پنج دقیقه وقت می‌برد.',
  'your course': 'هیچ مهارتی عقب نیست؛ درس بعدی مسیر را ادامه بدهید.',
  'next step': 'یک درس کوتاه در سطح شما که هنوز کامل نشده است.',
  today: 'یک واژه، یک عبارت و یک گفت‌وگوی کوتاه، همه در سطح امروز شما.',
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
