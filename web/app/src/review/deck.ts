/* ---- the review deck ---------------------------------------------------
 * The saved words, their cursor and their grades: one store, owned here.
 *
 * This used to be the `Review` object inside webapp.py's page string, which
 * built its own DOM on every change. The store is now TypeScript and the DOM
 * is React's, so the two cannot disagree about what is saved - the same
 * reason the page's other panel stores are being moved over.
 *
 * Two behaviours are deliberately kept, because the rest of the page depends
 * on them:
 *
 *   - a word saved here is seeded into the spaced-repetition ledger once, on
 *     load, and the seed never overwrites an existing schedule;
 *   - grading a card writes a verdict into that same ledger, so the Due line
 *     and the deck cannot drift apart.
 */
import type {
  DeckStorage,
  MasteryPort,
  MasterySeed,
  ReviewItem,
  WordEntry,
} from './types';

const MAX_DOTS = 60;

function clean(raw: unknown): ReviewItem[] {
  if (!Array.isArray(raw)) return [];
  const out: ReviewItem[] = [];
  for (const row of raw) {
    if (!row || typeof row !== 'object') continue;
    const r = row as Record<string, unknown>;
    if (typeof r['en'] !== 'string' || !r['en']) continue;
    const forms = Array.isArray(r['forms'])
      ? r['forms'].filter((f): f is string => typeof f === 'string' && f.length > 0)
      : [];
    out.push({
      en: r['en'],
      fa: typeof r['fa'] === 'string' ? r['fa'] : '',
      pos: typeof r['pos'] === 'string' ? r['pos'] : '',
      forms,
      level: typeof r['level'] === 'string' && r['level'] ? r['level'] : 'A1',
      ok: r['ok'] === true,
      streak: typeof r['streak'] === 'number' ? r['streak'] : 0,
    });
  }
  return out;
}

export class ReviewDeck {
  private items: ReviewItem[] = [];
  private readonly listeners = new Set<() => void>();
  /** Bumped on every mutation; `useSyncExternalStore` compares it. */
  private version = 0;

  constructor(
    private readonly storage: DeckStorage,
    private readonly mastery: MasteryPort,
  ) {}

  /* ---- reading ------------------------------------------------------ */

  /* An arrow property, not a method: useSyncExternalStore is handed this
     function on its own, and a prototype method called that way has no this. */
  snapshot = (): readonly ReviewItem[] => this.items;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  get count(): number {
    return this.items.length;
  }

  get mastered(): number {
    return this.items.filter((i) => i.ok).length;
  }

  percent(): number {
    if (!this.items.length) return 0;
    return Math.round((this.mastered / this.items.length) * 100);
  }

  has(word: string): boolean {
    const w = (word || '').toLowerCase();
    return this.items.some((i) => i.en.toLowerCase() === w);
  }

  at(index: number): ReviewItem | null {
    return this.items[index] ?? null;
  }

  /* ---- writing ------------------------------------------------------ */

  load(): void {
    let parsed: unknown = null;
    try {
      const raw = this.storage.read();
      parsed = raw ? JSON.parse(raw) : null;
    } catch {
      parsed = null;
    }
    this.items = clean(parsed);
    this.seedLedger();
    this.changed();
  }

  add(entry: WordEntry | null | undefined): boolean {
    if (!entry || !entry.en) return false;
    if (this.has(entry.en)) return false;
    this.items = [
      ...this.items,
      {
        en: entry.en,
        fa: entry.fa || '',
        pos: entry.pos || '',
        forms: (entry.forms || []).map((f) => f.f).filter(Boolean),
        level: entry.level || 'A1',
        ok: false,
        streak: 0,
      },
    ];
    this.save();
    this.seedLedger();
    this.changed();
    return true;
  }

  remove(word: string): void {
    const w = (word || '').toLowerCase();
    this.items = this.items.filter((i) => i.en.toLowerCase() !== w);
    this.save();
    this.changed();
  }

  toggle(entry: WordEntry): boolean {
    if (this.has(entry.en)) {
      this.remove(entry.en);
      return false;
    }
    this.add(entry);
    return true;
  }

  /** Clear the grades, not the words: the deck is still what they chose. */
  restart(): void {
    this.items = this.items.map((i) => ({ ...i, ok: false, streak: 0 }));
    this.save();
    this.changed();
  }

  clear(): void {
    this.items = [];
    this.save();
    this.changed();
  }

  /** One answer on one card: known or not, plus the ledger's verdict. */
  grade(item: ReviewItem, known: boolean): void {
    const index = this.items.findIndex((i) => i.en === item.en);
    if (index < 0) return;
    const current = this.items[index] as ReviewItem;
    const next: ReviewItem = {
      ...current,
      ok: known,
      streak: known ? (current.streak || 0) + 1 : 0,
    };
    this.items = this.items.map((i, j) => (j === index ? next : i));
    this.save();
    this.record(current.en, known);
    this.changed();
  }

  /** Grade a word that came from the ledger rather than from this deck. */
  gradeWord(word: string, known: boolean): void {
    const item = this.items.find((i) => i.en === word);
    if (item) {
      this.grade(item, known);
      return;
    }
    this.record(word, known);
    this.changed();
  }

  due(today: string): { item: ReviewItem | null; led: import('./types').MasteryItem }[] {
    const ledger = this.mastery.read();
    return this.mastery.due(ledger, today).map((led) => ({
      led,
      item: this.items.find((i) => i.en.toLowerCase() === led.en.toLowerCase()) ?? null,
    }));
  }

  /* ---- internals ---------------------------------------------------- */

  private record(word: string, known: boolean): void {
    const ledger = this.mastery.read();
    const key = this.mastery.itemKey('saved', word.toLowerCase());
    /* A word graded from the due line may have no deck entry at all; seeding
       it first is what gives the ledger a title to show. */
    const seeded = this.mastery.seed(ledger, [{
      key, kind: 'saved', en: word,
      fa: this.items.find((i) => i.en === word)?.fa ?? '',
      level: this.items.find((i) => i.en === word)?.level ?? '',
    }], this.mastery.keyOf(new Date()));
    this.mastery.write(this.mastery.grade(seeded, key, known ? 2 : 0,
      this.mastery.keyOf(new Date())));
  }

  private seedLedger(): void {
    if (!this.items.length) return;
    const today = this.mastery.keyOf(new Date());
    const seeds: MasterySeed[] = this.items.map((i) => ({
      key: this.mastery.itemKey('saved', i.en.toLowerCase()),
      kind: 'saved',
      en: i.en,
      fa: i.fa,
      level: i.level,
    }));
    this.mastery.write(this.mastery.seed(this.mastery.read(), seeds, today));
  }

  private save(): void {
    try {
      this.storage.write(JSON.stringify(this.items));
    } catch {
      /* A full or blocked localStorage must not take the panel down. */
    }
  }

  private changed(): void {
    this.version += 1;
    for (const listener of this.listeners) listener();
  }
}

export { MAX_DOTS };
