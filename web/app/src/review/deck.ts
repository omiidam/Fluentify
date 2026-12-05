/* ---- the review deck ---------------------------------------------------
 * The saved words, their cursor and their grades: one store, owned here.
 *
 * This used to be the `Review` object inside webapp.py's page string, which
 * built its own DOM on every change. The store is now TypeScript and the DOM
 * is React's (plus the one bookmark control below), so the two cannot
 * disagree about what is saved - the same reason the page's other panel
 * stores are being moved over.
 *
 * Three behaviours are deliberately kept, because the rest of the page
 * depends on them:
 *
 *   - a word saved here is seeded into the spaced-repetition ledger once, on
 *     load, and the seed never overwrites an existing schedule;
 *   - grading a card writes a verdict into that same ledger, so the Due line
 *     and the deck cannot drift apart;
 *   - the record's shape is the stored shape. A deck written by the old
 *     Python-owned page still loads, and a word saved twice is saved once.
 *
 * What is new is that the verdict is no longer flattened to true/false on
 * its way in. Again, Hard, Good and Easy are four answers to the same
 * question, and the schedule treats four differently - so all four reach the
 * ledger as themselves.
 */
import type {
  DeckStorage,
  MasteryPort,
  MasterySeed,
  ReviewItem,
  Verdict,
  WordEntry,
} from './types';

const MAX_DOTS = 60;

/** The one identity rule: a canonical id if the card has one, else the word.
 *
 *  A shelf word carries no id, so its spelling is all there is to key on and
 *  it becomes the id. A word that arrives from a surface that does know its
 *  canonical id keeps it - and then two senses of one spelling stay two
 *  cards instead of collapsing into the first one saved. */
export function identityOf(entry: { id?: string; en: string }): string {
  const id = String(entry.id ?? '').trim();
  if (id) return id;
  return String(entry.en ?? '').trim().toLowerCase();
}

function clean(raw: unknown): ReviewItem[] {
  if (!Array.isArray(raw)) return [];
  const out: ReviewItem[] = [];
  const seen = new Set<string>();
  for (const row of raw) {
    if (!row || typeof row !== 'object') continue;
    const r = row as Record<string, unknown>;
    if (typeof r['en'] !== 'string' || !r['en']) continue;
    const forms = Array.isArray(r['forms'])
      ? r['forms'].filter((f): f is string => typeof f === 'string' && f.length > 0)
      : [];
    const id = identityOf({
      id: typeof r['id'] === 'string' ? r['id'] : undefined,
      en: r['en'],
    });
    /* Two rows that resolve to one identity are one card: a deck saved before
       ids existed can otherwise hold the same word under two spellings. */
    if (seen.has(id)) continue;
    seen.add(id);
    const last = r['last'];
    out.push({
      en: r['en'],
      fa: typeof r['fa'] === 'string' ? r['fa'] : '',
      pos: typeof r['pos'] === 'string' ? r['pos'] : '',
      forms,
      level: typeof r['level'] === 'string' && r['level'] ? r['level'] : 'A1',
      ok: r['ok'] === true,
      streak: typeof r['streak'] === 'number' ? r['streak'] : 0,
      id,
      last: last === 0 || last === 1 || last === 2 || last === 3 ? last : null,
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

  /** Is this word already saved? Accepts the entry the card has, or a word.
   *
   *  A string is looked up as a spelling, which is what the page's own code
   *  (and the bridge on window.Review) passes. An entry is looked up by its
   *  identity, so a card with a canonical id asks about that id. */
  has(what: string | { id?: string; en: string }): boolean {
    const id = typeof what === 'string' ? what.trim().toLowerCase() : identityOf(what);
    return this.items.some((i) => i.id === id);
  }

  /** The saved card for an identity, or null. */
  find(what: string | { id?: string; en: string }): ReviewItem | null {
    const id = typeof what === 'string' ? what.trim().toLowerCase() : identityOf(what);
    return this.items.find((i) => i.id === id) ?? null;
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
    if (this.has(entry)) return false;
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
        id: identityOf(entry),
        last: null,
      },
    ];
    this.save();
    this.seedLedger();
    this.changed();
    return true;
  }

  remove(what: string | { id?: string; en: string }): void {
    const id = typeof what === 'string' ? what.trim().toLowerCase() : identityOf(what);
    this.items = this.items.filter((i) => i.id !== id);
    this.save();
    this.changed();
  }

  toggle(entry: WordEntry): boolean {
    if (this.has(entry)) {
      this.remove(entry);
      return false;
    }
    this.add(entry);
    return true;
  }

  /** Clear the grades, not the words: the deck is still what they chose. */
  restart(): void {
    this.items = this.items.map((i) => ({ ...i, ok: false, streak: 0, last: null }));
    this.save();
    this.changed();
  }

  clear(): void {
    this.items = [];
    this.save();
    this.changed();
  }

  /** One answer on one card: Again, Hard, Good or Easy, to the ledger as is. */
  grade(item: ReviewItem, verdict: Verdict): void {
    const index = this.items.findIndex((i) => i.id === item.id);
    if (index < 0) return;
    const current = this.items[index] as ReviewItem;
    const known = verdict >= 2;
    const next: ReviewItem = {
      ...current,
      ok: known,
      streak: known ? (current.streak || 0) + 1 : 0,
      last: verdict,
    };
    this.items = this.items.map((i, j) => (j === index ? next : i));
    this.save();
    this.record(current, verdict);
    this.changed();
  }

  /** Grade a word that came from the ledger rather than from this deck. */
  gradeWord(what: string | { id?: string; en: string }, verdict: Verdict): void {
    const item = this.find(what);
    if (item) {
      this.grade(item, verdict);
      return;
    }
    const en = typeof what === 'string' ? what : what.en;
    this.record({ en, fa: '', level: '', id: typeof what === 'string'
      ? identityOf({ en: what }) : identityOf(what) }, verdict);
    this.changed();
  }

  due(today: string): { item: ReviewItem | null; led: import('./types').MasteryItem }[] {
    const ledger = this.mastery.read();
    return this.mastery.due(ledger, today).map((led) => ({
      led,
      item:
        this.items.find((i) => i.en.toLowerCase() === led.en.toLowerCase()) ??
        this.items.find((i) => i.id === led.k.split(':').slice(1).join(':')) ??
        null,
    }));
  }

  /* ---- internals ---------------------------------------------------- */

  private record(card: { en: string; fa: string; level: string; id: string },
                 verdict: Verdict): void {
    const ledger = this.mastery.read();
    const key = this.mastery.itemKey('saved', card.id);
    /* A word graded from the due line may have no deck entry at all; seeding
       it first is what gives the ledger a title to show. */
    const seeded = this.mastery.seed(ledger, [{
      key, kind: 'saved', en: card.en, fa: card.fa, level: card.level,
    }], this.mastery.keyOf(new Date()));
    this.mastery.write(this.mastery.grade(seeded, key, verdict,
      this.mastery.keyOf(new Date())));
  }

  private seedLedger(): void {
    if (!this.items.length) return;
    const today = this.mastery.keyOf(new Date());
    const seeds: MasterySeed[] = this.items.map((i) => ({
      key: this.mastery.itemKey('saved', i.id),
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
