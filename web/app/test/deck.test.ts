/* The review deck's store, run against fakes for the two things it touches.
 *
 * The point of the store being pure is this file: no browser, no page, no
 * React. Every rule the panel depends on is asserted here - a word saved twice
 * is saved once, the empty state is reachable, grading moves the ledger and
 * does not empty the deck, and a deck written by the old Python-owned page
 * still loads.
 *
 *     cd web/app && bun test
 */
import { describe, expect, test } from 'bun:test';
import { ReviewDeck } from '../src/review/deck';
import type {
  DeckStorage,
  MasteryItem,
  MasteryPort,
  MasteryState,
} from '../src/review/types';

function memoryStorage(initial: string | null = null): DeckStorage & { value: string | null } {
  const box = {
    value: initial,
    read: () => box.value,
    write: (v: string) => {
      box.value = v;
    },
  };
  return box;
}

/** The ledger's behaviour, reduced to a schedule the tests can read back. */
function fakeMastery(): MasteryPort & { graded: { key: string; verdict: number }[] } {
  const graded: { key: string; verdict: number }[] = [];
  const port: MasteryPort & { graded: typeof graded } = {
    graded,
    keyOf: () => '2026-12-05',
    itemKey: (kind, id) => `${kind}:${id}`,
    read: () => ({ items: {} }),
    write: () => {},
    seed: (state: MasteryState, seeds) => {
      const items = { ...state.items };
      for (const s of seeds) {
        if (!items[s.key]) {
          items[s.key] = {
            k: s.key, kind: s.kind, en: s.en, fa: s.fa, level: s.level,
            due: '2026-12-06', iv: 1, ease: 2.5, reps: 0, lapses: 0,
            last: '', r7: [0, 0], r30: [0, 0],
          } as unknown as MasteryItem;
        }
      }
      return { items };
    },
    grade: (state, key, verdict) => {
      graded.push({ key, verdict });
      return state;
    },
    due: (state) => Object.values(state.items),
  };
  return port;
}

function deckWith(initial: string | null = null) {
  const storage = memoryStorage(initial);
  const mastery = fakeMastery();
  return { deck: new ReviewDeck(storage, mastery), storage, mastery };
}

describe('the review deck', () => {
  test('starts empty and stays valid', () => {
    const { deck } = deckWith();
    deck.load();
    expect(deck.count).toBe(0);
    expect(deck.percent()).toBe(0);
    expect(deck.at(0)).toBeNull();
  });

  test('loads a deck written by the old page', () => {
    const stored = JSON.stringify([
      { en: 'apple', fa: 'سیب', pos: 'noun', forms: ['apples'], level: 'A1', ok: true, streak: 2 },
      { en: 'run', fa: '', pos: 'verb', forms: [], ok: false, streak: 0 },
    ]);
    const { deck } = deckWith(stored);
    deck.load();
    expect(deck.count).toBe(2);
    expect(deck.has('Apple')).toBe(true);
    expect(deck.mastered).toBe(1);
    expect(deck.percent()).toBe(50);
    expect(deck.at(1)?.en).toBe('run');
    expect(deck.at(1)?.level).toBe('A1');
  });

  test('a word saved twice is saved once', () => {
    const { deck } = deckWith();
    deck.load();
    expect(deck.add({ en: 'apple', fa: 'سیب' })).toBe(true);
    expect(deck.add({ en: 'apple', fa: 'سیب' })).toBe(false);
    expect(deck.count).toBe(1);
    expect(deck.has('APPLE')).toBe(true);
  });

  test('saving writes the old storage key, so a reload keeps the words', () => {
    const { deck, storage } = deckWith();
    deck.load();
    deck.add({ en: 'apple', fa: 'سیب' });
    expect(JSON.parse(storage.value ?? '[]')).toEqual([
      { en: 'apple', fa: 'سیب', pos: '', forms: [], level: 'A1', ok: false, streak: 0 },
    ]);
  });

  test('grading keeps the word and writes the ledger', () => {
    const { deck, mastery } = deckWith();
    deck.load();
    deck.add({ en: 'apple', fa: 'سیب' });
    deck.add({ en: 'run' });
    deck.grade(deck.at(0)!, true);
    expect(deck.count).toBe(2);
    expect(deck.mastered).toBe(1);
    expect(mastery.graded).toEqual([{ key: 'saved:apple', verdict: 2 }]);
  });

  test('a wrong answer clears the mark but not the word', () => {
    const { deck, mastery } = deckWith();
    deck.load();
    deck.add({ en: 'apple' });
    deck.grade(deck.at(0)!, true);
    deck.grade(deck.at(0)!, false);
    expect(deck.count).toBe(1);
    expect(deck.mastered).toBe(0);
    expect(deck.at(0)?.ok).toBe(false);
    expect(mastery.graded.at(-1)).toEqual({ key: 'saved:apple', verdict: 0 });
  });

  test('restart clears the grades, clear removes the words', () => {
    const { deck } = deckWith();
    deck.load();
    deck.add({ en: 'apple' });
    deck.grade(deck.at(0)!, true);
    deck.restart();
    expect(deck.count).toBe(1);
    expect(deck.mastered).toBe(0);
    deck.clear();
    expect(deck.count).toBe(0);
  });

  test('removing is case-insensitive, like has()', () => {
    const { deck } = deckWith();
    deck.load();
    deck.add({ en: 'Apple' });
    deck.remove('apple');
    expect(deck.count).toBe(0);
  });

  test('a corruption in storage is an empty deck, not a broken panel', () => {
    const { deck } = deckWith('{not json');
    deck.load();
    expect(deck.count).toBe(0);
    deck.add({ en: 'apple' });
    expect(deck.count).toBe(1);
  });

  test('subscribers hear about every change once', () => {
    const { deck } = deckWith();
    deck.load();
    let calls = 0;
    const off = deck.subscribe(() => {
      calls += 1;
    });
    deck.add({ en: 'apple' });
    deck.grade(deck.at(0)!, true);
    deck.remove('apple');
    off();
    deck.add({ en: 'run' });
    expect(calls).toBe(3);
  });
});
