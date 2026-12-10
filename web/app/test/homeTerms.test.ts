/* The Home dictionary, run with no browser and no page.
 *
 * The same rules tests/test_home_terms.py checks against the table in
 * web/app/src/home/terms.ts, now running the module itself:
 *
 *   tiers     PRE/A1/A2 full, B1/B2 balanced, C1/C2 light, unknown balanced
 *   light     familiar terms hide their Persian; opaque ones keep it
 *   hints     explanations follow the same rule
 *   coverage  every section and every recommendation reason has Persian
 *
 *     cd web/app && bun test
 */
import { describe, expect, test } from 'bun:test';
import { HomeTerms, SECTION_FA, T, WHY_FA, faFor, hintFor, tierFor } from '../src/home/terms';

const PERSIAN = /[\u0600-\u06FF]/;

describe('the band decides the amount of help', () => {
  test('tiers follow the level', () => {
    for (const b of ['PRE', 'A1', 'A2']) expect(tierFor(b)).toBe('full');
    for (const b of ['B1', 'B2']) expect(tierFor(b)).toBe('balanced');
    for (const b of ['C1', 'C2']) expect(tierFor(b)).toBe('light');
  });

  test('no assessment is balanced, not beginner', () => {
    for (const b of ['', null, undefined, 'B9']) expect(tierFor(b)).toBe('balanced');
  });
});

describe('light hides familiar terms and keeps the opaque ones', () => {
  test('faFor follows the tier', () => {
    expect(faFor('today', 'light')).toBe('');
    expect(faFor('week', 'light')).toBe('');
    expect(faFor('plan', 'light')).not.toBe('');
    expect(faFor('skills', 'light')).not.toBe('');
    expect(faFor('today', 'full')).toBe(faFor('today', 'balanced'));
  });

  test('explanations follow the same rule', () => {
    expect(hintFor('today', 'balanced')).not.toBe('');
    expect(hintFor('today', 'light')).toBe('');
    expect(hintFor('plan', 'light')).not.toBe('');
    expect(hintFor('skills', 'light')).toMatch(PERSIAN);
  });
});

describe('coverage', () => {
  test('every term has a real Persian equivalent', () => {
    for (const [key, term] of Object.entries(T)) {
      expect(term.en, key).not.toBe('');
      expect(term.fa, key).not.toBe('');
      expect(term.fa.trim(), key).not.toBe(term.en.trim().toLowerCase());
      expect(term.fa, key).toMatch(PERSIAN);
    }
  });

  test('every plan section has a Persian name', () => {
    for (const id of ['gpanel', 'vpanel', 'rdpanel', 'lpanel', 'dpanel', 'stpanel',
                      'fpanel', 'phpanel', 'bpanel', 'pathpanel', 'lvlpanel', 'rpanel']) {
      expect(SECTION_FA[id], id).toMatch(PERSIAN);
    }
    expect(Object.keys(SECTION_FA).length).toBeGreaterThanOrEqual(10);
  });

  test('every recommendation has a Persian reason', () => {
    for (const [skill, text] of Object.entries(WHY_FA)) {
      expect(text, skill).toMatch(PERSIAN);
    }
    expect(Object.keys(WHY_FA).length).toBeGreaterThanOrEqual(6);
  });

  test('HomeTerms exposes the same doors', () => {
    expect(HomeTerms.tierFor).toBe(tierFor);
    expect(HomeTerms.get('today').en).toBe(T.today.en);
  });
});
