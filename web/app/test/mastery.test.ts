/* The spaced-repetition ledger, run with no browser and no page.
 *
 * The same questions tools/check_mastery.py used to ask the Python-owned
 * copy, now against web/app/src/review/mastery.ts - the one schedule every
 * section shares:
 *
 *   seed      a ticked daily item enters the line; a conversation does not;
 *             an unknown id is not invented; an existing record keeps its dates
 *   schedule  every verdict moves the date the way it says: again keeps it
 *             due, hard grows slowly, good grows by the ease, easy faster;
 *             the interval is capped and the ease cannot fall below 1.3
 *   lapses    "again" is counted as a lapse, the others are not
 *   retention only reviews after a real gap count, and only good/easy count
 *             as recalled
 *   line      due() is sorted, excludes the future, includes an undated item
 *   bounded   six hundred items; a corrupt record reads as empty
 *
 *     cd web/app && bun test
 */
import { describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  addDays,
  createMastery,
  type MasteryStorage,
} from '../src/review/mastery';

function memoryStorage(initial: string | null = null): MasteryStorage & { mem: Map<string, string> } {
  const box = {
    mem: new Map<string, string>(initial === null ? [] : [['x', initial]]),
    read: () => box.mem.get('x') ?? null,
    write: (v: string) => { box.mem.set('x', v); },
  };
  return box;
}

const cat = JSON.parse(
  readFileSync(join(import.meta.dir, '../../../daily.json'), 'utf8'),
);

describe('seeded from the daily ticks', () => {
  test('a ticked word and expression enter the line; a conversation does not', () => {
    const M = createMastery(memoryStorage());
    let st = M.read();
    expect(Object.keys(st.items)).toHaveLength(0);

    const days = {
      '2026-11-02': ['w001', 'e001', 'c001'],
      '2026-11-04': ['w002', 'nonsense'],
    };
    st = M.seedDaily(st, cat, days, '2026-11-07');
    const keys = Object.keys(st.items).sort();
    expect(keys).toContain('word:w001');
    expect(keys).toContain('expression:e001');
    expect(keys).not.toContain('word:c001');
    expect(keys.every((k) => k.indexOf('nonsense') === -1)).toBe(true);
    expect(keys).toHaveLength(3);

    const row = cat.words.find((r: { id: string }) => r.id === 'w001');
    const item = st.items['word:w001']!;
    expect(item.en).toBe(row.en);
    expect(item.fa).toBe(row.fa);
    expect(item.due).toBe('2026-11-07');
    expect(item.iv).toBe(0);
    expect(item.reps).toBe(0);
  });

  test('seeding twice does not reset a graded item', () => {
    const M = createMastery(memoryStorage());
    let st = M.seedDaily(M.read(), cat, { '2026-11-02': ['w001'] }, '2026-11-07');
    st = M.grade(st, 'word:w001', 2, '2026-11-07');
    const after = st.items['word:w001']!.due;
    st = M.seedDaily(st, cat, { '2026-11-02': ['w001'] }, '2026-11-08');
    expect(st.items['word:w001']!.due).toBe(after);
  });
});

describe('the schedule', () => {
  test('each verdict moves the date its own way', () => {
    const M = createMastery(memoryStorage());
    let st = M.seed({ items: {} }, [{ key: 'k', kind: 'word', en: 'x', fa: 'y', level: '' }], '2026-01-01');
    expect(st.items.k!.iv).toBe(0);
    expect(st.items.k!.due).toBe('2026-01-01');

    st = M.grade(st, 'k', 2, '2026-01-01');
    expect(st.items.k!.iv).toBe(1);
    expect(st.items.k!.due).toBe('2026-01-02');

    const before = st.items.k!.iv;
    st = M.grade(st, 'k', 2, '2026-01-02');
    expect(st.items.k!.iv).toBeGreaterThan(before);

    const base = JSON.parse(JSON.stringify(st)) as typeof st;
    const hard = M.grade(JSON.parse(JSON.stringify(base)), 'k', 1, '2026-01-12');
    const good = M.grade(JSON.parse(JSON.stringify(base)), 'k', 2, '2026-01-12');
    const easy = M.grade(JSON.parse(JSON.stringify(base)), 'k', 3, '2026-01-12');
    expect(hard.items.k!.iv).toBeGreaterThanOrEqual(1);
    expect(hard.items.k!.iv).toBeLessThan(good.items.k!.iv);
    expect(good.items.k!.iv).toBeLessThan(easy.items.k!.iv);
  });

  test('again keeps it due, counts a lapse, and lowers the ease', () => {
    const M = createMastery(memoryStorage());
    let st = M.seed({ items: {} }, [{ key: 'k', kind: 'word', en: 'x', fa: 'y', level: '' }], '2026-01-01');
    st = M.grade(st, 'k', 2, '2026-01-01');
    const lapses = st.items.k!.lapses;
    st = M.grade(st, 'k', 0, '2026-01-21');
    expect(st.items.k!.due).toBe('2026-01-21');
    expect(st.items.k!.lapses).toBe(lapses + 1);
    expect(st.items.k!.ease).toBeLessThan(2.5);
  });

  test('bounds: the interval is capped and the ease has a floor', () => {
    const M = createMastery(memoryStorage());
    let many = M.seed({ items: {} }, [{ key: 'z', kind: 'word', en: 'z', fa: 'z', level: '' }], '2026-01-01');
    for (let i = 0; i < 40; i++) {
      many = M.grade(many, 'z', 3, addDays('2026-01-01', i * 40));
    }
    expect(many.items.z!.iv).toBeLessThanOrEqual(M.MAX_DAYS);

    let low = M.seed({ items: {} }, [{ key: 'y', kind: 'word', en: 'y', fa: 'y', level: '' }], '2026-01-01');
    for (let i = 0; i < 30; i++) low = M.grade(low, 'y', 0, '2026-01-01');
    expect(low.items.y!.ease).toBeGreaterThanOrEqual(1.3);
  });
});

describe('retention is measured, not asserted', () => {
  test('only reviews after a real gap count; only good/easy recall', () => {
    const M = createMastery(memoryStorage());
    let st = M.seed({ items: {} }, [{ key: 'a', kind: 'word', en: 'a', fa: 'a', level: '' }], '2026-01-01');
    st = M.grade(st, 'a', 2, '2026-01-01');
    expect(M.retention(st).at7.n).toBe(0);
    st = M.grade(st, 'a', 2, '2026-01-08');
    expect(M.retention(st).at7.n).toBe(1);
    expect(M.retention(st).at7.good).toBe(1);
    st = M.grade(st, 'a', 0, '2026-01-09');
    expect(M.retention(st).at7.n).toBe(1);
    st = M.grade(st, 'a', 1, '2026-02-10');
    expect(M.retention(st).at30.n).toBe(1);
    expect(M.retention(st).at30.good).toBe(0);
    const r = M.retention(st);
    expect(r.pct7).toBe(100);
    expect(r.pct30).toBe(0);
  });
});

describe('the line', () => {
  test('due is sorted, excludes the future, includes an undated item', () => {
    const M = createMastery(memoryStorage());
    let st = M.seed({ items: {} }, [
      { key: 'b', kind: 'word', en: 'b', fa: 'b', level: '' },
      { key: 'a', kind: 'word', en: 'a', fa: 'a', level: '' },
    ], '2026-03-01');
    st = M.grade(st, 'b', 2, '2026-03-01');
    st.items.a!.due = '2026-03-01';
    const due = M.due(st, '2026-03-01');
    expect(due.map((i) => i.k)).toEqual(['a']);
    expect(M.next(st)).toBe('2026-03-01');
    expect(M.stats(st, '2026-03-01').due).toBe(1);
    st.items.a!.due = '';
    expect(M.due(st, '2026-03-01').some((i) => i.k === 'a')).toBe(true);
  });
});

describe('bounded, and safe when corrupt', () => {
  test('six hundred newest kept; a corrupt record reads as empty', () => {
    const storage = memoryStorage();
    const M = createMastery(storage);
    let st = M.seed({ items: {} }, [], '2025-01-01');
    for (let i = 0; i < 700; i++) {
      st = M.seed(st, [{ key: `k${i}`, kind: 'word', en: `k${i}`, fa: '', level: '' }],
        addDays('2025-01-01', i));
    }
    st = M.write(st);
    expect(Object.keys(st.items)).toHaveLength(M.KEEP);
    expect('k0' in st.items).toBe(false);
    expect('k699' in st.items).toBe(true);

    storage.write('not json');
    expect(Object.keys(M.read().items)).toHaveLength(0);

    storage.write(JSON.stringify({ items: { x: { iv: 'lots', ease: 'maybe', r7: 'no' } } }));
    const odd = M.read();
    expect(odd.items.x!.iv).toBe(0);
    expect(odd.items.x!.ease).toBe(2.5);
    expect(Array.isArray(odd.items.x!.r7)).toBe(true);
  });
});
