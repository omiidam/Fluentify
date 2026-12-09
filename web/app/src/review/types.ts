/* ---- the review deck's data -------------------------------------------
 * One saved word, as the page has always stored it under fluentify.review.
 * The shape is the stored shape: a deck written by the old Python-owned page
 * has to keep loading, so nothing here is renamed and every field is
 * optional-tolerant on the way in.
 */
export interface ReviewItem {
  en: string;
  fa: string;
  pos: string;
  /** Inflected forms, already flattened from `{f}` entries when saved. */
  forms: string[];
  /** CEFR band, "A1" when the word carried none. */
  level: string;
  ok: boolean;
  streak: number;
  /** The canonical word (or word-sense) this card stands for.
   *
   *  A shelf word has only its spelling to go on, so that becomes the id.
   *  Anything that arrives with a real id keeps it, which is what lets two
   *  senses of one spelling live side by side instead of merging. */
  id: string;
  /** The last verdict given on this card, so the four controls can show
   *  which one was pressed. Null until the card has been graded once. */
  last: Verdict | null;
}

/** The word card a learner taps the bookmark on. */
export interface WordEntry {
  en: string;
  fa?: string;
  pos?: string;
  forms?: { f: string }[];
  level?: string;
  /** A canonical id, when the surface that built the card has one. */
  id?: string;
}

/** The four answers a review card takes, in the schedule's own order. */
export type Verdict = 0 | 1 | 2 | 3;

/** One entry of the spaced-repetition ledger (`fluentify.mastery.v1`).
 *  The full stored shape: `first` is the day first met (the bound keeps the
 *  newest by it) and `r7`/`r30` are the retention counters - reviews after
 *  a 6-10 day (or 25-35 day) gap, and how many of those were recalled. */
export interface MasteryItem {
  k: string;
  kind: string;
  en: string;
  fa: string;
  level: string;
  first: string;
  due: string;
  iv: number;
  ease: number;
  reps: number;
  lapses: number;
  last: string;
  r7: [number, number];
  r30: [number, number];
}

export interface MasteryState {
  items: Record<string, MasteryItem>;
}

export interface MasterySeed {
  key: string;
  kind: string;
  en: string;
  fa: string;
  level: string;
  /** The day the item was met, when that is not today (a daily tick). */
  day?: string;
}

/* ---- ports -------------------------------------------------------------
 * The deck is pure apart from these two: where it persists, and the spaced
 * repetition ledger it feeds. Both are injected so the store can be run in
 * node with no browser and no page, which is what web/app/test/deck.test.ts
 * does.
 */
export interface DeckStorage {
  read(): string | null;
  write(value: string): void;
}

export interface MasteryPort {
  keyOf(date: Date): string;
  itemKey(kind: string, id: string): string;
  read(): MasteryState;
  write(state: MasteryState): void;
  seed(state: MasteryState, seeds: MasterySeed[], today: string): MasteryState;
  grade(state: MasteryState, key: string, verdict: number, today: string): MasteryState;
  due(state: MasteryState, today: string): MasteryItem[];
}

export type ReviewMode = 'cards' | 'due' | 'list';
