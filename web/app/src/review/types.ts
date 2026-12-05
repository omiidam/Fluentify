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
}

/** The word card a learner taps ☆ on. */
export interface WordEntry {
  en: string;
  fa?: string;
  pos?: string;
  forms?: { f: string }[];
  level?: string;
}

/** One entry of the spaced-repetition ledger (`fluentify.mastery.v1`). */
export interface MasteryItem {
  k: string;
  kind: string;
  en: string;
  fa: string;
  level: string;
  due: string;
  iv: number;
  ease: number;
  reps: number;
  lapses: number;
  last: string;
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
}

/* ---- ports -------------------------------------------------------------
 * The deck is pure apart from these two: where it persists, and the spaced
 * repetition ledger it feeds. Both are injected so the store can be run in
 * node with no browser and no page, which is what tests/review.test.ts does.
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
