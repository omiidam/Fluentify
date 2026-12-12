/* ==========================================================================
   HOME — the adult dashboard, and Chat as its own view, in TypeScript
   Every figure is read from a store the learner already writes: the level
   check, path.json progress, story marks,
   accuracy. Nothing here is generated, sampled or inferred from a page view.

   Moved whole from web/home.js (+ web/home.terms.js, web/app/src/home/terms.ts,
   and web/study_plan.js, web/app/src/home/studyPlan.ts). The panel markup, ids,
   classes, CSS and storage keys are unchanged; the page doors arrive through
   HomePorts (web/app/src/home/types.ts), resolved lazily in webapp.py.
   ========================================================================== */
import { HomeTerms, tierFor, faFor as termFaFor, hintFor as termHintFor, type HomeTier } from './terms';
import type { StudyPlan as StudyPlanRecord, StudyPlanApi } from './studyPlan';
import { achievements as badgeList, badgeHTML } from './badges';
import type { HomePorts, GrammarRow, PathSummary, WeeklySummary } from './types';
import type { StoryCatalogRow } from '../reading/types';
import type { MasteryApi } from '../review/mastery';

export interface HomeApi {
  init(): void;
  open(): void;
  openChat(): void;
  refresh(force?: boolean): Promise<HomeData | null>;
  start(rec: Recommendation | null | undefined): void;
  behindGate(up: boolean): void;
}

interface LevelState {
  result: LevelResult | null;
  unusable: boolean;
  history: LevelResult[];
  overall: string | null;
  rank: number;
}

interface LevelResult {
  overall?: string;
  band?: string;
  at?: string;
  right?: number;
  total?: number;
  skills?: Record<string, PlanResultSkill | undefined>;
  practice?: {speaking?: {rated?: number}};
  [name: string]: unknown;
}

interface PlanResultSkill {
  band?: string | null;
  share?: number | null;
  asked?: number;
  marks?: {text?: string}[];
  total?: number;
  [name: string]: unknown;
}

interface SkillRow {
  id: string;
  label: string;
  panel: string;
  band: string | null;
  share: number | null;
  state: string;
  note: string;
  noteFa?: string;
  improved: boolean;
}

type RecAction =
  | {type: 'panel'; panel: string; start?: boolean}
  | {type: 'grammar'; id: string}
  | {type: 'story'; id: string}
  | {type: 'path'};

interface Recommendation {
  skill: string;
  title: string;
  why: string;
  whyFa?: string;
  action: RecAction;
  cta: string;
  meta: string[];
}

interface HomeData {
  path: PathSummary | null;
  level: LevelState;
  skills: SkillRow[];
  rec: Recommendation;
  weekly: WeeklySummary | null;
  mastery: number;
  streak: {current: number; best: number};
  week: WeekStats;
  goal: {minutes: number};
  study: {total: number; today: number; streak: number};
  activity: Set<string>;
  storiesStarted: boolean;
  storiesFinished: boolean;
  levelUp: boolean;
}

interface WeekStats {
  active: number;
  lessons: number;
  keys: string[];
  week: Date[];
}

type PlanHost = HTMLDivElement & {_plan?: StudyPlanRecord | null};

export function createHome(ports: HomePorts, studyPlan: StudyPlanApi, masteryApi: () => MasteryApi | undefined): HomeApi {
  const GOAL_KEY = 'fluentify.home.goal.v1';
  const LEVEL_KEY = 'fluentify.level.v2.result';
  const HISTORY_KEY = 'fluentify.level.v2.history';
  /* One flag per session, not per visit: the plan asks to be looked at once,
     and after that it waits behind the Home control like every other section.
     It lives in sessionStorage so a relaunch shows it again, and it is never
     written into the plan itself - closing the card must not lose the plan. */
  const SEEN_KEY = 'fluentify.studyplan.seen';
  const ACCOUNT_KEY = 'fluentify.auth.account';
  const BANDS = ['PRE', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
  const RANK = Object.fromEntries(BANDS.map((b, i) => [b, i]));
  const CACHE_MS = 15000;

  let lastRender = 0;
  let busy: Promise<HomeData | null> | null = null;
  let editingGoal = false;
  let lastData: HomeData | null = null;
  /* The fingerprint of the plan this session has already put on screen. A
     retake that changes the plan is worth opening again; a repaint of the same
     one is not. */
  let shownPlan: string | null = null;
  /* The order the learner put on the current plan. It is kept here, not in the
     plan: dragging is an act on the screen, and the order it produces is what
     gets written to the plan when they are done. */
  let manualOrder: {fingerprint: string; ids: string[]} | null = null;
  /* The section in the learner's hand, if any. It is picked up with a tap and
     put down with a tap: there is no drag, because a drag on a phone fights
     the list's own scrolling and a row that must be held and steered is a row
     people drop in the wrong place. */
  let pickedId: string | null = null;
  const handlers = new WeakSet();

  /* ---- how much Persian this learner needs ------------------------------
     The level check the learner has already sat decides it; nothing here
     measures anybody. `tier` is set once per render, so every card in one
     dashboard shows the same amount of help - a page where the morning card
     says the Persian and the evening one does not is worse than either. */
  let tier: HomeTier = 'balanced';
  const setTier = (band: string | null | undefined): void => { tier = tierFor(band); };

  /* One Persian line, with the two attributes that make it a Persian line.
     Without dir and lang a browser lays Arabic script out by the first strong
     character around it and the full stop lands on the wrong side; the class
     adds unicode-bidi: isolate so an English word inside the line stays put. */
  function faLine(text: string | null | undefined, cls?: string, tag?: string): string {
    if (!text) return '';
    const t = tag || 'span';
    return '<' + t + ' class="hfa' + (cls ? ' ' + cls : '') +
      '" dir="rtl" lang="fa">' + esc(text) + '</' + t + '>';
  }

  const faFor = (key: string): string => termFaFor(key, tier);
  const hintFor = (key: string): string => termHintFor(key, tier);


  const esc = (s: unknown): string => String(s == null ? '' : s)
    .replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'} as Record<string, string>)[c] ?? c);
  const body = (): HTMLElement | null => document.getElementById('hbody');
  const read = <T,>(k: string, d: T): T => {
    try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; }
    catch { return d; }
  };
  const write = (k: string, v: unknown): void => {
    try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ }
  };
  const clamp = (n: number, min: number, max: number): number => Math.max(min, Math.min(max, n));
  const bandName = (b: string | null | undefined): string => String(b || '').toUpperCase() === 'PRE' ? 'Pre-A1' : String(b || '');
  const rankOf = (b: string | null | undefined): number => RANK[String(b || '').toUpperCase()] ?? -1;
  const pad = (n: number): string => String(n).padStart(2, '0');
  const keyOf = (d: Date): string => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  const dateOfKey = (k: string): Date => {
    const p = String(k || '').split('-').map(Number);
    return new Date(p[0] ?? 0, (p[1] ?? 1) - 1, p[2]);
  };
  const addDays = (d: Date, n: number): Date => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const todayKey = (): string => keyOf(new Date());
  const shortDate = (iso: string | null | undefined): string => {
    const d = iso ? new Date(iso) : null;
    if (!d || Number.isNaN(d.getTime())) return 'no date';
    return d.toLocaleDateString(undefined, {day: 'numeric', month: 'short'});
  };
  const minutesText = (n: number): string => n ? n + ' min' : 'short';

  /* ---- the goal is the one thing Home owns: a target, not a record ------
     It is a length of time a day, not a number of days a week: five, ten,
     fifteen, thirty minutes or an hour. The account page writes the same key,
     so the two cannot disagree about it. */
  const GOAL_MINUTES = [5, 10, 15, 30, 60];

  function goal(): {minutes: number} {
    const raw = read<{minutes?: number} | null>(GOAL_KEY, null) || {};
    const n = Number(raw.minutes);
    return {minutes: GOAL_MINUTES.indexOf(n) >= 0 ? n : 10};
  }

  function goalLabel(m: number): string {
    return m === 60 ? '1 hour' : m + ' min';
  }

  function accountName(): string {
    const a = read<{name?: string} | null>(ACCOUNT_KEY, null) || {};
    const name = String((a as {name?: string}).name || '').trim();
    return name ? (name.split(/\s+/)[0] ?? 'there') : 'there';
  }

  /* ---- activity: dated evidence only ----------------------------------- */
  function activity(): Set<string> {
    const dates = new Set<string>();
    const path = lastData && lastData.path;
    ((path && path.lessons) || []).forEach((r) => {
      if (r.at) dates.add(keyOf(new Date(r.at)));
    });
    const history = read<LevelResult[]>(HISTORY_KEY, []);
    (Array.isArray(history) ? history : []).forEach((h) => {
      const at = h && h.at ? new Date(h.at) : null;
      if (at && !Number.isNaN(at.getTime())) dates.add(keyOf(at));
    });
    return dates;
  }

  function streak(dates: Set<string>): {current: number; best: number} {
    const today = new Date();
    let at = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    if (!dates.has(keyOf(at))) at = addDays(at, -1);
    let current = 0;
    while (dates.has(keyOf(at)) && current < 4000) {
      current += 1;
      at = addDays(at, -1);
    }
    let best = 0;
    const sorted = [...dates].sort();
    let run = 0;
    let prev: Date | null = null;
    sorted.forEach((k) => {
      const d = dateOfKey(k);
      run = prev && (d.getTime() - prev.getTime()) === 86400000 ? run + 1 : 1;
      if (run > best) best = run;
      prev = d;
    });
    return {current, best};
  }

  function weekDates(): Date[] {
    const out: Date[] = [];
    const now = new Date();
    for (let i = 6; i >= 0; i -= 1) out.push(addDays(now, -i));
    return out;
  }

  function weekStats(dates: Set<string>): WeekStats {
    const week = weekDates();
    const keys = week.map(keyOf);
    const active = keys.filter((k) => dates.has(k)).length;
    const path = lastData && lastData.path;
    const lessons = ((path && path.lessons) || [])
      .filter((r) => r.at && keys.indexOf(keyOf(new Date(r.at))) >= 0).length;
    return {active, lessons, keys, week};
  }

  /* ---- level + skills --------------------------------------------------- */
  function levelState(): LevelState {
    let raw: string | null = null;
    try { raw = localStorage.getItem(LEVEL_KEY); } catch { raw = null; }
    const result = read<LevelResult | null>(LEVEL_KEY, null);
    const history = read<LevelResult[]>(HISTORY_KEY, []);
    const overall = result && (result.overall || result.band) || null;
    /* A record that is there and cannot be read is not the same as no record:
       it is reported as unavailable, so the plan says "provisional" instead of
       pretending the learner never sat the check. */
    return {
      result, unusable: !!raw && !overall,
      history: Array.isArray(history) ? history : [],
      overall, rank: rankOf(overall),
    };
  }

  /* Home reads one number from the review ledger: how many items it holds,
     which is what the badges count against their goals. Nothing else from the
     schedule is shown here, so nothing else is measured. */
  function masteryTotal(): number {
    try {
      const api = masteryApi();
      if (!api || !api.stats) return 0;
      return api.stats(api.read(), api.keyOf(new Date())).total;
    } catch {
      return 0;
    }
  }

  function skillRows(level: LevelState): SkillRow[] {
    const res = level.result || {};
    const skills = res.skills || {};
    const previous: Record<string, PlanResultSkill | undefined> = level.history.length > 1 ? ((level.history[1]?.skills || {}) as Record<string, PlanResultSkill | undefined>) : {};
    const rows: SkillRow[] = [];
    const add = (id: string, label: string, panel: string, band: string | null, share: number | null, state: string, note: string, improved?: boolean, noteFa?: string): void => {
      rows.push({id, label, panel, band: band || null, share: share == null ? null : share,
        state, note, noteFa, improved: !!improved});
    };
    const objective: [string, string, string][] = [
      ['grammar', 'Grammar', 'gpanel'],
      ['vocabulary', 'Vocabulary', 'vpanel'],
      ['reading', 'Reading', 'rdpanel'],
      ['listening', 'Listening', 'lpanel'],
    ];
    objective.forEach(([id, label, panel]) => {
      const s = skills[id];
      if (!s || !s.asked) {
        add(id, label, panel, null, null, 'none', 'not asked in the last check', false, HomeTerms.get('note.skillNotAsked').fa);
        return;
      }
      const gain = previous[id] && level.overall &&
        rankOf(s.band) > rankOf(previous[id] as unknown as string);
      add(id, label, panel, s.band ?? null, s.share ?? null,
        s.band ? 'assessed' : 'none',
        s.band ? (s.share || 0) + '% of the bank · ' + s.asked + ' asked'
          : 'answered ' + s.asked + ' · band not settled',
        !!gain, s.band
          ? HomeTerms.get('note.skillAsked').fa.replace('{share}', String(s.share || 0)).replace('{n}', String(s.asked))
          : HomeTerms.get('note.skillUnsettled').fa.replace('{n}', String(s.asked)));
    });

    /* Writing is rubric-marked only when text was actually written. A blank
       writing section is not evidence of anything. */
    const writing = skills.writing;
    const written = writing && Array.isArray(writing.marks) &&
      writing.marks.filter((m) => String(m.text || '').trim()).length;
    if (written) {
      add('writing', 'Writing', 'pathpanel', writing.band || null,
        writing.total ? (writing.share ?? null) : null, 'practice',
        'rubric-marked · ' + written + ' task' + (written === 1 ? '' : 's'),
        !!(previous.writing && writing.band && rankOf(writing.band) > rankOf(previous.writing as unknown as string)),
        HomeTerms.get('note.skillWritten').fa.replace('{n}', String(written)));
    } else {
      add('writing', 'Writing', 'pathpanel', null, null, 'none',
        'no written task in the last check', false, HomeTerms.get('note.skillNoWritten').fa);
    }

    /* Speaking is a rating against a rubric, not a CEFR band. Say so. */
    const speaking = res.practice && res.practice.speaking;
    if (speaking && speaking.rated) {
      add('speaking', 'Speaking', 'fpanel', null, null, 'practice',
        speaking.rated + ' task' + (speaking.rated === 1 ? '' : 's') + ' self-rated', false,
        HomeTerms.get('note.skillSpoken').fa.replace('{n}', String(speaking.rated)));
    } else {
      add('speaking', 'Speaking', 'fpanel', null, null, 'none',
        'not assessed · self-rating only', false, HomeTerms.get('note.skillNoSpoken').fa);
    }
    return rows;
  }

  /* ---- recommendation --------------------------------------------------- */
  function findGrammar(level: LevelState, grammar: GrammarRow[]): GrammarRow | null {
    const want = Math.max(0, level.rank);
    const open = grammar.filter((t) => !ports.grammarDone(t.id));
    const near = open.filter((t) => rankOf(t.level) <= want);
    const pool = near.length ? near : open;
    pool.sort((a, b) => (rankOf(b.level) - rankOf(a.level)) ||
      String(a.title_en).localeCompare(String(b.title_en)));
    return pool[0] || null;
  }

  function storyFor(band: string | null | undefined, stories: StoryCatalogRow[]): StoryCatalogRow | null {
    const map: Record<string, string[]> = {PRE: ['VE', 'E'], A1: ['VE', 'E'], A2: ['E', 'M'],
      B1: ['M'], B2: ['H', 'M'], C1: ['VH', 'H'], C2: ['VH']};
    const wants = map[String(band || '').toUpperCase()] || ['VE', 'E', 'M'];
    const scored = stories.map((s) => {
      const i = wants.indexOf(s.level);
      const p = ports.storiesProgress(s.id);
      return {s, score: (i < 0 ? 9 : i) + (p.finished ? 6 : p.started ? 3 : 0)};
    }).sort((a, b) => a.score - b.score || a.s.title_en.localeCompare(b.s.title_en));
    return scored.length ? (scored[0]?.s ?? null) : null;
  }

  function recommend(level: LevelState, path: PathSummary | null, skills: SkillRow[], aux: {grammar: GrammarRow[]; stories: StoryCatalogRow[]}): Recommendation {
    const checked = skills.filter((s) => s.state === 'assessed' && s.band);
    if (!level.result) {
      return {
        skill: 'starting point', title: 'Find your level in five minutes',
        /* No paragraph: the card already says what the check is for, and the
           next line of it is the button that starts one. */
        why: '',
        action: {type: 'panel' as const, panel: 'lvlpanel', start: true}, cta: 'Take the level check',
        meta: ['about 5 minutes', 'no preparation'],
      };
    }
    const weak = checked.slice().sort((a, b) => (a.share ?? 100) - (b.share ?? 100))[0];
    if (weak && weak.id === 'grammar') {
      const t = findGrammar(level, aux.grammar);
      if (t) return {
        skill: 'grammar', title: t.title_en,
        why: 'Your last level check put grammar at ' + bandName(weak.band) +
          ' (' + (weak.share || 0) + '% of that bank). This lesson sits at or below your assessed level, so it is a next step rather than a stretch.',
        whyFa: HomeTerms.get('note.recGrammar').fa.replace('{band}', bandName(weak.band)).replace('{share}', String(weak.share || 0)),
        action: {type: 'grammar' as const, id: t.id}, cta: 'Open the lesson',
        meta: [t.level, minutesText(t.minutes), 'not completed'],
      };
    }
    if (weak && weak.id === 'vocabulary') {
      return {
        skill: 'vocabulary', title: 'Build a word set you will meet again',
        why: 'Vocabulary was the lowest assessed area in your last check. The vocabulary shelf groups words by level and keeps the ones you save in Review.',
        whyFa: HomeTerms.get('note.recVocab').fa,
        action: {type: 'panel' as const, panel: 'vpanel'}, cta: 'Open vocabulary',
        meta: [bandName(weak.band), 'word lists'],
      };
    }
    if (weak && weak.id === 'reading') {
      const s = storyFor(weak.band, aux.stories);
      if (s) return {
        skill: 'reading', title: s.title_en,
        why: 'Reading came out at ' + bandName(weak.band) + ' in your last check. This story is at the nearest shelf level and has three question sets, so the reading can be checked rather than assumed.',
        whyFa: HomeTerms.get('note.recReading').fa.replace('{band}', bandName(weak.band)),
        action: {type: 'story' as const, id: s.id}, cta: 'Read the story',
        meta: [s.level, minutesText(s.minutes), 'questions included'],
      };
    }
    if (weak && weak.id === 'listening') {
      return {
        skill: 'listening', title: 'Train your ear at ' + bandName(weak.band),
        why: 'Listening was the lowest assessed area (' + (weak.share || 0) +
          '% of the bank). The listening shelf plays real conversations at your band, with the transcript available after the first pass.',
        whyFa: HomeTerms.get('note.recListening').fa.replace('{share}', String(weak.share || 0)),
        action: {type: 'panel' as const, panel: 'lpanel'}, cta: 'Open listening',
        meta: [bandName(weak.band), 'audio + transcript'],
      };
    }
    if (weak && weak.id === 'writing') {
      if (path && path.resume) return {
        skill: 'writing', title: path.resume.title,
        why: 'Writing was marked by rubric at ' + bandName(weak.band) +
          '. The course lesson includes a written exercise, which is the only kind of practice that produces writing evidence.',
        whyFa: HomeTerms.get('note.recWriting').fa.replace('{band}', bandName(weak.band)),
        action: {type: 'path' as const}, cta: 'Continue the course',
        meta: [path.resume.levelLabel, 'includes writing'],
      };
    }
    /* No weak area is claimable: the next honest step is the course. */
    if (path && path.resume) {
      return {
        skill: 'your course', title: path.resume.title,
        why: checked.length
          ? 'No assessed area is clearly behind the others. Continue at ' +
            (path.resume.levelLabel || bandName(level.overall)) +
            ' — the next lesson not yet passed in your course.'
          : 'The level check is complete. Continue at ' +
            (path.resume.levelLabel || bandName(level.overall)) + '.',
        whyFa: HomeTerms.get('note.recCourse').fa.replace('{band}', path.resume.levelLabel || bandName(level.overall)),
        action: {type: 'path' as const}, cta: 'Continue learning',
        meta: [path.resume.levelLabel, path.resume.done + ' of ' + path.resume.total + ' lessons'],
      };
    }
    const t = findGrammar(level, aux.grammar);
    if (t) return {
      skill: 'next step', title: t.title_en,
      why: 'A short lesson at your assessed level, chosen because it is not yet complete.',
      whyFa: HomeTerms.get('note.recStep').fa,
      action: {type: 'grammar' as const, id: t.id}, cta: 'Open the lesson',
      meta: [t.level, minutesText(t.minutes)],
    };
    return {
      skill: 'next step', title: 'Open the level check',
      why: 'No course lesson is ready yet. Take the level check to place yourself and unlock the path.',
      whyFa: HomeTerms.get('note.recReady').fa,
      action: {type: 'panel' as const, panel: 'lvlpanel', start: true}, cta: 'Take the level check',
      meta: ['about 5 minutes'],
    };
  }

  /* ---- small renderers -------------------------------------------------- */
  const ICON = {
    week: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.4V9.2M9.3 19.4V5.4M14.7 19.4v-6.2M20 19.4V7.2"/><path d="M3 21h18"/></svg>',
    skills: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4.4 19.4h15.2"/><path d="M6.4 15.6v-4.2M11 15.6V7.6M15.6 15.6v-3M20.2 15.6V4.6"/></svg>',
    next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h13.5M13.5 6.5 19 12l-5.5 5.5"/></svg>',
    path: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4.8 18.4c0-3.2 2.6-4.4 5-4.4h4.4c2.4 0 5-1.2 5-4.4"/><circle cx="4.8" cy="18.4" r="1.9"/><circle cx="19.2" cy="5.6" r="1.9"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4Z"/><path d="M19 16.5 19.7 19l2.3.7-2.3.8L19 23l-.7-2.5-2.3-.8 2.3-.7Z"/></svg>',
    plan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="4.4" width="16.8" height="15.2" rx="3"/><path d="M7.4 9h9.2M7.4 12.4h9.2M7.4 15.8h5.4"/></svg>',
  };

  /* Every card is named twice: the English title the section is known by, and
     the Persian name under it. The learner is Iranian, the dashboard is in
     English on purpose, and a Persian line that says what the card is removes
     one guess without turning the page into a translation. */
  /* A card heading is the title and its Persian meaning. The English line that
     used to sit under it either counted what the card's body already lists or
     described the card again; both cost a row and told a learner nothing new. */
  /* A card heading: the English name the section is known by, its Persian
     under it, and - where the English name does not say what the card is for -
     a ? that opens one line saying exactly that. The dictionary decides what
     appears, so `head('skills', ...)` cannot print a different Persian from the
     one the skill rows print. */
  function head(key: string, icon: string, action?: string): string {
    const term = HomeTerms.get(key);
    const meaning = faFor(key);
    const hint = hintFor(key);
    return '<div class="hhead"><span class="hicon" aria-hidden="true">' + icon +
      '</span><div class="hhead-txt"><h3>' + esc(term.en) +
      (hint ? ' <button type="button" class="hhelp-btn" data-help="' + key +
        '" aria-expanded="false" aria-controls="hhelp-' + key +
        '" aria-label="What ' + esc(term.en) + ' is — راهنما" title="راهنما">?</button>' : '') +
      '</h3>' +
      (meaning ? faLine(meaning, 'htitle-fa') : '') +
      (hint ? '<p class="hhelp" id="hhelp-' + key + '" data-help-panel="' + key +
        '" hidden>' + faLine(hint) + '</p>' : '') +
      '</div><span class="hspacer"></span>' + (action || '') + '</div>';
  }

  function greeting(): string {
    const h = new Date().getHours();
    return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
  }

  function hero(s: HomeData): string {
    const lv = s.level;
    const band = bandName(lv.overall) || 'not yet';
    const pct = lv.overall ? clamp(Math.round((lv.rank / 6) * 100), 4, 100) : 0;
    const colour = lv.overall ? 'var(--band-' +
      (String(lv.overall).toLowerCase() === 'pre' ? 'a1' : String(lv.overall).toLowerCase()) + ')' : 'var(--line)';
    const last = lv.result && lv.result.at ? 'last check ' + shortDate(lv.result.at) : '';
    /* The hero says who you are and where you stand; the numbers that used to
       sit under it are all in the cards below, and a paragraph repeating them
       in prose was read once and never again. The one control it keeps is the
       plan's own button - an icon, because the plan is one tap away and a word
       for it would be the longest thing on the line. */
    return '<section class="hhero" aria-labelledby="hgreet">' +
      '<div>' +
      '<h2 id="hgreet">' + greeting() + ', ' + esc(accountName()) + '.</h2>' +
      (tier === 'full'
        ? faLine('این صفحه نمای کلی کارهای شما و قدم بعدی است.', 'hintro-fa', 'p')
        : '') +
      '<div class="hactions"><button type="button" class="hbtn ghost hicon" data-home="plan" ' +
      'title="Study plan — برنامهٔ مطالعه" aria-label="Study plan">' + ICON.plan + '</button></div></div>' +
      '<div class="hhero-side"><div class="hlevelring" style="--p:' + pct +
        ';--band:' + colour + '" role="img" aria-label="Assessed level: ' + esc(band) + '">' +
      '<span><b>' + esc(band) + '</b><small>assessed</small></span></div>' +
      (lv.overall
        ? '<div class="hleveltxt"><b>CEFR level · ' + esc(band) + '</b>' +
          (faFor('hero.assessed')
            ? faLine(HomeTerms.get('hero.level').fa, 'hlevel-fa')
            : '') +
          (last ? '<span>' + esc(last) + '</span>' : '') + '</div>'
        : '') + '</div></div></section>';
  }


  function weekCard(s: HomeData): string {
    const days = s.week.week.map((d, i) => {
      const k = s.week.keys[i] ?? '';
      const on = s.week.active && s.activity.has(k);
      return '<div class="hday' + (on ? ' on' : '') +
        (k === todayKey() ? ' today' : '') + '"><i aria-hidden="true"></i><span>' +
        d.toLocaleDateString(undefined, {weekday: 'narrow'}) + '</span></div>';
    }).join('');
    let quiz;
    if (!s.weekly || !s.weekly.enough) {
      /* No note here: a count of learned items that repeats what the week
         card already shows is redundant, so the not-enough state is silent. */
      quiz = '';
    } else if (s.weekly.status === 'completed') {
      quiz = '<p class="hnote">This week’s review is complete' +
        (s.weekly.result ? ': ' + s.weekly.result.right + ' of ' + s.weekly.result.total : '') +
        '. <button type="button" class="hlink" data-home="weekly" data-view="result">See it →</button></p>' +
        (faFor('note.weeklyDone') && s.weekly.result
          ? '<p class="hnote hnote-fa">' + faLine(HomeTerms.get('note.weeklyDone').fa
              .replace('{r}', String(s.weekly.result.right)).replace('{t}', String(s.weekly.result.total))) + '</p>' : '');
    } else if (s.weekly.open) {
      quiz = '<p class="hnote">The review is open now. <button type="button" class="hlink" data-home="weekly" data-view="quiz">' +
        (s.weekly.status === 'started' ? 'Resume it →' : 'Start it →') + '</button></p>' +
        (faFor('note.weeklyOpen')
          ? '<p class="hnote hnote-fa">' + faLine(HomeTerms.get('note.weeklyOpen').fa) + '</p>' : '');
    } else {
      quiz = '<p class="hnote">The weekly review opens on Friday at 09:00 Tehran time.</p>' +
        (faFor('note.weeklyFriday')
          ? '<p class="hnote hnote-fa">' + faLine(HomeTerms.get('note.weeklyFriday').fa) + '</p>' : '');
    }
    const todayMin = Math.floor(s.study.today / 60);
    const goalDone = todayMin >= s.goal.minutes;
    const goalText = goalDone
      ? todayMin + ' min today · goal ' + s.goal.minutes + ' min · done ✓'
      : todayMin + ' min today · goal ' + s.goal.minutes + ' min · ' +
        (s.goal.minutes - todayMin) + ' min left';
    const goalNote = goalDone
      ? (faFor('note.goalDone') ? '<p class="hnote hgoalnote">' + faLine(HomeTerms.get('note.goalDone').fa) + '</p>' : '')
      : (faFor('note.goalLeft') ? '<p class="hnote hgoalnote">' + faLine(HomeTerms.get('note.goalLeft').fa.replace('{n}', String(s.goal.minutes - todayMin))) + '</p>' : '');
    return '<section class="hcard hweek">' +
      head('week', ICON.week,
        '<button type="button" class="hlink" data-home="goal">Set goal</button>') +
      '<div class="hweeknum"><b>' + s.week.active + '</b><span>active day' +
      (s.week.active === 1 ? '' : 's') + ' of 7</span></div>' +
      '<div class="hdays" role="img" aria-label="' + s.week.active + ' active days in the last seven">' + days + '</div>' +
      '<div class="hgoalrow"><b>Daily goal</b><span>' + goalText + '</span></div>' + goalNote +
      '<div class="hprogressline"><div class="hbar"><i style="width:' +
      Math.min(100, Math.round((s.study.today / 60) * 100 / s.goal.minutes)) + '%"></i></div></div>' +
      '<div class="hstreak"><span class="hflame" aria-hidden="true">🔥</span><div><b>' +
      s.streak.current + '-day streak</b><small>' +
      (s.streak.best > s.streak.current
        ? 'best run: ' + s.streak.best + ' days'
        : s.streak.current ? 'longest run so far' : 'a streak starts with one dated action') +
      '</small></div></div>' +
      (editingGoal ? goalForm(s) : '') +
      quiz + '</section>';
  }

  function goalForm(s: HomeData): string {
    return '<div class="hgoalform">' +
      '<span class="hgoalform-t">Time a day' +
      (tier === 'full' ? faLine('زمان روزانه', 'hlabel-fa') : '') + '</span>' +
      '<div class="hgoalopts" role="group" aria-label="Daily goal">' +
      GOAL_MINUTES.map((m) =>
        '<button type="button" class="hgoalopt' + (m === s.goal.minutes ? ' on' : '') +
        '" data-home="goalset" data-min="' + m + '" aria-pressed="' + (m === s.goal.minutes) + '">' +
        goalLabel(m) + '</button>').join('') +
      '</div></div>';
  }

  function skillsCard(s: HomeData): string {
    if (!s.level.result) return '';
    const rows = s.skills.map((r) => {
      const cls = r.state === 'assessed' ? '' : r.state === 'practice' ? ' weak' : ' none';
      const bar = r.share == null ? 0 : clamp(r.share, 0, 100);
      const label = r.state === 'assessed' ? bandName(r.band) :
        r.state === 'practice' ? 'practice' : '—';
      return '<button type="button" class="hskill" data-home="panel" data-panel="' +
        esc(r.panel) + '" style="border:0;background:transparent;text-align:start;cursor:pointer;color:inherit;font:inherit;width:100%">' +
        '<span class="hsrow"><b>' + esc(r.label) +
        (faFor('skill.' + r.id) ? faLine(faFor('skill.' + r.id), 'hsfa', 'i') : '') + '</b>' +
        (r.improved ? '<span class="hgain" title="higher band than the previous check">↑</span>' : '') +
        '<span class="hband' + cls + '">' + esc(label) + '</span></span>' +
        (r.share == null ? '' : '<span class="hsbar' + (r.state === 'practice' ? ' practice' : '') +
          '"><i style="width:' + bar + '%"></i></span>') +
        '<small>' + esc(r.note) + (r.noteFa && faFor('note.skillNotAsked') ? '<br>' + '<span dir="rtl" lang="fa">' + esc(r.noteFa) + '</span>' : '') + '</small></button>';
    }).join('');
    return '<section class="hcard hskills-card">' +
      head('skills', ICON.skills,
        '<button type="button" class="hlink" data-home="check">Report →</button>') +
      '<div class="hskills">' + rows + '</div>' +
      '<p class="hnote">One sitting, one band. CEFR bands come from the level check. Writing is rubric-marked; speaking is practice, not an assessed band.</p>' +
      (faFor('note.skillsFooter') ? '<p class="hnote hnote-fa">' + faLine(HomeTerms.get('note.skillsFooter').fa) + '</p>' : '') +
      '</section>';
  }

  function recCard(s: HomeData): string {
    const r = s.rec;
    return '<section class="hcard hrec">' +
      '<span class="hrskill">' + ICON.spark + ' ' + esc(r.skill) +
      (faFor('skill.' + r.skill)
        ? faLine(faFor('skill.' + r.skill), 'hrskill-fa', 'i') : '') +
      '</span>' +
      '<h4>' + esc(r.title) + '</h4>' + (r.why ? '<p>' + esc(r.why) + '</p>' : '') +
      ((r.whyFa || HomeTerms.whyFa(r.skill))
        ? '<p class="hwhy-fa">' + faLine(r.whyFa || HomeTerms.whyFa(r.skill)) + '</p>' : '') +
      '<div class="hmeta">' + (r.meta || []).filter(Boolean).map((m) => '<span>' + esc(m) + '</span>').join('') + '</div>' +
      '<button type="button" class="hbtn primary" data-home="rec">' + esc(r.cta) + '</button>' +
      '</section>';
  }

  function continueCard(s: HomeData): string {
    const p = s.path && s.path.resume;
    /* Without a level check the path falls back to its first course, and
       calling that "continue" would be inventing a starting point. Only a
       placement, or an actual lesson record, makes this card a continuation. */
    const earned = !!(s.level.result || (s.path && s.path.lessons.length));
    if (!p || !earned) return '';
    return '<section class="hcard hcont">' + head('continue', ICON.path) +
      '<div class="hcontinue"><span class="hcont-icon" aria-hidden="true">' + ICON.next + '</span>' +
      '<div class="hcont-body"><b>' + esc(p.title) + '</b><span>' + esc(p.unit) +
      ' · ' + p.done + ' of ' + p.total + ' lessons passed</span></div>' +
      '<button type="button" class="hbtn ghost" data-home="continue">Open</button></div></section>';
  }

  function bandOf(s: HomeData): string {
    const r = s.level && s.level.result;
    return r ? String((r as {overall?: string}).overall || '') : '';
  }

  /* The repeated-mistake sheet: it is about the day's practice, not about the
     account, so it sits with the week and the goal rather than in settings. */
  function slipCard(): string {
    return '<section class="hcard hslip">' +
      '<div class="hhead"><span class="hicon" aria-hidden="true">' +
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" ' +
      'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M5.6 20.4V3.6"/><path d="M5.6 4.6h11l-2.4 4 2.4 4h-11"/></svg></span>' +
      '<div class="hhead-txt"><h3>Recurring slips</h3>' +
      '<p class="hfa" lang="fa" dir="rtl">اشتباه‌های تکرارشده</p></div></div>' +
      '<div id="hslip">' + ports.slip().html() + '</div></section>';
  }

  function achievements(s: HomeData): string {
    const list = [];
    if (s.streak.best >= 5) list.push({id: 'streak', label: '5-day streak', note: 'dated activity, five days running'});
    if (s.storiesStarted) list.push({id: 'story', label: 'Story started', note: 'a story opened and questions checked'});
    if (s.storiesFinished) list.push({id: 'storydone', label: 'Story finished', note: 'all three question sets checked'});
    if (s.path && s.path.lessons.length >= 10) list.push({id: 'lessons', label: '10 course lessons', note: 'passed in the learning path'});
    if (s.levelUp) list.push({id: 'levelup', label: 'Level improved', note: 'a higher overall band than the previous check'});
    const shown = list.slice(0, 3);
    const badges = badgeList(s.study, s.mastery, bandOf(s));
    const earned = badges.filter((b) => b.got >= b.goal).length;
    const grid = '<div class="hbadges">' + badges.map((b) => badgeHTML(b, minutesText)).join('') + '</div>';
    return '<section class="hcard hach">' + head('milestones', ICON.spark) +
      (shown.length
        ? '<div class="hquick">' + shown.map((x) => '<span title="' + esc(x.note) +
          '" style="display:inline-flex;flex-direction:column;gap:2px;padding:7px 10px;border:1px solid var(--line);border-radius:10px;background:var(--surf-2);font-size:10.5px;color:var(--ink-2)">' +
          '<b style="font-size:10.5px">' + esc(x.label) + '</b><span style="color:var(--ink-4)">' +
          esc(x.note) + '</span></span>').join('') + '</div>'
        : (s.level.result
          ? '<div class="hempty">No milestone yet. They are recorded from completed work — one finished item is enough to start.</div>'
          : '')) +
      '<div class="hbadgehead"><b>Badges</b><span>' + earned + ' of ' + badges.length +
      '</span></div>' + grid +
      '</section>';
  }

  function insights(s: HomeData): string {
    if (!s.level.result) return '';
    const by = (s.path && s.path.bySkill) || {};
    const names: Record<string, string> = {grammar: 'Grammar', vocabulary: 'Vocabulary', reading: 'Reading',
      listening: 'Listening', writing: 'Writing', speaking: 'Speaking', review: 'Review'};
    let balance: string, balancePara: string;
    if (s.week.lessons >= 3) {
      const wanted = ['grammar', 'vocabulary', 'reading', 'listening', 'speaking'];
      const missing = wanted.filter((k) => !by[k]);
      balance = missing.length ? missing.length + ' skills untouched' : 'All five skills touched';
      const missEn = missing.map((x) => names[x] ?? x).join(', ');
      const missFa = missing.map((x) => HomeTerms.sectionFa(
        ({grammar: 'gpanel', vocabulary: 'vpanel', reading: 'rdpanel', listening: 'lpanel', speaking: 'fpanel'} as Record<string, string>)[x] || '') || x).join('، ');
      balancePara = '<p>' + esc(missing.length
        ? 'No dated lesson in ' + missEn + ' this week.'
        : 'Every core skill has at least one dated lesson this week.') + '</p>' +
        (missing.length
          ? (faFor('note.balanceMissing') ? '<p class="hnote-fa">' + faLine(HomeTerms.get('note.balanceMissing').fa.replace('{list}', missFa)) + '</p>' : '')
          : (faFor('note.balanceAll') ? '<p class="hnote-fa">' + faLine(HomeTerms.get('note.balanceAll').fa) + '</p>' : ''));
    } else {
      balance = 'Not enough to judge';
      balancePara = faLine('برای قضاوت درباره‌ی توازن، دست‌کم سه درس با تاریخ در مسیر لازم است؛ با کمتر از سه درس، قضاوت فقط حدس است.', undefined, 'p');
    }
    const checked = s.skills.filter((r) => r.state === 'assessed').length;
    const evidence = s.level.result
      ? bandName(s.level.overall) + ' overall'
      : 'Not assessed';
    return '<div class="hinsights">' +
      '<div class="hinsight"><span class="hik">' + esc(HomeTerms.get('insight.balance').en) +
      (faFor('insight.balance') ? faLine(faFor('insight.balance'), 'hik-fa', 'i') : '') +
      '</span><b>' + esc(balance) + '</b>' + balancePara + '</div>' +
      '<div class="hinsight"><span class="hik">' + esc(HomeTerms.get('insight.evidence').en) +
      (faFor('insight.evidence') ? faLine(faFor('insight.evidence'), 'hik-fa', 'i') : '') +
      '</span><b>' + esc(evidence) + '</b><p>' +
      (s.level.result
        ? esc(checked + ' assessed skills · ' + (s.level.result.right || 0) + ' of ' +
          (s.level.result.total || 0) + ' machine-marked points') +
          (faFor('note.evidence') ? '<br>' + faLine(HomeTerms.get('note.evidence').fa
            .replace('{n}', String(checked)).replace('{r}', String(s.level.result.right || 0))
            .replace('{t}', String(s.level.result.total || 0))) : '')
        : faLine('پیش از این‌که خانه درباره‌ی سطح شما ادعایی مطرح کند، در آزمون سطح شرکت کنید.', undefined, 'span')) +
      '</p></div></div>';
  }

  /* ---- the study plan: a glass card over the dashboard ------------------
     The plan is built from the result the level check already saved, so it can
     say why a section is first without asking anyone. The card shows section
     names and nothing else: a list of titles is something a learner can read
     at a glance and a paragraph is not.

     It is an overlay, not a page - the dashboard stays behind it, and closing
     it writes nothing: the plan is a record, and dismissing a card is not a
     reason to throw the record away. */
  function planHost(): PlanHost {
    let host = document.getElementById('hplan') as PlanHost | null;
    if (host) return host;
    host = document.createElement('div') as PlanHost;
    host.id = 'hplan';
    host.className = 'hplan';
    host.hidden = true;
    host.setAttribute('role', 'dialog');
    host.setAttribute('aria-modal', 'true');
    host.setAttribute('aria-labelledby', 'hplan-title');
    host.setAttribute('aria-describedby', 'hplan-level');
    host.innerHTML =
      '<div class="hplan-glass" aria-hidden="true"></div>' +
      '<div class="hplan-card">' +
      '<button type="button" class="hplan-x" data-plan="close" ' +
      'aria-label="Close the study plan" title="Close — بستن">' +
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" aria-hidden="true"><path d="M3.2 3.2l9.6 9.6M12.8 3.2L3.2 12.8"/></svg>' +
      '</button>' +
      '<div class="hplan-head">' +
      '<p class="hplan-kick"><i aria-hidden="true"></i> ' +
      esc(HomeTerms.get('plan.from').en) + '</p>' +
      '<h2 id="hplan-title">' + esc(HomeTerms.get('plan.title').en) + '</h2>' +
      '<p class="hplan-fa" id="hplan-fa" dir="rtl" lang="fa"></p>' +
      '<p class="hplan-lv" id="hplan-level"></p>' +
      '</div>' +
      '<ol class="hplan-list" id="hplan-list"></ol>' +
      '<p class="hplan-pick" id="hplan-pick" hidden>' +
      '<span class="hplan-pick-txt"></span>' +
      '<span class="hplan-pick-btns">' +
      '<button type="button" class="hbtn ghost" data-plan="pick-up" ' +
      'id="hplan-up" aria-label="Move it up one place">↑</button>' +
      '<button type="button" class="hbtn ghost" data-plan="pick-down" ' +
      'id="hplan-down" aria-label="Move it down one place">↓</button>' +
      '<button type="button" class="hbtn ghost" data-plan="pick-off" ' +
      'id="hplan-pick-off">Cancel</button>' +
      '</span></p>' +
      '<p class="hplan-hint" id="hplan-hint" hidden>' +
      '<span class="hplan-hint-txt"></span>' +
      '<button type="button" class="hbtn ghost" data-plan="manual-off" ' +
      'id="hplan-off">Use the evidence order</button>' +
      '</p>' +
      '<div class="hplan-foot">' +
      '<button type="button" class="hbtn primary" data-plan="go" id="hplan-go">Start</button>' +
      '</div></div>';
    document.body.appendChild(host);
    host.addEventListener('click', onPlanClick);
    /* Escape puts a held section down wherever it is, without leaving it in a
       state nobody asked for. */
    host.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !pickedId) return;
      e.preventDefault();
      endPick(host, host._plan);
    });
    /* A modal card owns the keyboard while it is up: Tab cycles the close
       button, the sections and the action instead of walking out behind the
       glass into the dashboard. */
    host.addEventListener('keydown', (e) => {
      if (e.key !== 'Tab') return;
      const items = [...host.querySelectorAll('button:not([disabled])')]
        .filter((b) => (b as HTMLElement).offsetParent !== null);
      if (!items.length) return;
      const first = items[0] as HTMLElement | undefined;
      const last = items[items.length - 1] as HTMLElement | undefined;
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    });
    return host;
  }

  /* The account id is the plan's owner. A device that has never signed in
     still has an account record - the plan belongs to that, not to a name
     someone may retype. */
  function accountId(): string {
    const a = read<{id?: string; user?: string; email?: string} | null>(ACCOUNT_KEY, null) || {};
    return String(a.id || a.user || a.email || '');
  }

  /* A band the learner chose for themselves, in whichever shape it was stored:
     the page writes JSON through `write`, but a declaration typed in by an
     onboarding step could be a bare "B1" - both mean the same thing, and a
     storage format is not a reason to call a learner a beginner. */
  function declaredBand(): string | null {
    let raw: string | null = null;
    try { raw = localStorage.getItem('fluentify.level.v2.declared'); } catch { return null; }
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw);
      if (typeof parsed === 'string') return parsed;
      if (parsed && typeof parsed === 'object' && typeof parsed.level === 'string') {
        return parsed.level;
      }
      return null;
    } catch {
      return raw.trim();
    }
  }

  /* Everything the fallback classifier is allowed to know, and nothing more.
     An unfinished paper, a level the learner declared, and the records they
     already made - never a guess about what any of it means. */
  function planContext(s?: HomeData | null): import('./studyPlan').PlanContext {
    const level = (s && s.level) || levelState();
    const attempt = read<{finishedAt?: string; startedAt?: string; answers?: Record<string, unknown>} | null>('fluentify.level.v2.attempt', null);
    let incomplete = false;
    if (attempt && typeof attempt === 'object' && !attempt.finishedAt) {
      const answers = attempt.answers || {};
      incomplete = !!attempt.startedAt || Object.keys(answers).length > 0;
    }
    const path = (s && s.path) || (lastData && lastData.path) || null;
    const lastCheck = level.history[0] ?? null;
    return {
      result: level.overall ? level.result : null,
      unavailable: !!level.unusable,
      incomplete,
      declared: declaredBand(),
      history: {
        lessons: ((path && path.lessons) || []).length,
        /* `resume` is the next unpassed lesson, which every install has - it is
           not evidence of a learner. Only a course record makes it one. */
        resume: !!(path && path.resume && ((path.lessons || []).length > 0)),
        skills: ((lastCheck && lastCheck.skills) || {}) as unknown as Record<string, string | null | undefined>,
      },
    };
  }

  const CHEV = '<svg class="hplan-chev" viewBox="0 0 16 16" fill="none" ' +
    'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" ' +
    'stroke-linejoin="round" aria-hidden="true"><path d="M6 3.2 10.8 8 6 12.8"/></svg>';

  /* ---- the learner's own order on the plan ------------------------------
     Reordering is two taps: pick a section up by tapping its handle, then tap
     the row it should occupy and it lands in that row's place. The order that
     results is written onto the same plan record, so there is no second store
     to drift out of step with it. */

  /* The order the card shows for a plan. A learner's own order wins once they
     have put one; otherwise the engine's order is the one that stands. */
  const shownOrder = (plan: StudyPlanRecord | null | undefined): string[] => {
    if (!plan || !plan.sections) return [];
    if (manualOrder && manualOrder.fingerprint === plan.fingerprint &&
        manualOrder.ids && manualOrder.ids.length === plan.sections.length) {
      return manualOrder.ids.slice();
    }
    return plan.sections.map((s) => s.id);
  };

  /* One place that finds a part of the card, so the helpers below do not each
     re-implement it. */
  const inCard = (sel: string): HTMLElement | null => {
    const host = document.getElementById('hplan') as PlanHost | null;
    return (host && host.querySelector) ? host.querySelector<HTMLElement>(sel) : null;
  };

  const titleOf = (plan: StudyPlanRecord | null | undefined, id: string): string => {
    const sec = plan && plan.sections ? plan.sections.find((s) => s.id === id) : null;
    return sec ? sec.title : id;
  };

  /* The bar while a section is in the learner's hand: which one it is, what to
     do with it, and the two controls that move it a step without a finger. */
  const setPickBar = (plan: StudyPlanRecord | null | undefined): void => {
    const bar = inCard('#hplan-pick');
    if (!bar) return;
    const holding = !!(pickedId && plan && plan.sections);
    bar.hidden = !holding;
    if (!holding) return;
    const txt = bar.querySelector('.hplan-pick-txt');
    if (txt) {
      txt.textContent = 'Holding ' + titleOf(plan, pickedId ?? '') +
        '. Tap the row you want it in.';
    }
  };

  /* The line under the list: shown only while an order the learner chose is
     what the card is showing, and carrying the way back to the evidence. */
  const setOrderHint = (plan: StudyPlanRecord | null | undefined): void => {
    const hint = inCard('#hplan-hint');
    if (!hint) return;
    const current = manualOrder;
    const manual = !!(current && plan &&
      current.fingerprint === plan.fingerprint);
    hint.hidden = !manual;
    if (!manual || !current) return;
    const txt = hint.querySelector('.hplan-hint-txt');
    if (txt) txt.textContent = 'Your order · ' + current.ids.length + ' sections';
  };

  const resetManualOrder = (): void => {
    manualOrder = null;
    pickedId = null;
    setOrderHint(null);
    setPickBar(null);
  };

  /* One row. The handle is a real button, big enough for a thumb, and it is
     the only thing that starts a move: the row beside it still opens the
     section, so reordering never costs anyone a tap they did not mean. */
  const listRow = (plan: StudyPlanRecord, sec: {id: string; title: string}, i: number): string => {
    const picked = pickedId === sec.id;
    const cls = 'hplan-row' +
      (picked ? ' is-picked' : '') +
      (pickedId && !picked ? ' is-target' : '') +
      (manualOrder && manualOrder.fingerprint === plan.fingerprint ? ' is-manual' : '');
    return '<li class="' + cls + '" data-row="' + esc(sec.id) + '">' +
      '<button type="button" class="hplan-grab" data-plan="pick" data-id="' +
      esc(sec.id) + '" aria-pressed="' + (picked ? 'true' : 'false') +
      '" aria-label="Move ' + esc(sec.title) + '">' +
      '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">' +
      '<path d="M5 3.2h.01M5 8h.01M5 12.8h.01M11 3.2h.01M11 8h.01M11 12.8h.01"/>' +
      '</svg></button>' +
      '<button type="button" class="hplan-item" data-plan="open" data-panel="' +
      esc(sec.id) + '"><span class="hplan-n" aria-hidden="true">' +
      (i < 9 ? '0' : '') + (i + 1) + '</span><span class="hplan-t"><b>' +
      esc(sec.title) + '</b>' + (tier !== 'light' && HomeTerms.sectionFa(sec.id)
        ? faLine(HomeTerms.sectionFa(sec.id), 'hplan-tfa', 'i') : '') +
      '</span>' + CHEV + '</button></li>';
  };

  const renderRows = (host: HTMLElement, plan: StudyPlanRecord | null | undefined): void => {
    const list = host.querySelector('#hplan-list');
    if (!list || !plan || !plan.sections) return;
    list.innerHTML = shownOrder(plan).map((id, i) => {
      const sec = plan.sections.find((s) => s.id === id);
      return sec ? listRow(plan, sec, i) : '';
    }).join('');
  };

  /* What the card shows right now, in order. The DOM is the truth while rows
     are being moved, so a pick and a place both read it rather than a copy. */
  const shownIds = (host: HTMLElement): string[] => [...host.querySelectorAll('#hplan-list .hplan-row')]
    .map((row) => (row as HTMLElement).dataset.row || '');

  /* Write the order the learner arrived at. An order that is already the
     plan's own is not written: a plan nobody moved keeps the evidence order
     and its record untouched. */
  const applyOrder = (plan: StudyPlanRecord | null | undefined, ids: string[]): void => {
    if (!plan || !ids || ids.length !== plan.sections.length) return;
    if (ids.some((id) => !plan.sections.some((s) => s.id === id))) return;
    const same = ids.every((id, i) => id === plan.sections[i]?.id);
    if (!same) {
      studyPlan.setOrder(plan, ids);
      manualOrder = {fingerprint: plan.fingerprint, ids: ids.slice()};
    }
    const host = document.getElementById('hplan') as PlanHost | null;
    if (host) renderRows(host, plan);
    setOrderHint(plan);
    setPickBar(plan);
  };

  const focusGrab = (host: HTMLElement, id: string): void => {
    const grab = host.querySelector<HTMLElement>('.hplan-grab[data-id="' + id + '"]');
    if (!grab) return;
    try { grab.focus({preventScroll: true}); } catch { grab.focus(); }
  };

  const startPick = (host: HTMLElement, plan: StudyPlanRecord | null | undefined, id: string): void => {
    if (!plan || !plan.sections) return;
    pickedId = id;
    renderRows(host, plan);
    setPickBar(plan);
    /* Focus stays on the section's own handle, so the arrow keys keep working
       without the learner having to find it again. */
    focusGrab(host, id);
  };

  const endPick = (host: HTMLElement, plan: StudyPlanRecord | null | undefined): void => {
    if (!pickedId) return;
    const back = pickedId;
    pickedId = null;
    renderRows(host, plan);
    setPickBar(plan);
    focusGrab(host, back);
  };

  /* The row the learner tapped is the slot they chose: the held section takes
     that place and the row it lands on moves down one. Tapping the held row
     itself puts it back where it was. */
  const placeAt = (host: HTMLElement, plan: StudyPlanRecord | null | undefined, targetId: string): void => {
    if (!pickedId || !targetId || !plan) return;
    if (targetId === pickedId) { endPick(host, plan); return; }
    const ids = shownIds(host);
    const others = ids.filter((id) => id !== pickedId);
    const slot = others.indexOf(targetId);
    if (slot < 0) return;
    const next = others.slice(0, slot).concat([pickedId], others.slice(slot));
    pickedId = null;
    applyOrder(plan, next);
    focusGrab(host, targetId);
  };

  /* One step, for the two arrow buttons and for the arrow keys. */
  const step = (host: HTMLElement, plan: StudyPlanRecord | null | undefined, dir: number): void => {
    if (!pickedId) return;
    const ids = shownIds(host);
    const at = ids.indexOf(pickedId);
    const to = at + dir;
    if (at < 0 || to < 0 || to >= ids.length) return;
    const moved = ids.splice(at, 1)[0];
    if (moved === undefined) return;
    ids.splice(to, 0, moved);
    applyOrder(plan, ids);
    /* The row is redrawn in its new place, so focus has to go back to it: a
       keyboard user pressing the arrow twice must not lose the section. */
    focusGrab(host, pickedId);
  };

  function paintPlan(plan: StudyPlanRecord | null): void {
    const host = planHost();
    if (!host) return;
    host._plan = plan;
    const list = host.querySelector('#hplan-list') as HTMLElement | null;
    const lv = host.querySelector('#hplan-level') as HTMLElement | null;
    const go = host.querySelector('#hplan-go') as HTMLElement | null;
    const title = host.querySelector('#hplan-title') as HTMLElement | null;
    const titleFa = host.querySelector('#hplan-fa') as HTMLElement | null;
    if (!list || !lv || !go || !title) return;
    host.dataset.state = plan ? 'ready' : 'none';
    /* A section that is not in this plan any more cannot still be held. */
    if (pickedId && (!plan || !plan.sections.some((s) => s.id === pickedId))) {
      pickedId = null;
    }

    /* The plan overlay is part of Home, so it follows the same tier: the
       English title always, the Persian under it for anyone the check placed
       below C1, and nothing extra for a learner who reads the English fine. */
    const sayFa = (text: string): void => {
      if (!titleFa) return;
      titleFa.textContent = faFor('plan.title') ? text : '';
    };
    const filled = (label: {en: string; fa: string}, extra?: string): string => esc(label.en) +
      (faFor('plan.title') ? faLine(label.fa) : '') + (extra || '');

    if (!plan) {
      /* Nothing to plan from at all: the honest card is the door to the check. */
      title.textContent = 'Your Starter Study Plan';
      sayFa('برنامهٔ شروع');
      lv.innerHTML = '<b class="prov">' + filled(HomeTerms.get('plan.provisional')) + '</b>';
      list.innerHTML = '<li class="hplan-empty">' +
        filled(HomeTerms.get('plan.empty')) + '</li>';
      go.innerHTML = filled(HomeTerms.get('plan.take'));
      setOrderHint(null);
      setPickBar(null);
      return;
    }

    const fallback = plan.type === 'fallback';
    title.textContent = plan.title ||
      (fallback ? 'Your Learning Path' : HomeTerms.get('plan.title').en);
    sayFa(fallback ? 'مسیر یادگیری شما' : HomeTerms.get('plan.title').fa);
    if (fallback) {
      /* A provisional plan has no measured level to print, so it prints what it
         is instead of a band nobody checked. */
      lv.innerHTML = '<b class="prov">' + filled(HomeTerms.get('plan.provisional')) + '</b>';
    } else {
      const when = plan.at ? shortDate(plan.at) : '';
      lv.innerHTML = '<b>' + esc(bandName(plan.level)) + '</b><span>CEFR level' +
        (when && when !== 'no date' ? ' · checked ' + esc(when) : '') + '</span>' +
        (tier === 'full' ? faLine('سطح سنجیده‌شده', 'hplan-lvfa') : '');
    }
    renderRows(host, plan);
    setOrderHint(plan);
    setPickBar(plan);
    /* The button restates the card in the same language as its title:
       "Continue Assessment" / "Start Learning", never the Persian line that
       already sits under the title. */
    go.innerHTML = plan.action === 'continue'
      ? HomeTerms.get('plan.resume').en
      : HomeTerms.get('plan.start').en;
  }

  /* The keyboard half of the same two taps: Enter picks a row up, the arrows
     move it, Enter or Escape puts it down. Nothing here is a drag either. */
  function bindPlanList(host: HTMLElement, plan: StudyPlanRecord | null): void {
    const list = host.querySelector('#hplan-list') as HTMLElement | null;
    if (!list || list.dataset.live === '1') return;
    list.dataset.live = '1';
    list.addEventListener('keydown', (ev: KeyboardEvent) => {
      const grab = (ev.target as Element | null)?.closest('[data-plan="pick"]') as HTMLElement | null;
      if (!grab) return;
      const id = grab.dataset.id ?? '';
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        if (pickedId === id) endPick(host, plan);
        else startPick(host, plan, id);
        return;
      }
      if (ev.key === 'Escape') {
        ev.preventDefault();
        endPick(host, plan);
        return;
      }
      if (ev.key === 'ArrowUp' || ev.key === 'ArrowDown') {
        ev.preventDefault();
        if (!pickedId) startPick(host, plan, id);
        step(host, plan, ev.key === 'ArrowDown' ? 1 : -1);
      }
    });
  }

  function markSeen(): void {
    try { sessionStorage.setItem(SEEN_KEY, '1'); } catch { /* private mode */ }
  }
  function clearSeen(): void {
    try { sessionStorage.removeItem(SEEN_KEY); } catch { /* private mode */ }
  }
  function seenThisSession(): boolean {
    try { return sessionStorage.getItem(SEEN_KEY) === '1'; } catch { return true; }
  }

  function showPlan(data?: HomeData | null): void {
  
    if (ports.isKids()) return;
    /* One gate for every caller: the card is never painted over the sign-in
       form, whether it was asked for by the page or by an event. */
    if (gateUp()) return;
    const s = data || lastData;
    const level = (s && s.level) ? s.level : levelState();
    setTier(level.overall);
    const ctx = planContext(s);
    const plan = studyPlan.ensure(ctx.result as import('./studyPlan').PlanResult | null, accountId(), ctx);
    const host = planHost();
    if (!host) return;
    /* An order the learner put on this exact plan is where the card starts,
       not the engine's. A plan the evidence has moved past it is painted
       back in the engine's order: their order only ever applied to that
       fingerprint. */
    if (manualOrder && manualOrder.fingerprint === (plan && plan.fingerprint)) {
      paintPlan(plan);
    } else {
      resetManualOrder();
      paintPlan(plan);
    }
    bindPlanList(host, plan);
    shownPlan = plan ? plan.fingerprint : null;
    /* The server can order the same evidence differently from the local
       engine. Ask it once per assessment and repaint only if it answered with
       a plan this build accepts - the card never waits on the network. */
    if (plan && plan.type === 'assessment' && true) {
      studyPlan.refine(ctx.result, accountId()).then((better) => {
        if (!better || (plan && better.fingerprint === plan.fingerprint)) return;
        paintPlan(better);
        shownPlan = better.fingerprint;
      }).catch(() => { /* offline, signed out, or no server: keep the local plan */ });
    }
    if (!host.hidden) return;
    host.hidden = false;
    try { document.body.classList.add('hplan-open'); } catch { /* no body yet */ }
    /* The class lands in the next frame, so the card animates from its closed
       transform instead of being painted already open. */
    requestAnimationFrame(() => host.classList.add('on'));
    const go = host.querySelector('#hplan-go') as HTMLElement | null;
    if (go) { try { go.focus({preventScroll: true}); } catch { go.focus(); } }
  }

  function hidePlan(): void {
    const host = document.getElementById('hplan') as PlanHost | null;
    if (!host || host.hidden || host.classList.contains('closing')) return;
    host.classList.remove('on');
    host.classList.add('closing');
    document.body.classList.remove('hplan-open');
    setTimeout(() => {
      host.hidden = true;
      host.classList.remove('closing');
    }, 220);
  }

  function onPlanClick(ev: MouseEvent): void {
    const el = (ev.target as Element | null)?.closest('[data-plan]') as HTMLElement | null;
    const host = document.getElementById('hplan') as PlanHost | null;
    if (!host) return;
    if (!el) {
      /* The scrim is the card's backdrop, not a control: a stray click on it
         must not close a plan the learner may be reading. */
      return;
    }
    const what = el.dataset.plan;
    const plan: StudyPlanRecord | null | undefined = host._plan ?? null;
    if (what === 'close') {
      markSeen();
      hidePlan();
      const tile = document.getElementById('hometoggle');
      if (tile) tile.focus();
      return;
    }
    /* One tap on the handle picks a section up; the same tap puts it down. */
    if (what === 'pick') {
      const id = el.dataset.id ?? '';
      if (pickedId === id) endPick(host, plan);
      else startPick(host, plan, id);
      return;
    }
    if (what === 'pick-off') { endPick(host, plan); return; }
    if (what === 'pick-up') { step(host, plan, -1); return; }
    if (what === 'pick-down') { step(host, plan, 1); return; }
    if (what === 'manual-off') {
      /* Back to the order the evidence gives. The plan itself carries the
         learner's order, so this asks the engine to put its own back rather
         than only forgetting the order on screen. */
      pickedId = null;
      manualOrder = null;
      if (plan) studyPlan.clearOrder(plan);
      paintPlan(plan ?? null);
      return;
    }
    /* The assessment is a section like the others, but opening it means opening
       the paper: the saved attempt is resumed, never restarted. */
    const openPanel = (panel: string | undefined): void => {
      hidePlan();
      if (!panel) return;
      openSection(panel);
      if (panel === 'lvlpanel') {
        ports.startCheck();
      }
    };
    if (what === 'open') {
      /* While a section is held, a tap on a row is the place it goes, not a
         request to open that row. Opening is what the tap means when nothing
         is held. */
      if (pickedId) { placeAt(host, plan, el.dataset.panel ?? ''); return; }
      markSeen();
      openPanel(el.dataset.panel);
      return;
    }
    if (what === 'go') {
      markSeen();
      /* "Start" starts the first section as the card now shows it, which for a
         learner who has set an order is theirs and not the engine's. */
      const first = plan && plan.sections && plan.sections[0];
      openPanel(first ? first.id : 'lvlpanel');
    }
  }

  /* Is the sign-in gate up? It is the page's other overlay, and it is the door:
     a learner who has not signed in, or whose session has run out, is looking
     at that form and nothing else. */
  function gateUp(): boolean {
    const gate = document.getElementById('auth');
    return !!gate && !gate.hidden;
  }

  /* Called when the gate opens or closes. A plan already on screen steps
     behind it - the card covered the form the learner had to fill in - and a
     plan that was held back is offered once the gate is gone. */
  function behindGate(up: boolean): void {
    if (up) { hidePlan(); return; }
    if (!lastData) return;
    maybePlan(lastData);
  }

  /* The plan asks to be looked at once per session, and only when Home is the
     page on screen: a card that opened over Chat would be a pop-up, not a
     dashboard. And never over the gate: this card is the only thing on the page
     that sits above everything, so it would cover the way in. */
  function maybePlan(s: HomeData): void {
    if (seenThisSession()) return;
    if (gateUp()) return;
    if (ports.panelsOpen() !== 'hpanel') return;
    showPlan(s);
  }

  /* ---- load + paint ----------------------------------------------------- */
  async function collect(): Promise<{path: PathSummary | null; grammar: GrammarRow[]; stories: StoryCatalogRow[]}> {
    const path = await ports.pathSummary();
    let grammar: GrammarRow[] = [];
    try {
      grammar = ports.grammarList();
      if (!grammar.length) {
        await ports.loadGrammar();
        grammar = ports.grammarList();
      }
    } catch { /* the shelf is optional to Home */ }
    let stories: StoryCatalogRow[] = [];
    try {
      await ports.storiesLoad();
      stories = ports.storiesCatalog();
    } catch { /* same */ }
    return {path, grammar, stories};
  }

  async function refresh(force?: boolean): Promise<HomeData | null> {
    const box = body();
    if (!box) return null;
    if (!force && lastRender && Date.now() - lastRender < CACHE_MS && lastData) {
      return lastData;
    }
    if (busy) return busy;
    if (!lastData) {
      box.innerHTML = '<div class="hwrap"><div class="hskel" style="min-height:150px"></div>' +
        '<div class="hgrid"><div class="hskel"></div><div class="hskel"></div></div></div>';
    }
    busy = (async () => {
      let aux;
      try { aux = await collect(); }
      catch (e) {
        console.warn('home:', e);
        aux = {path: null, grammar: [], stories: []};
      }
      const level = levelState();
      setTier(level.overall);
      const skills = skillRows(level);
      const goalRow = goal();
      const dates = activity();
      const wk = weekStats(dates);
      const path = aux.path;
      const rec = recommend(level, path, skills, aux);
      const weekly = ports.weeklySummary();
      const mastery = masteryTotal();
      const st = streak(dates);
      const history = level.history;
      const levelUp = history.length > 1 &&
        rankOf(history[0]?.overall) > rankOf(history[1]?.overall);
      const storyProgress = aux.stories.map((x) => ports.storiesProgress(x.id));
      const data: HomeData = {
        path, level, skills, rec, weekly, mastery, streak: st, week: wk,
        goal: goalRow,
        study: ports.study().stats(),
        activity: dates, storiesStarted: storyProgress.some((p) => p.started),
        storiesFinished: storyProgress.some((p) => p.finished), levelUp,
      };
      lastData = data;
      const beforeCheck = !level.result;
      const html = '<div class="hwrap">' + hero(data) +
        (beforeCheck
          ? '<div class="hgrid hgrid-first"><div class="hstack">' + recCard(data) +
            '</div><div class="hstack">' + weekCard(data) + '</div></div>'
          : '<div class="hgrid"><div class="hstack">' + skillsCard(data) +
            '</div><div class="hstack">' + recCard(data) + weekCard(data) +
            continueCard(data) +
            '</div></div>') +
        slipCard() + achievements(data) + insights(data) + '</div>';
      box.innerHTML = html;
      bind(box);
      lastRender = Date.now();
      busy = null;
      /* The plan follows the result, whether or not the card is on screen: a
         retake is a new plan before anyone asks to see it, so Home never shows
         a card built from a result the learner has already replaced. */
      if (level.result) {
        const fresh = studyPlan.ensure(level.result as import('./studyPlan').PlanResult, accountId(), planContext(data));
        if (fresh && fresh.fingerprint !== shownPlan && shownPlan !== null) {
          clearSeen();
        }
      }
      maybePlan(data);
      return data;
    })();
    try { return await busy; }
    catch (e) {
      busy = null;
      box.innerHTML = '<div class="hempty">Home could not read your records just now. Your sections still work; reopen Home to try again.</div>';
      throw e;
    }
  }

  /* Panels fill themselves lazily. Opening one from Home has to run the same
     on-open hook the toolbar uses, or a generated panel (the level check, the
     review list) appears empty. */
  function openSection(id: string): void {
    const hook = ports.panelHook(id);
    ports.openPanel(id, hook);
  }

  function closeHelp(root: HTMLElement): void {
    root.querySelectorAll<HTMLElement>('[data-help-panel]').forEach((p) => { p.hidden = true; });
    root.querySelectorAll('[data-help]').forEach((b) => b.setAttribute('aria-expanded', 'false'));
  }

  function toggleHelp(root: HTMLElement, btn: HTMLElement): void {
    const panel = root.querySelector<HTMLElement>('[data-help-panel="' + btn.dataset.help + '"]');
    const opening = !!panel && panel.hidden;
    closeHelp(root);
    if (!panel || !opening) return;
    panel.hidden = false;
    btn.setAttribute('aria-expanded', 'true');
  }

  function bind(root: HTMLElement): void {
    if (handlers.has(root)) return;
    handlers.add(root);
    /* The ? on a card head: one line, one card at a time, and the same control
       closes it again. It is a button rather than a title attribute because a
       touch screen never shows a title, and this page runs in a WebView. */
    root.addEventListener('click', (ev) => {
      const help = (ev.target as Element | null)?.closest('[data-help]') as HTMLElement | null;
      if (help && root.contains(help)) {
        toggleHelp(root, help);
        return;
      }
      const el = (ev.target as Element | null)?.closest('[data-home]') as HTMLElement | null;
      if (!el || !root.contains(el)) return;
      const what = el.dataset.home;
      if (what === 'goal') {
        editingGoal = !editingGoal;
        refresh(true);
        return;
      }
      if (what === 'goalset') {
        const m = Number(el.dataset.min);
        if (GOAL_MINUTES.indexOf(m) >= 0) write(GOAL_KEY, {minutes: m});
        editingGoal = false;
        refresh(true);
        return;
      }
      if (what === 'weekly') {

        ports.weeklyOpen(el.dataset.view === 'result' ? 'result' : 'quiz');
        return;
      }
      if (what === 'panel') {
        const p = el.dataset.panel;
        if (!p) return;
        openSection(p);
        return;
      }
      if (what === 'check') {
        openSection('lvlpanel');
        ports.startCheck();
        return;
      }
      if (what === 'continue') {
        ports.pathResume();
        return;
      }
      if (what === 'plan') {
        /* Opened by hand, so it is not "asking" any more: the session flag is
           written here too, or closing Home and coming back would re-open it. */
        markSeen();
        showPlan(lastData);
        return;
      }
      if (what === 'rec') {
        start(lastData && lastData.rec);
      }
    });
    root.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Escape') return;
      if (root.querySelector('[data-help-panel]:not([hidden])')) closeHelp(root);
    });
  }

  async function start(rec: Recommendation | null | undefined): Promise<void> {
    if (!rec || !rec.action) return;
    const a = rec.action;
    if (a.type === 'panel') {
      openSection(a.panel);
      if (a.panel === 'lvlpanel' && a.start) {
        ports.startCheck();
      }
      return;
    }
    if (a.type === 'grammar') {
      ports.openPanel('gpanel');
      ports.grammarOpen(a.id || '');


      return;
    }
    if (a.type === 'story') {
      if (!ports.storiesOpen(a.id || '')) ports.openPanel('stpanel');

      return;
    }
    if (a.type === 'path') {
      ports.pathResume();

      return;
    }
  }

  /* ---- views ------------------------------------------------------------ */
  function open(): void {
    if (ports.isKids()) return;

    if (ports.panelsOpen() === 'hpanel') {
      refresh(true);
      return;
    }
    ports.openPanel('hpanel', () => { void refresh(true); });
  }

  function openChat(): void {
    ports.closeAllPanels();
    const tile = document.getElementById('chattoggle');
    if (tile) tile.classList.add('on');
    const input = document.getElementById('input') as HTMLElement | null;
    if (input && window.matchMedia('(min-width: 700px)').matches) input.focus();
  }

  function paintChatTile(): void {
    const tile = document.getElementById('chattoggle');
    if (!tile) return;
    const on = !ports.panelsOpen();
    tile.classList.toggle('on', on);
    tile.setAttribute('aria-expanded', on ? 'true' : 'false');
  }

  function init(): void {
    const box = body();
    if (!box) return;

      /* One close, two jobs: the Chat tile has to come back, and a plan card
         must not outlive the page it belongs to. The plan itself is kept. */
    ports.onPanelClose('hpanel', () => { paintChatTile(); markSeen(); hidePlan(); });

    const app = document.querySelector('.app');
    if (app && window.MutationObserver) {
      new MutationObserver(() => { paintChatTile(); }).observe(app, {attributes: true, attributeFilter: ['class']});
    }
    const fresh = document.getElementById('chnew');
    if (fresh) {
      fresh.addEventListener('click', () => {
        const clear = document.getElementById('chatclear');
        if (clear) (clear as HTMLElement).click();
        openChat();
      });
    }
    paintChatTile();

    /* Home is the adult landing view. It is opened once the shell is ready
       and again after a sign-in or a band change, but never over a section
       the learner has already opened. */
    const land = (force: boolean): void => {
      try {
        if (ports.isKids()) return;
        if (!force && ports.panelsOpen()) return;
        open();
      } catch { /* the auth card may still be up */ }
    };
    setTimeout(() => land(false), 450);
    document.addEventListener('fluentify:signed-in', () => land(false));
    document.addEventListener('fluentify:experience', () => {
      if (ports.panelsOpen() === 'hpanel') void refresh(true);
      else land(false);
    });
  }

  const api: HomeApi = {init, open, openChat, refresh, start, behindGate};
  return api;
}
