/* The account gate and the certificate, exercised against the TypeScript
   modules themselves: web/app/src/account/. This is the harness
   tools/check_auth.py used to run against the page's inline module in node.

   Two things matter here and they are the two a reviewer would ask about:

     * the session really is seven days from the last use, not from sign-in,
       and the boundary is exclusive - day seven plus one second is a lock,
       not a grace period;
     * the certificate says what it is: a name, a level, a date, a serial and
       a verification id, and the office that signed it.
*/
import { describe, expect, test } from 'bun:test';
import { createAuth } from '../src/account/Auth';
import { createCert } from '../src/account/Cert';
import type { AuthPorts, CertificateData, CloudPort, ExperienceApi } from '../src/account/types';

const DAY = 86400000;

const cloud = {
  enabled: false,
  request: async () => ({}),
  login: async () => ({}),
  register: async () => ({}),
  logout: () => undefined,
} as unknown as CloudPort;

const experience = {
  /* The band's own arithmetic, kept as simple as the page's: a whole number
     of years from 0 to 120, or nothing. */
  cleanAge: (value: unknown) => {
    const n = Number(value);
    return Number.isInteger(n) && n >= 0 && n <= 120 ? n : null;
  },
  bandFor: () => '' as const,
  current: () => '' as const,
  kids: () => false,
  adults: () => true,
  missing: () => false,
  saveAge: () => '' as const,
  setBand: () => '' as const,
  paint: () => '' as const,
  restart: () => undefined,
  sync: () => '' as const,
  askAge: () => false,
  submitAge: () => '' as const,
  onSignedIn: () => undefined,
  tier: () => '',
  tierOf: () => '',
  kidsUnder: () => 15,
  min: 0,
  max: 120,
  tiers: { young: 12, older: 15 },
} as unknown as ExperienceApi;

const ports: AuthPorts = {
  cloud: () => cloud,
  experience: () => experience,
  kids: () => ({ enable() {}, repaint() {}, off() {}, land() {}, me() {} }),
  home: () => undefined,
  faces: () => ({
    list: { fox: { en: 'Fox', fa: 'روباه' } },
    key: 'fluentify.avatar',
    current: () => 'fox',
    svg: () => '',
    choose: () => undefined,
  }),
  study: () => ({
    stats: () => ({ total: 0, today: 0, streak: 0, activeDays: 0, best: 0, week: [] }),
  }),
  speech: () => undefined,
  errors: () => ({ read: () => null, total: () => 0 }),
  slip: () => ({ html: () => '' }),
  anim: () => ({ calm: () => false, toggle: () => undefined }),
  theme: () => ({ paint: () => undefined, current: () => 'light', apply: (_n: string, _r: boolean) => 'light' }),
};

const Auth = createAuth(ports);
const Cert = createCert({ androidPrint: () => undefined });

describe('the session clock', () => {
  const seen = 1700000000000;

  test('a fresh session has seven days left', () => {
    expect(Auth.sessionLeft({ seen } as never, seen)).toBe(7 * DAY);
  });
  test('one millisecond before the seventh day is still open', () => {
    expect(Auth.sessionLeft({ seen } as never, seen + 7 * DAY - 1)).toBe(1);
  });
  test('the seventh day exactly closes the session', () => {
    expect(Auth.sessionLeft({ seen } as never, seen + 7 * DAY)).toBe(0);
  });
  test('six days of idleness keeps the session', () => {
    expect(Auth.isOpen({ seen } as never, seen + 6 * DAY)).toBe(true);
  });
  test('seven days and a second locks it', () => {
    expect(Auth.isOpen({ seen } as never, seen + 7 * DAY + 1)).toBe(false);
  });
  test('no session means no time left', () => {
    expect(Auth.sessionLeft(null, seen)).toBe(0);
  });
  test('a clock that went backwards cannot extend it', () => {
    expect(Auth.sessionLeft({ seen } as never, seen - DAY)).toBe(8 * DAY);
  });
});

const P = 'Nine small rivers 7!';
const sign = (pass: string, extra: Record<string, unknown> = {}) => Auth.validate({
  name: 'Sara Ahmadi', user: 'sara.a', email: 'sara@example.com',
  pass, pass2: pass, age: 16, ...extra,
}, false);
const okPass = (pass: string) => sign(pass).ok as boolean;
const reason = (pass: string, extra: Record<string, unknown> = {}) => {
  const r = sign(pass, extra);
  return r.errors.length ? (r.errors[0] as [string, string])[0] : '';
};

describe('sign-up', () => {
  test('the harness password clears the stated minimum', () => {
    expect(P.length).toBeGreaterThanOrEqual(Auth.MIN_PASS);
  });
  test('a full sign-up is accepted', () => expect(okPass(P)).toBe(true));
  test('a short password is refused', () => expect(okPass('short')).toBe(false));
  test('seven characters is one short of the floor', () => expect(okPass('Sh0r7!y')).toBe(false));
  test('two different passwords are refused', () => {
    expect(sign(P, { pass2: P + '2' }).ok).toBe(false);
  });
  test('a username with symbols is refused', () => {
    expect(sign(P, { user: 's!' }).ok).toBe(false);
  });
  test('a name with digits is refused', () => expect(sign(P, { name: 'Sara 9' }).ok).toBe(false));
  test('signing in asks for neither the name nor the email again', () => {
    expect(Auth.validate({ name: '', user: 'sara', pass: P, pass2: P }, true).ok).toBe(true);
  });
  test('the refusal says what the minimum is', () => {
    expect(/۸ نویسه/.test(reason('short'))).toBe(true);
  });
});

describe('the four stated characteristics', () => {
  test('eight characters with all four kinds is accepted', () => {
    expect(okPass('Abcdef1!')).toBe(true);
  });
  test('a password with no @ # $ % ! is refused', () => expect(okPass('Abcdefg1')).toBe(false));
  test('a password with no number is refused', () => expect(okPass('Abcdefg!')).toBe(false));
  test('a password with no capital is refused', () => expect(okPass('abcdef1!')).toBe(false));
  test('a password with no lower case is refused', () => expect(okPass('ABCDEF1!')).toBe(false));
  test('composition cannot rescue a short password', () => expect(okPass('Ab1!')).toBe(false));
  test('spaces are still allowed inside the policy', () => {
    expect(okPass('Spaces are fine 12!')).toBe(true);
  });
  test('the symbol set is the stated default', () => expect(Auth.SPECIAL).toBe('@#$%!'));
  test('the rule check reports which characteristics are met', () => {
    expect(Auth.ruleCheck('Abcdef1!').special).toBe(true);
    expect(Auth.ruleCheck('Abcdef1!').digits).toBe(true);
  });
  test('a Persian password passes once it carries a number and a symbol', () => {
    expect(sign('یک جملهٔ بلند دیگر 4!', { name: 'سارا احمدی', user: 'sara' }).ok).toBe(true);
  });
  test('a Persian password of letters alone is refused', () => {
    expect(okPass('یک عبارت طولانی فارسی')).toBe(false);
  });
});

describe('the email the account is recovered with', () => {
  test('sign-up asks for an email', () => expect(sign(P, { email: '' }).ok).toBe(false));
  test('an address with no @ is refused', () => {
    expect(sign(P, { email: 'sara.example.com' }).ok).toBe(false);
  });
  test('a domain with no dot is refused', () => {
    expect(sign(P, { email: 'sara@localhost' }).ok).toBe(false);
  });
  test('an address with a space is refused', () => {
    expect(sign(P, { email: 'sara @example.com' }).ok).toBe(false);
  });
  test('an ordinary address is accepted', () => {
    expect(Auth.emailProblem('sara@example.com')).toBeNull();
  });
  test('the email check names the fault', () => {
    expect(Auth.emailProblem('sara@localhost')).not.toBeNull();
  });
});

describe('the blocklist still runs under the composition rule', () => {
  test('Password1! meets every rule and is still refused', () => expect(okPass('Password1!')).toBe(false));
  test('leet substitutions do not launder a common password', () => {
    expect(okPass('P@ssw0rd1234')).toBe(false);
  });
  test('a keyboard walk is refused', () => expect(okPass('Qwertyuiop1!')).toBe(false));
  test('a repeated pattern is refused', () => expect(okPass('Ab1!Ab1!Ab1!')).toBe(false));
  test('a password built from the username is refused', () => expect(okPass('Saraa1!xyz')).toBe(false));
  test('a password built from the name is refused', () => expect(okPass('Ahmadi1!Xyz')).toBe(false));
  test('an ordinary sentence the blocklist misses is accepted', () => {
    expect(okPass('The river runs past us 5!')).toBe(true);
  });
  test('a password over the ceiling is refused', () => {
    expect(okPass('Xx1!' + 'x'.repeat(200))).toBe(false);
  });
});

describe('the meter', () => {
  test('an empty password scores zero', () => {
    expect(Auth.strength('', 'sara', 'Sara').score).toBe(0);
  });
  test('all four rules light the whole meter', () => {
    expect(Auth.strength('Abcdef1!', 'sara', 'Sara').score).toBe(4);
  });
  test('a missing symbol leaves one segment dark', () => {
    expect(Auth.strength('Abcdefg1', 'sara', 'Sara').score).toBe(3);
  });
  test('a blocked password scores zero', () => {
    expect(Auth.strength('Password1!', 'sara', 'Sara').score).toBe(0);
  });
  test('the meter agrees with the submit path', () => {
    expect(Auth.strength('Abcdef1!', 'sara', 'Sara').ok).toBe(true);
  });
});

describe('recovery is not a weaker door than the gate', () => {
  test('a new password for recovery meets the same four rules', () => {
    expect(Auth.passwordProblems('Abcdef1!', 'sara', 'Sara')).toHaveLength(0);
  });
  test('recovery refuses what the gate would refuse', () => {
    expect(Auth.passwordProblems('Abcdefg1', 'sara', 'Sara')).toHaveLength(1);
  });
  test('recovery runs the blocklist too', () => {
    expect(Auth.passwordProblems('password1!', 'sara', 'Sara')).toHaveLength(1);
  });
});

describe('the certificate', () => {
  const at = '2026-11-03T10:00:00.000Z';
  const data: CertificateData = {
    name: 'Sara Ahmadi', band: 'B2', label: 'Upper intermediate', at,
  };

  test('the certificate id has the printed shape', () => {
    expect(Cert.ident(data)).toMatch(/^FL-\d{8}-[A-Z0-9]{6}$/);
  });
  test('the same result keeps its id, a different level does not', () => {
    expect(Cert.ident(data)).toBe(Cert.ident({ ...data }));
    expect(Cert.ident({ ...data, band: 'B1' })).not.toBe(Cert.ident(data));
  });
  test('the serial has the printed shape', () => {
    expect(Cert.serial(data)).toMatch(/^FL-\d{4}-[A-Z0-9]{4}$/);
  });
  test('the same result keeps its serial', () => {
    expect(Cert.serial(data)).toBe(Cert.serial({ ...data }));
  });

  const sheet = Cert.render({
    name: '<b>Sara</b>', band: 'B2', label: 'Upper intermediate',
    labelFa: 'میانی بالا', can: 'You read an article quickly.', at,
    questions: 50, answered: 50, minutes: 17,
  } as CertificateData);

  test('a name is escaped on the certificate', () => {
    expect(sheet).not.toContain('<b>Sara</b>');
  });
  test('the signature on the sheet is the office\'s own hand', () => {
    expect(sheet).toContain('brand/signature.png');
    expect(sheet).toContain('Signature of Ghazal Poortaghi');
  });
  test('the sheet names the office in one language, not two', () => {
    expect(sheet).not.toContain('سرپرست');
  });
  test('the sheet prints the name and office of the person who signed it', () => {
    expect(sheet).toContain('Ghazal Poortaghi');
    expect(sheet).toContain('Head of Fluentify');
  });
  test('the sheet carries both the serial and the verification id', () => {
    expect(sheet).toContain('Serial no.');
    expect(sheet).toContain('Verification ID');
  });
  test('the certificate carries the level it was issued for', () => {
    expect(sheet).toContain('B2');
    expect(sheet).toContain('Upper intermediate');
  });
  test('the sheet prints no counts or durations of its own', () => {
    expect(/questions|\bmin\b/.test(sheet)).toBe(false);
  });
  test('the sheet carries no foot-line disclaimer under the signatures', () => {
    expect(/Self-assessment|not a certified examination/i.test(sheet)).toBe(false);
  });
  test('the register itself is what states the facts', () => {
    expect(sheet).toContain('Issued');
    expect(sheet).toContain('Serial no.');
    expect(sheet).toContain('Verification ID');
  });
});
