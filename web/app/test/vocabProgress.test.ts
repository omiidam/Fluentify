/* The vocabulary progress ledger, run with no browser and no page.
 *
 * The same questions tools/check_vocab_progress.py used to ask the page's
 * copy out of webapp.py, now against web/app/src/vocab/progress.ts:
 *
 *   ladder      each kind of answer moves the word exactly one rung, and a rung
 *               cannot be skipped: recognition alone never makes a word usable
 *   production  one sentence is productive; mastery needs it twice on different
 *               days, and reviews that came back after a gap
 *   ignorance   an unknown kind of evidence changes nothing - there is no
 *               \"I know it\" path into the ladder
 *   mistakes    a miss enters the bank on the second miss, never the first
 *   summary     the dashboard counts only the words it was given, and the
 *               active/met ratio is the one the brief asks for
 *   record      bounded, corrupt-safe, and case-folded: \"Confident\" and
 *               \" confident \" are one word
 *
 *     cd web/app && bun test
 */
import { beforeEach, describe, expect, test } from 'bun:test';
import { VocabProgress, type ProgressBook } from '../src/vocab/progress';

const D1 = '2026-11-01';
const D2 = '2026-11-02';
const D3 = '2026-11-03';
const D4 = '2026-11-10';

function freshBook(): ProgressBook {
  return { items: {} };
}

beforeEach(() => {
  const mem = new Map<string, string>();
  (globalThis as unknown as { localStorage: Storage }).localStorage = {
    getItem: (k: string) => (mem.has(k) ? (mem.get(k) as string) : null),
    setItem: (k: string, v: string) => { mem.set(k, String(v)); },
    removeItem: (k: string) => { mem.delete(k); },
    length: 0,
    clear: () => { mem.clear(); },
    key: () => null,
  } as Storage;
});

describe('vocab progress ladder', () => {
  test('a word never met is new', () => {
    expect(VocabProgress.stateOf(null)).toBe('new');
    expect(VocabProgress.STATES.length).toBe(8);
    expect(VocabProgress.STATES[0]).toBe('new');
    expect(VocabProgress.STATES[7]).toBe('mastered');
  });

  test('each kind of answer moves the word one rung, and recall never demotes practice', () => {
    let st = freshBook();
    st = VocabProgress.seen(st, 'confident', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'confident'))).toBe('encountered');

    st = VocabProgress.hit(st, 'confident', 'recognize', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'confident'))).toBe('recognized');

    st = VocabProgress.hit(st, 'confident', 'practice', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'confident'))).toBe('practiced');

    st = VocabProgress.hit(st, 'confident', 'recall', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'confident'))).toBe('practiced');

    for (let i = 0; i < 20; i += 1) st = VocabProgress.hit(st, 'confident', 'recognize', D2);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'confident'))).toBe('practiced');
  });

  test('production twice on different days plus reviews is mastery', () => {
    let st = freshBook();
    st = VocabProgress.seen(st, 'afford', D1);
    st = VocabProgress.hit(st, 'afford', 'recognize', D1);
    st = VocabProgress.hit(st, 'afford', 'recall', D1);
    st = VocabProgress.hit(st, 'afford', 'practice', D1);
    st = VocabProgress.hit(st, 'afford', 'produce', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'afford'))).toBe('productive');

    st = VocabProgress.hit(st, 'afford', 'review', D2);
    st = VocabProgress.hit(st, 'afford', 'review', D3);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'afford'))).toBe('retained');
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'afford'))).not.toBe('mastered');

    st = VocabProgress.hit(st, 'afford', 'produce', D4);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'afford'))).toBe('mastered');

    let st2 = freshBook();
    st2 = VocabProgress.hit(st2, 'lend', 'produce', D1);
    st2 = VocabProgress.hit(st2, 'lend', 'produce', D2);
    expect(VocabProgress.stateOf(VocabProgress.get(st2, 'lend'))).toBe('productive');
  });

  test('an unknown kind of evidence changes nothing', () => {
    let st = freshBook();
    st = VocabProgress.seen(st, 'patient', D1);
    const before = JSON.stringify(VocabProgress.get(st, 'patient'));
    st = VocabProgress.hit(st, 'patient', 'know', D1);
    st = VocabProgress.hit(st, 'patient', 'mastered', D1);
    st = VocabProgress.hit(st, 'patient', 'i-know-it', D1);
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'patient'))).toBe('encountered');
    expect(JSON.stringify(VocabProgress.get(st, 'patient'))).toBe(before);
  });

  test('a miss enters the bank on the second miss, ordered by how often', () => {
    let st = freshBook();
    st = VocabProgress.miss(st, 'borrow', 'recall', D1);
    expect(VocabProgress.mistakes(st, 2).length).toBe(0);
    st = VocabProgress.miss(st, 'borrow', 'recall', D2);
    const bank = VocabProgress.mistakes(st, 2);
    expect(bank.length).toBe(1);
    expect(bank[0]?.word).toBe('borrow');
    expect(bank[0]?.n).toBe(2);

    st = VocabProgress.miss(st, 'polite', 'practice', D1);
    st = VocabProgress.miss(st, 'polite', 'practice', D2);
    st = VocabProgress.miss(st, 'polite', 'practice', D3);
    expect(VocabProgress.mistakes(st, 2)[0]?.word).toBe('polite');
    expect(VocabProgress.mistakes(st, 5).length).toBe(0);
  });

  test('the dashboard counts only the words it was given', () => {
    let s = freshBook();
    s = VocabProgress.seen(s, 'confident', D1);
    s = VocabProgress.hit(s, 'confident', 'recognize', D1);
    s = VocabProgress.hit(s, 'honest', 'recognize', D1);
    s = VocabProgress.hit(s, 'honest', 'recall', D1);
    s = VocabProgress.hit(s, 'honest', 'practice', D1);
    s = VocabProgress.hit(s, 'honest', 'produce', D1);
    const sum = VocabProgress.summary(s, ['confident', 'honest', 'rain', 'afford']);
    expect(sum.total).toBe(4);
    expect(sum.byState.new).toBe(2);
    expect(sum.met).toBe(2);
    expect(sum.active).toBe(1);
    expect(sum.activeOfMet).toBe(50);

    s = VocabProgress.hit(s, 'lend', 'produce', D1);
    const narrow = VocabProgress.summary(s, ['rain']);
    expect(narrow.total).toBe(1);
    expect(narrow.byState.new).toBe(1);
    const all = VocabProgress.summary(s);
    expect(all.total).toBe(Object.keys(s.items).length);
  });

  test('the record is bounded, corrupt-safe and case-folded', () => {
    let st = freshBook();
    st = VocabProgress.seen(st, '  Confident ', D1);
    expect(Object.keys(st.items).join(',')).toBe('confident');
    expect(VocabProgress.stateOf(VocabProgress.get(st, 'CONFIDENT'))).toBe('encountered');

    for (let i = 0; i < 40; i += 1) st = VocabProgress.seen(st, `w${i}`, D1);
    const written = VocabProgress.write(st);
    expect(Object.keys(written.items).length).toBe(41);
    for (let i = 0; i < VocabProgress.KEEP + 20; i += 1) {
      st = VocabProgress.seen(st, `z${i}`, D1);
    }
    const big = VocabProgress.write(st);
    expect(Object.keys(big.items).length).toBe(VocabProgress.KEEP);

    localStorage.setItem(VocabProgress.KEY, '{not json');
    expect(Object.keys(VocabProgress.read().items).length).toBe(0);

    localStorage.setItem(VocabProgress.KEY, JSON.stringify({ items: { x: { seen: 1, days: { [D1]: 1 } } } }));
    const read = VocabProgress.get(VocabProgress.read(), 'x');
    expect(read?.seen).toBe(1);
    expect(VocabProgress.stateOf(read)).toBe('encountered');
  });
});
