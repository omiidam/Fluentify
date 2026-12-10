/* The level engine, exercised over synthetic learners: a perfect one, a
   hopeless one, one who is exactly B1, one who stops after the first part.
   The paper climbs only when the evidence supports it, a short route does
   not claim a band it did not test, and unanswered questions count as wrong.
   This is the harness tools/check_level.py used to run against the page's
   inline module in node; it now runs against the TypeScript engine. */
import { describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createLevel } from '../src/level/Level';
import type { LevelAttempt, LevelBank, LevelItem } from '../src/level/types';

const bank = JSON.parse(
  readFileSync(join(import.meta.dir, '../../../level_test.json'), 'utf8'),
) as LevelBank;

const ports = {
  loadBank: () => Promise.resolve(bank),
  speak: () => undefined,
  storiesOpenLevel: () => undefined,
  dayKey: () => '',
  deviceKey: () => '',
  pathSync: () => undefined,
  togglePanel: () => undefined,
  certificate: () => undefined,
  profileName: () => '',
  errorLog: {
    read: () => null,
    note: (log: unknown) => log,
    write: () => undefined,
    refresh: () => undefined,
  },
};
const Level = createLevel(ports);

const itemOf = (id: string): LevelItem => bank.items.find((i) => i.id === id) as LevelItem;
const right = (item: LevelItem): string | number =>
  item.options ? (item.answer as number) : ((item.accept || [])[0] as string);
const wrong = (item: LevelItem): string | number =>
  item.options ? ((item.answer as number) + 1) % 4 : 'zzz';

/* A model answer per band, written to earn all four rubric points. */
const MODEL: Record<string, string> = {
  A1: 'My family is small and we are close. I live with my mother and my sister in a flat near the park. We cook dinner together on Friday and then we watch a movie.',
  A2: 'Last weekend I went to the park with my friend. We walked by the river and then we ate lunch outside. The weather was sunny and warm. I liked the afternoon because we talked for hours.',
  B1: 'The old bazaar is the best place to start because the building is beautiful. Then walk down to the river and take a boat for an hour. The food near the bridge is cheap and very good. Visit the museum if it rains, since it is indoors. Two days is enough for all of this.',
  B2: 'I think phones should be banned in classrooms. They distract students and they stop conversation between lessons. However, a phone is a useful tool for research when the teacher allows it. Most schools already have laptops, so the loss is small. A ban with clear exceptions is better than a total one, although it needs enforcing. Teachers should decide when a screen is allowed. That keeps the rule simple and it keeps the lesson moving.',
  C1: 'Remote work arguably harms young employees, although the effect is not uniform. Junior staff may miss the informal learning that happens in an office, and they might not build the networks that promotion depends on. However, to some extent this reflects poor management rather than remote work itself. Companies that invest in mentoring tend to keep their young staff, and those that do not lose them whether the desk is at home or in the building. The problem is solvable, but not by attendance alone. Training does more than proximity, and it can be measured.',
};

/* Sits the paper, answering `good(item)` correctly. The loop asks the engine
   for the next part each time, because the route grows as the answers come
   in - a fixed 0..4 loop would sit the old fixed paper. */
function sit(good: (item: LevelItem) => boolean, stopAfterPart?: number) {
  const a = Level.blankAttempt();
  const seen: string[] = [];
  for (let p = 0; p < Level.partCount(bank, a); p++) {
    if (stopAfterPart != null && p > stopAfterPart) break;
    Level.partIds(bank, p, a).forEach((id) => {
      const item = itemOf(id);
      seen.push(id);
      a.answers[id] = good(item) ? right(item) : wrong(item);
    });
  }
  if (stopAfterPart == null) {
    Level.writingIds(bank).forEach((id) => {
      const item = itemOf(id);
      a.practice.writing[id] = { text: MODEL[item.band] };
    });
  }
  a.finishedAt = a.startedAt + 22 * 60 * 1000;
  return { result: Level.compute(bank, a), seen, attempt: a };
}

const overall = (r: { overall: string | null }): string => r.overall || 'Pre-A1';

describe('the bank and the route', () => {
  test('the objective bank is sixty questions, none twice', () => {
    const ids = Level.paper(bank);
    expect(ids.length).toBe(60);
    expect(new Set(ids).size).toBe(ids.length);
  });

  test('a blank paper starts on the core route', () => {
    const blank = Level.blankAttempt();
    expect(Level.route(bank, blank).join(',')).toBe('A1,A2,B1');
    expect(Level.partCount(bank, blank)).toBe(3);
    expect(Level.partIds(bank, 0, blank).length).toBe(12);
    expect(Level.partIds(bank, 0, blank).every((id) => itemOf(id).band === 'A1')).toBe(true);
  });

  test('a perfect core opens B2 only, an unanswered core nothing', () => {
    const strong = Level.blankAttempt();
    for (let p = 0; p < 3; p++) {
      Level.partIds(bank, p, strong).forEach((id) => { strong.answers[id] = right(itemOf(id)); });
    }
    expect(Level.route(bank, strong).join(',')).toBe('A1,A2,B1,B2');
    expect(Level.route(bank, Level.blankAttempt()).join(',')).toBe('A1,A2,B1');
  });
});

describe('the count still means what the report says', () => {
  test('the cutoffs over 65', () => {
    const cut = bank.blueprint.cutoffs;
    const at = (n: number): string => Level.levelFromCorrect(n, 65, cut) || 'Pre-A1';
    const table: [number, string][] = [
      [0, 'Pre-A1'], [10, 'Pre-A1'], [11, 'A1'], [22, 'A1'], [23, 'A2'], [33, 'A2'],
      [34, 'B1'], [45, 'B1'], [46, 'B2'], [57, 'B2'], [58, 'C1'], [60, 'C1'],
    ];
    for (const [n, band] of table) expect(at(n)).toBe(band);
  });
});

describe('four learners', () => {
  test('a perfect paper scores 60 of 65 and is placed at C1', () => {
    const perfect = sit(() => true);
    expect(perfect.result.right).toBe(60);
    expect(perfect.result.paper).toBe(65);
    expect(overall(perfect.result)).toBe('C1');
    expect(perfect.result.route).toBe('full');
    expect(perfect.result.completion).toBe('complete');
    expect(perfect.result.questions).toBe(65);
  });

  test('an empty paper scores 0 and stops climbing', () => {
    const hopeless = sit(() => false);
    expect(hopeless.result.right).toBe(0);
    expect(overall(hopeless.result)).toBe('Pre-A1');
    expect(hopeless.result.stoppedEarly).toBe(true);
    expect(hopeless.result.paper).toBe(41);
    expect(hopeless.result.asked).toBe(36);
  });

  test('a B1 learner is placed at B1, each skill on its own count', () => {
    const b1 = sit((item) => ['A1', 'A2', 'B1'].includes(item.band));
    expect(b1.result.right).toBe(36);
    expect(overall(b1.result)).toBe('B1');
    expect(b1.result.route).toBe('plus-B2');
    expect(b1.result.skills.listening?.band).toBe('B1');
    expect(b1.result.skills.grammar?.total).toBe(15);
    expect(b1.result.skills.grammar?.asked).toBe(12);
    expect(b1.result.skills.interaction?.total).toBe(5);
    expect(b1.result.skills.mediation?.total).toBe(5);
  });

  test('a learner who stops early keeps only what was answered', () => {
    const part = sit(() => true, 0);
    expect(part.result.questions).toBe(12);
    expect(part.result.right).toBe(12);
    expect(overall(part.result)).toBe('A1');
    expect(part.result.completion).toBe('partial');
    expect(part.result.stoppedEarly).toBe(true);
  });

  test('a short route cannot claim a band it did not test', () => {
    const short = sit(() => true, 2);
    expect(overall(short.result)).toBe('B1');
    expect(short.result.skills.grammar?.band).toBe('B1');
  });
});

describe('writing', () => {
  test('writing is scored, speaking is not', () => {
    const perfect = sit(() => true);
    expect('writing' in perfect.result.skills).toBe(true);
    expect('speaking' in perfect.result.skills).toBe(false);
    expect(perfect.result.skills.writing?.total).toBe(20);
    expect(perfect.result.skills.writing?.right).toBe(20);
    expect(perfect.result.skills.writing?.band).toBe('C1');
    // The rubric mark rides on the writing result, not on the count.
    const wr = Level.writingResult(bank, perfect.attempt);
    expect(wr.scored).toBe('rubric');
  });

  test('an empty task scores nothing, a stub cannot score', () => {
    const a1 = itemOf('w-a1-1');
    expect(Level.markWriting(bank, a1, '').points).toBe(0);
    expect(Level.markWriting(bank, a1, 'i like cats').points).toBeLessThanOrEqual(1);
    expect(Level.markWriting(bank, a1, MODEL.A1 as string).points).toBe(4);
    expect(JSON.stringify(Level.markWriting(bank, a1, MODEL.A1 as string)))
      .toBe(JSON.stringify(Level.markWriting(bank, a1, MODEL.A1 as string)));
  });

  test('sixty right and nothing written is 60 of 65', () => {
    const noWriting = sit(() => true, 4);
    expect(noWriting.result.earned).toBe(60);
    expect(noWriting.result.outOf).toBe(65);
    expect(overall(noWriting.result)).toBe('C1');
  });

  test('the report carries no raw attempt state', () => {
    const perfect = sit(() => true);
    expect(perfect.result.startedAt).toBeUndefined();
  });
});
