/* ---- the spaced-repetition ledger ---------------------------------------
 * One schedule for everything the learner meets: a word saved to Review, a
 * ticked item from Today's English, a weekly-quiz answer, a word met in
 * Vocab. This file is that schedule, in TypeScript. It used to be the
 * `Mastery` object inside webapp.py's page string; the rules are unchanged,
 * and the stored record is unchanged, so a ledger written by the old page
 * still loads.
 *
 * The rules, in one place:
 *   - a new item is due at once, and seeding never overwrites a record that
 *     already exists, so two surfaces cannot reset each other's dates;
 *   - four answers move the date: Again keeps it due today and counts a
 *     lapse, Hard grows it slowly, Good grows it by the ease, Easy fastest;
 *   - the interval is capped at 180 days and the ease never falls below 1.3;
 *   - retention is measured, not asserted: a review after a gap of 6-10 days
 *     (or 25-35) is a probe, and only Good/Easy count as recalled;
 *   - the record is bounded to the newest 600 items by the day first met,
 *     because an unbounded ledger is a record that eventually cannot be
 *     written, and a corrupt record reads as empty instead of throwing.
 *
 * Storage is a port, so the schedule can be run in node with no browser:
 * web/app/test/mastery.test.ts does exactly that.
 */
import type { MasteryItem, MasterySeed, MasteryState } from './types';

export const MASTERY_KEY = 'fluentify.mastery.v1';
export const MASTERY_KEEP = 600;
export const MAX_DAYS = 180;
const DUE_NOW = 0;
const START_EASE = 2.5;
const MIN_EASE = 1.3;
const MAX_EASE = 3.2;

export interface MasteryStorage {
  read(): string | null;
  write(value: string): void;
}

export interface DailyCatalog {
  words?: { id: string; en?: string; fa?: string; level?: string }[];
  expressions?: { id: string; en?: string; fa?: string; level?: string }[];
  [kind: string]: unknown;
}

export interface Retention {
  at7: { n: number; good: number };
  at30: { n: number; good: number };
  pct7: number | null;
  pct30: number | null;
}

export interface MasteryStats {
  total: number;
  due: number;
  learning: number;
  mature: number;
}

function pad(n: number): string {
  return String(n).padStart(2, '0');
}

export function keyOf(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/* Days as integers on the UTC grid: date keys are calendar labels, so adding
   a day must not depend on the device's zone or on a daylight-saving night. */
export function dayOf(key: string): number {
  const p = String(key).split('-').map(Number);
  return Math.round(Date.UTC(p[0] ?? 0, (p[1] ?? 1) - 1, p[2] ?? 1) / 86400000);
}

export function keyOfDay(n: number): string {
  const d = new Date(n * 86400000);
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
}

export function addDays(key: string, n: number): string {
  return keyOfDay(dayOf(key) + n);
}

export function itemKey(kind: string, id: string): string {
  return `${kind || 'word'}:${String(id)}`;
}

function num(value: unknown, fallback: number, min: number): number {
  const n = Number(value);
  return Number.isFinite(n) && n >= min ? n : fallback;
}

function pair(value: unknown): [number, number] {
  return Array.isArray(value)
    ? [Number(value[0]) || 0, Number(value[1]) || 0]
    : [0, 0];
}

/** Read the stored record. A corrupt record reads as empty. */
export function readState(storage: MasteryStorage): MasteryState {
  try {
    const raw = storage.read();
    const state: unknown = raw ? JSON.parse(raw) : null;
    const src =
      state && typeof state === 'object' &&
      (state as { items?: unknown }).items &&
      typeof (state as { items?: unknown }).items === 'object'
        ? ((state as { items: Record<string, unknown> }).items)
        : {};
    const items: Record<string, MasteryItem> = {};
    for (const k of Object.keys(src)) {
      const it = src[k];
      if (!it || typeof it !== 'object') continue;
      const r = it as Record<string, unknown>;
      items[k] = {
        k,
        kind: typeof r['kind'] === 'string' ? r['kind'] : 'word',
        en: typeof r['en'] === 'string' ? r['en'] : '',
        fa: typeof r['fa'] === 'string' ? r['fa'] : '',
        level: typeof r['level'] === 'string' ? r['level'] : '',
        first: typeof r['first'] === 'string' ? r['first'] : '',
        due: typeof r['due'] === 'string' ? r['due'] : '',
        iv: num(r['iv'], 0, 0),
        ease: num(r['ease'], START_EASE, MIN_EASE),
        reps: num(r['reps'], 0, 0),
        lapses: num(r['lapses'], 0, 0),
        last: typeof r['last'] === 'string' ? r['last'] : '',
        r7: pair(r['r7']),
        r30: pair(r['r30']),
      };
    }
    return { items };
  } catch {
    return { items: {} };
  }
}

/** Write the record, keeping only the newest 600 by the day first met. */
export function writeState(storage: MasteryStorage, state: MasteryState): MasteryState {
  const items = state?.items ?? {};
  const keys = Object.keys(items).sort((a, b) => {
    const x = items[a]?.first || '';
    const y = items[b]?.first || '';
    return x < y ? 1 : x > y ? -1 : a < b ? -1 : 1;
  }).slice(0, MASTERY_KEEP);
  const kept: Record<string, MasteryItem> = {};
  for (const k of keys) kept[k] = items[k] as MasteryItem;
  try {
    storage.write(JSON.stringify({ items: kept }));
  } catch {
    /* private mode or a full disk: the line still plays */
  }
  return { items: kept };
}

/* A new item is due immediately: it was just met and has never been recalled
   once, so the first thing the line should ask is whether any of it stuck.
   `seed` never overwrites a record that already exists. */
export function seed(state: MasteryState, seeds: MasterySeed[], today: string): MasteryState {
  const items = state?.items ?? {};
  const day = today || '';
  for (const s of seeds ?? []) {
    if (!s || !s.key || items[s.key]) continue;
    items[s.key] = {
      k: s.key,
      kind: s.kind || 'word',
      en: s.en || '',
      fa: s.fa || '',
      level: s.level || '',
      first: s.day || day,
      due: day || s.day || '',
      iv: 0, ease: START_EASE, reps: 0, lapses: 0, last: '',
      r7: [0, 0], r30: [0, 0],
    };
  }
  return state;
}

/* Everything the daily store has ticked, as seeds. A tick is the only proof
   the app has that the item was met, so it is the only thing that can put an
   item in the line. Conversations are not quiz content and never enter it. */
export function seedDaily(
  state: MasteryState,
  catalog: DailyCatalog,
  days: Record<string, string[]>,
  today: string,
): MasteryState {
  const seeds: MasterySeed[] = [];
  const store = days && typeof days === 'object' ? days : {};
  const rows = (kind: string) =>
    (catalog && Array.isArray(catalog[kind]) ? catalog[kind] : []) as
      { id: string; en?: string; fa?: string; level?: string }[];
  for (const day of Object.keys(store).sort()) {
    for (const id of store[day] ?? []) {
      const kind = /^w\d+$/.test(id) ? 'word'
        : /^e\d+$/.test(id) ? 'expression' : null;
      if (!kind) continue;
      const row = rows(kind === 'word' ? 'words' : 'expressions')
        .find((r) => r && r.id === id);
      if (!row || !row.en) continue;
      seeds.push({
        key: itemKey(kind, id), kind, en: row.en,
        fa: row.fa || '', level: row.level || '', day,
      });
    }
  }
  return seed(state, seeds, today);
}

/* One answer, one new date. `gap` is how long the item actually survived
   since it was last asked, which is what the retention counters record - not
   how the learner feels about the word. */
export function grade(
  state: MasteryState, key: string, verdict: number, today: string,
): MasteryState {
  const items = state?.items ?? {};
  const v = Math.max(0, Math.min(3, Number(verdict) || 0));
  let it = items[key];
  if (!it) {
    it = items[key] = {
      k: key, kind: 'word', en: '', fa: '', level: '',
      first: today, due: today, iv: 0, ease: START_EASE, reps: 0, lapses: 0,
      last: '', r7: [0, 0], r30: [0, 0],
    };
  }
  it.r7 = pair(it.r7);
  it.r30 = pair(it.r30);
  const todayN = dayOf(today);
  if (it.last) {
    const gap = todayN - dayOf(it.last);
    const recall = v >= 2 ? 1 : 0;
    if (gap >= 6 && gap <= 10) { it.r7[0] += 1; it.r7[1] += recall; }
    if (gap >= 25 && gap <= 35) { it.r30[0] += 1; it.r30[1] += recall; }
  }

  let iv = Number(it.iv) || 0;
  let ease = Number(it.ease) || START_EASE;
  if (v === 0) {
    iv = DUE_NOW; ease = Math.max(MIN_EASE, ease - 0.2);
    it.lapses = (it.lapses || 0) + 1;
  } else if (v === 1) {
    iv = Math.max(1, Math.round((iv || 1) * 1.2));
    ease = Math.max(MIN_EASE, ease - 0.15);
  } else if (v === 2) {
    iv = iv ? Math.max(iv + 1, Math.round(iv * ease)) : 1;
  } else {
    iv = Math.max(2, Math.round((iv || 1) * ease * 1.3));
    ease = Math.min(MAX_EASE, ease + 0.1);
  }
  it.iv = Math.min(MAX_DAYS, iv);
  it.ease = Math.round(ease * 100) / 100;
  it.reps = (it.reps || 0) + 1;
  it.last = today;
  it.due = addDays(today, it.iv);
  items[key] = it;
  return state;
}

/* Everything whose date has arrived, oldest first. An item with no date is
   due: it has never been scheduled, so it is not something to skip. */
export function due(state: MasteryState, today: string): MasteryItem[] {
  const items = state?.items ?? {};
  const out: MasteryItem[] = [];
  for (const k of Object.keys(items)) {
    const it = items[k];
    if (!it) continue;
    if (it.due && it.due > today) continue;
    out.push(it);
  }
  out.sort((a, b) => (a.due < b.due ? -1 : a.due > b.due ? 1 : a.k < b.k ? -1 : 1));
  return out;
}

/* When the line next has something in it, or null when it is empty. */
export function nextDue(state: MasteryState): string | null {
  const items = state?.items ?? {};
  const keys = Object.keys(items).filter((k) => items[k]?.due);
  if (!keys.length) return null;
  keys.sort((a, b) => ((items[a]?.due ?? '') < (items[b]?.due ?? '') ? -1 : 1));
  return items[keys[0] as string]?.due ?? null;
}

/* The measured claim: of the reviews that happened after a real gap, how
   many were recalled. n is the count, good the ones answered good or easy. */
export function retention(state: MasteryState): Retention {
  const items = state?.items ?? {};
  const at7 = { n: 0, good: 0 };
  const at30 = { n: 0, good: 0 };
  for (const k of Object.keys(items)) {
    const it = items[k];
    if (!it) continue;
    const r7 = pair(it.r7);
    const r30 = pair(it.r30);
    at7.n += r7[0]; at7.good += r7[1];
    at30.n += r30[0]; at30.good += r30[1];
  }
  const pct = (x: { n: number; good: number }) =>
    (x.n ? Math.round((x.good / x.n) * 100) : null);
  return { at7, at30, pct7: pct(at7), pct30: pct(at30) };
}

export function stats(state: MasteryState, today: string): MasteryStats {
  const items = state?.items ?? {};
  const keys = Object.keys(items);
  return {
    total: keys.length,
    due: due(state, today).length,
    learning: keys.filter((k) => (items[k]?.iv || 0) < 21).length,
    mature: keys.filter((k) => (items[k]?.iv || 0) >= 21).length,
  };
}

/** The page's one ledger, as the object the rest of the app has always
 *  called. `window.Mastery` is this object, so the page's own modules that
 *  still call it read and write the same record through the same rules. */
export interface MasteryApi {
  KEY: string;
  KEEP: number;
  MAX_DAYS: number;
  DUE_NOW: number;
  VERDICTS: string[];
  keyOf(date: Date): string;
  dayOf(key: string): number;
  keyOfDay(n: number): string;
  addDays(key: string, n: number): string;
  itemKey(kind: string, id: string): string;
  read(): MasteryState;
  write(state: MasteryState): MasteryState;
  seed(state: MasteryState, seeds: MasterySeed[], today: string): MasteryState;
  seedDaily(
    state: MasteryState, catalog: DailyCatalog,
    days: Record<string, string[]>, today: string,
  ): MasteryState;
  grade(state: MasteryState, key: string, verdict: number, today: string): MasteryState;
  due(state: MasteryState, today: string): MasteryItem[];
  next(state: MasteryState): string | null;
  retention(state: MasteryState): Retention;
  stats(state: MasteryState, today: string): MasteryStats;
}

export function createMastery(storage: MasteryStorage): MasteryApi {
  return {
    KEY: MASTERY_KEY,
    KEEP: MASTERY_KEEP,
    MAX_DAYS,
    DUE_NOW,
    VERDICTS: ['again', 'hard', 'good', 'easy'],
    keyOf,
    dayOf,
    keyOfDay,
    addDays,
    itemKey,
    read: () => readState(storage),
    write: (state) => writeState(storage, state),
    seed,
    seedDaily,
    grade,
    due,
    next: nextDue,
    retention,
    stats,
  };
}
