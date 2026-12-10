/* The study-plan engine, run with no browser and no page.
 *
 * The same profiles and fallback contexts that tests/test_study_plan.py
 * checks against server/intelligence/study_plan.py, now against
 * web/app/src/home/studyPlan.ts. The expected values below are the server
 * engine's answers, copied faithfully: if the TypeScript engine and the
 * Python engine ever disagree, this file and that test fail together on the
 * same profile.
 *
 *   parity    every profile builds the server's plan; every context falls
 *             back the server's way
 *   adoption  a server order is kept and not rebuilt over; a retake replaces
 *             the plan and a late answer cannot undo it; nothing stored
 *             means nothing to adopt; a plan that moves the level is
 *             refused; another learner's record is left alone
 *
 *     cd web/app && bun test
 */
import { describe, expect, test } from 'bun:test';
import { createStudyPlan, type PlanContext, type PlanResult, type PlanStorage, type StudyPlan } from '../src/home/studyPlan';

const PROFILES = {"pre": {"at": "2026-11-12T09:30:00.000Z", "overall": "PRE", "skills": {"grammar": {"band": "PRE", "share": 22, "asked": 12}, "vocabulary": {"band": "PRE", "share": 30, "asked": 12}, "reading": {"band": "PRE", "share": 18, "asked": 12}, "listening": {"band": "PRE", "share": 25, "asked": 12}}}, "a1-listening": {"at": "2026-11-12T09:30:00.000Z", "overall": "A1", "skills": {"grammar": {"band": "A1", "share": 71, "asked": 12}, "vocabulary": {"band": "A1", "share": 66, "asked": 12}, "reading": {"band": "A1", "share": 74, "asked": 12}, "listening": {"band": "PRE", "share": 21, "asked": 12}}}, "a2-vocab": {"at": "2026-11-12T09:30:00.000Z", "overall": "A2", "skills": {"grammar": {"band": "A2", "share": 68, "asked": 12}, "vocabulary": {"band": "A1", "share": 33, "asked": 12}, "reading": {"band": "A2", "share": 72, "asked": 12}, "listening": {"band": "A2", "share": 61, "asked": 12}}}, "b1-grammar": {"at": "2026-11-12T09:30:00.000Z", "overall": "B1", "skills": {"grammar": {"band": "A1", "share": 44, "asked": 12}, "vocabulary": {"band": "B1", "share": 70, "asked": 12}, "reading": {"band": "B1", "share": 76, "asked": 12}, "listening": {"band": "A2", "share": 55, "asked": 12}, "writing": {"band": "B1", "share": 63, "asked": 12}}}, "b2-reading": {"at": "2026-11-12T09:30:00.000Z", "overall": "B2", "skills": {"grammar": {"band": "B2", "share": 74, "asked": 12}, "vocabulary": {"band": "B1", "share": 62, "asked": 12}, "reading": {"band": "A2", "share": 39, "asked": 12}, "listening": {"band": "B2", "share": 69, "asked": 12}, "writing": {"band": "B2", "share": 71, "asked": 12}}}, "c1-solid": {"at": "2026-11-12T09:30:00.000Z", "overall": "C1", "skills": {"grammar": {"band": "C1", "share": 82, "asked": 12}, "vocabulary": {"band": "C1", "share": 78, "asked": 12}, "reading": {"band": "B2", "share": 66, "asked": 12}, "listening": {"band": "C1", "share": 80, "asked": 12}, "writing": {"band": "C1", "share": 75, "asked": 12}}}} as const;
const CONTEXTS = {"beginner": {}, "declared-a1": {"declared": "A1"}, "declared-b2": {"declared": "B2"}, "returning": {"history": {"lessons": 6, "skills": {"reading": "A2", "grammar": "B1"}}}, "returning-resume": {"history": {"lessons": 2, "resume": true, "skills": {"listening": "A1"}}}, "incomplete": {"incomplete": true}, "unavailable": {"unavailable": true, "history": {"lessons": 2}}} as const;
const EXPECT_BUILD = {"pre": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "PRE", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|PRE|rdpanel|gpanel|pathpanel", "sections": ["rdpanel", "gpanel", "pathpanel"], "order": null, "base": null}, "a1-listening": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "A1", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|A1|lpanel|dpanel|pathpanel", "sections": ["lpanel", "dpanel", "pathpanel"], "order": null, "base": null}, "a2-vocab": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "A2", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|A2|vpanel|dpanel|lpanel|pathpanel", "sections": ["vpanel", "dpanel", "lpanel", "pathpanel"], "order": null, "base": null}, "b1-grammar": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "B1", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|B1|gpanel|fpanel|lpanel|dpanel|pathpanel", "sections": ["gpanel", "fpanel", "lpanel", "dpanel", "pathpanel"], "order": null, "base": null}, "b2-reading": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "B2", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|B2|rdpanel|stpanel|bpanel|vpanel|pathpanel", "sections": ["rdpanel", "stpanel", "bpanel", "vpanel", "pathpanel"], "order": null, "base": null}, "c1-solid": {"type": "assessment", "source": "assessment", "title": "Personalized Study Plan", "action": "start", "level": "C1", "at": "2026-11-12T09:30:00.000Z", "fingerprint": "assessment|C1|rdpanel|stpanel|bpanel|fpanel|vpanel|pathpanel", "sections": ["rdpanel", "stpanel", "bpanel", "fpanel", "vpanel", "pathpanel"], "order": null, "base": null}} as const;
const EXPECT_FALLBACK = {"beginner": {"type": "fallback", "source": "beginner", "title": "Your Starter Study Plan", "action": "start", "level": null, "at": "", "fingerprint": "fallback|beginner||vpanel|gpanel|fpanel", "sections": ["vpanel", "gpanel", "fpanel"], "order": null, "base": null}, "declared-a1": {"type": "fallback", "source": "declared", "title": "Your Starter Study Plan", "action": "start", "level": null, "at": "", "fingerprint": "fallback|declared|A1|vpanel|gpanel|pathpanel", "sections": ["vpanel", "gpanel", "pathpanel"], "order": null, "base": null}, "declared-b2": {"type": "fallback", "source": "declared", "title": "Your Starter Study Plan", "action": "start", "level": null, "at": "", "fingerprint": "fallback|declared|B2|rdpanel|bpanel|fpanel|stpanel|pathpanel", "sections": ["rdpanel", "bpanel", "fpanel", "stpanel", "pathpanel"], "order": null, "base": null}, "returning": {"type": "fallback", "source": "returning", "title": "Your Learning Path", "action": "start", "level": null, "at": "", "fingerprint": "fallback|returning||pathpanel|rdpanel|rpanel", "sections": ["pathpanel", "rdpanel", "rpanel"], "order": null, "base": null}, "returning-resume": {"type": "fallback", "source": "returning", "title": "Your Learning Path", "action": "start", "level": null, "at": "", "fingerprint": "fallback|returning||pathpanel|lpanel|rpanel", "sections": ["pathpanel", "lpanel", "rpanel"], "order": null, "base": null}, "incomplete": {"type": "fallback", "source": "incomplete", "title": "Your Learning Path", "action": "continue", "level": null, "at": "", "fingerprint": "fallback|incomplete||lvlpanel", "sections": ["lvlpanel"], "order": null, "base": null}, "unavailable": {"type": "fallback", "source": "unavailable", "title": "Your Learning Path", "action": "start", "level": null, "at": "", "fingerprint": "fallback|unavailable||pathpanel|rpanel", "sections": ["pathpanel", "rpanel"], "order": null, "base": null}} as const;

function memoryStorage(): PlanStorage & { mem: Map<string, string> } {
  const mem = new Map<string, string>();
  return {
    mem,
    read: (k) => mem.get(k) ?? null,
    write: (k, v) => { mem.set(k, v); },
    remove: (k) => { mem.delete(k); },
  };
}

type Slim = {
  type: string; source: string; title: string; action: string;
  level: string | null; at: string; fingerprint: string;
  sections: string[]; order: string[] | null; base: string[] | null;
};

function slim(p: StudyPlan | null): Slim | null {
  if (!p) return null;
  return {
    type: p.type, source: p.source, title: p.title, action: p.action,
    level: p.level, at: p.at, fingerprint: p.fingerprint,
    sections: p.sections.map((s) => s.id),
    order: p.order.length ? p.order : null,
    base: p.base.length ? p.base : null,
  };
}

describe('parity with the server engine', () => {
  test('every profile builds the same plan', () => {
    const SP = createStudyPlan(memoryStorage());
    for (const [name, result] of Object.entries(PROFILES)) {
      expect(slim(SP.build(result as PlanResult))).toEqual(
        EXPECT_BUILD[name as keyof typeof EXPECT_BUILD]);
    }
    expect(SP.build(null)).toBeNull();
    expect(SP.build({})).toBeNull();
    expect(SP.build({overall: 'not a level'})).toBeNull();
  });

  test('every fallback context falls back the same way', () => {
    const SP = createStudyPlan(memoryStorage());
    for (const [name, ctx] of Object.entries(CONTEXTS)) {
      expect(slim(SP.fallback(ctx as PlanContext))).toEqual(
        EXPECT_FALLBACK[name as keyof typeof EXPECT_FALLBACK]);
    }
  });

  test('plan size follows the level and ends with the course', () => {
    const SP = createStudyPlan(memoryStorage());
    const sizes = Object.fromEntries(
      Object.entries(PROFILES).map(([n, r]) => [n, SP.build(r as PlanResult)?.sections.length]));
    expect(sizes['pre']).toBe(3);
    expect(sizes['a1-listening']).toBe(3);
    expect(sizes['a2-vocab']).toBe(4);
    expect(sizes['b1-grammar']).toBe(5);
    expect(sizes['c1-solid']).toBeGreaterThanOrEqual(5);
  });
});

describe('adoption: two writers, one plan', () => {
  const A: PlanResult = {at: '2026-11-01T10:00:00.000Z', overall: 'B1',
    skills: {grammar: {band: 'A1', share: 40}, listening: {band: 'A2', share: 44}}};
  const B: PlanResult = {at: '2026-12-02T10:00:00.000Z', overall: 'B2',
    skills: {grammar: {band: 'B1', share: 55}, listening: {band: 'B1', share: 60}}};
  const server = (r: PlanResult) => ({
    type: 'assessment', level: r.overall, at: r.at,
    source: 'deepseek', title: 'Personalized Study Plan', action: 'start',
    sections: [{id: 'lpanel'}, {id: 'gpanel'}, {id: 'pathpanel'}],
    fingerprint: 'assessment|' + r.overall + '|lpanel|gpanel|pathpanel',
  });
  const ids = (p: StudyPlan | null) => (p ? p.sections.map((s) => s.id) : null);

  test('an adopted order is kept, not rebuilt over', () => {
    const SP = createStudyPlan(memoryStorage());
    SP.ensure(A, 'ada', {});
    expect(SP.adopt(server(A), A, 'ada')).not.toBeNull();
    expect(ids(SP.ensure(A, 'ada', {}))).toEqual(['lpanel', 'gpanel', 'pathpanel']);
    expect(SP.current()?.source).toBe('deepseek');
  });

  test('a retake replaces the plan and a late answer cannot undo it', () => {
    const SP = createStudyPlan(memoryStorage());
    SP.ensure(A, 'ada', {});
    SP.adopt(server(A), A, 'ada');
    expect(SP.ensure(B, 'ada', {})?.at).toBe('2026-12-02T10:00:00.000Z');
    expect(SP.adopt(server(A), A, 'ada')).toBeNull();
    expect(SP.current()?.at).toBe('2026-12-02T10:00:00.000Z');
    expect(SP.current()?.source).not.toBe('deepseek');
  });

  test('nothing stored means nothing to adopt', () => {
    const SP = createStudyPlan(memoryStorage());
    SP.clear();
    expect(SP.adopt(server(A), A, 'ada')).toBeNull();
  });

  test('a plan that moves the level is refused', () => {
    const SP = createStudyPlan(memoryStorage());
    SP.ensure(A, 'ada', {});
    expect(SP.adopt({...server(A), level: 'B2'}, A, 'ada')).toBeNull();
    expect(SP.current()?.level).toBe('B1');
  });

  test("another learner's record is left alone", () => {
    const SP = createStudyPlan(memoryStorage());
    SP.ensure(A, 'ada', {});
    SP.adopt(server(A), A, 'ada');
    expect(SP.adopt(server(A), A, 'sam')).toBeNull();
  });
});
